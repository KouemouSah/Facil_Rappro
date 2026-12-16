"""Après une mise à jour : fichiers relus, brouillons refaits. Journal détaillé de l'analyse. Bridage Windows."""

from __future__ import annotations

import json
import logging
import shutil
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from facil_rappro import __version__
from facil_rappro.api import creer_app
from facil_rappro.espace import Espace
from facil_rappro.importers import lire_fichier

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture()
def espace(tmp_path, monkeypatch):
    monkeypatch.setenv("FACIL_RAPPRO_SANS_MAJ", "1")
    esp = Espace(tmp_path / "Facil_Rappro")
    shutil.copy(FIX / "demo_releve_banque.csv", esp.dossier_banque)
    shutil.copy(FIX / "demo_grand_livre.xlsx", esp.dossier_compta)
    return esp


def _analyser(c):
    c.post("/api/analyser")
    for _ in range(300):
        t = c.get("/api/tache").json()
        if not t["en_cours"]:
            return t
        time.sleep(0.05)
    raise AssertionError("analyse trop longue")


def _vieillir(esp, version="1.2.0"):
    """Simule des données laissées par une version précédente (avant la 1.2.2, aucune version n'était notée)."""
    cx = esp.stockage.cx
    cx.execute("UPDATE cache SET version=?", (version,))
    for (sid, donnees) in cx.execute("SELECT id, donnees FROM sessions").fetchall():
        d = json.loads(donnees)
        d.pop("version", None)
        cx.execute("UPDATE sessions SET donnees=? WHERE id=?", (json.dumps(d), sid))
    cx.commit()


def test_cache_d_une_autre_version_ignore(espace):
    f = next(espace.dossier_banque.iterdir())
    from facil_rappro.importers import empreinte

    h = empreinte(f)
    espace.stockage.cache_ecrire(h, f.name, lire_fichier(f, "banque"))
    assert espace.stockage.cache_lire(h) is not None
    espace.stockage.cx.execute("UPDATE cache SET version='1.2.0'")
    assert espace.stockage.cache_lire(h) is None  # relu par la nouvelle version


def test_migration_d_une_base_sans_colonne_version(tmp_path):
    import sqlite3

    from facil_rappro.stockage import Stockage

    db = tmp_path / "ancienne.db"
    cx = sqlite3.connect(db)
    cx.execute("CREATE TABLE cache (empreinte TEXT PRIMARY KEY, nom TEXT, releves TEXT NOT NULL, lu_le TEXT)")
    cx.execute("INSERT INTO cache VALUES ('h', 'f.pdf', '[]', '2026-12-16')")
    cx.commit()
    cx.close()
    st = Stockage(db)
    assert st.cache_lire("h") is None  # lecture d'avant la 1.2.2 : refaite


def test_brouillon_non_modifie_d_une_version_precedente_est_refait(espace, caplog):
    c = TestClient(creer_app(espace))
    (ancien,) = _analyser(c)["resultat"]["sessions"]
    _vieillir(espace)
    assert not any(f["lu"] for f in c.get("/api/etat").json()["fichiers"])  # proposés à la relecture
    with caplog.at_level(logging.INFO, logger="facil_rappro"):
        (nouveau,) = _analyser(c)["resultat"]["sessions"]
    assert nouveau != ancien and c.get(f"/api/sessions/{ancien}").status_code == 404
    assert c.get(f"/api/sessions/{nouveau}").json()["session"]["version"] == __version__
    assert any("recréé avec la version" in m for m in caplog.messages)


def test_brouillon_modifie_d_une_version_precedente_est_conserve(espace):
    c = TestClient(creer_app(espace))
    (sid,) = _analyser(c)["resultat"]["sessions"]
    c.post(f"/api/sessions/{sid}/note", json={"note": "vu"})  # pas une action du journal
    v = c.get(f"/api/sessions/{sid}").json()
    lid = next(x["id"] for x in v["session"]["banque"]["lignes"]
               if not any(x["id"] in pt["banque"] for pt in v["session"]["pointages"]))
    c.post(f"/api/sessions/{sid}/classer", json={"ligne": lid, "compte": "4111", "categorie": "Règlement client",
                                                 "libelle": "Client", "action": "a_comptabiliser"})
    _vieillir(espace)
    t = _analyser(c)
    assert t["resultat"]["sessions"] == [sid] and t["resultat"]["brouillons_anciens"] == [sid]


def test_journal_detaille_de_l_analyse(espace, caplog):
    c = TestClient(creer_app(espace))
    with caplog.at_level(logging.INFO, logger="facil_rappro"):
        (sid,) = _analyser(c)["resultat"]["sessions"]
    texte = "\n".join(caplog.messages)
    # Chaque document : soldes, totaux, cohérence.
    assert "demo_releve_banque.csv → relevé" in texte and "ouverture + mouvements = clôture : conforme" in texte
    assert "demo_grand_livre.xlsx → extrait comptable" in texte
    # Chaque rapprochement : correspondances par mode, soldes rapprochés, écart, contrôles en anomalie.
    assert f"Rapprochement {sid} : " in texte and "correspondance(s) {'exact'" in texte
    assert "écart" in texte and "Analyse terminée en" in texte


@pytest.mark.skipif(sys.platform == "win32", reason="hors Windows : sans effet")
def test_bridage_energetique_sans_effet_hors_windows():
    from facil_rappro.systeme import desactiver_bridage_energetique

    assert desactiver_bridage_energetique() is False


def _journal_d_analyse(espace, caplog, detaille: bool) -> tuple[str, object]:
    c = TestClient(creer_app(espace))
    assert c.put("/api/journal", json={"detaille": detaille}).json()["detaille"] is detaille
    with caplog.at_level(logging.INFO, logger="facil_rappro"):
        _analyser(c)
    (b,) = lire_fichier(next(espace.dossier_banque.iterdir()), "banque")
    return "\n".join(caplog.messages), b


def test_journal_par_defaut_sans_montants(espace, caplog):
    texte, b = _journal_d_analyse(espace, caplog, detaille=False)
    assert "solde d'ouverture lu" in texte and "ouverture + mouvements = clôture : conforme" in texte
    assert str(b.solde_cloture) not in texte and str(b.solde_ouverture) not in texte
    assert b.numero_compte not in texte  # numéro de compte abrégé
    assert "Diagnostic détaillé" not in texte


def test_journal_diagnostic_detaille_avec_montants(espace, caplog):
    texte, b = _journal_d_analyse(espace, caplog, detaille=True)
    assert "Diagnostic détaillé ACTIVÉ" in texte
    assert str(b.solde_cloture) in texte and b.numero_compte in texte


def test_reglage_du_journal_memorise(espace):
    c = TestClient(creer_app(espace))
    assert c.get("/api/journal").json()["detaille"] is False
    c.put("/api/journal", json={"detaille": True})
    assert TestClient(creer_app(espace)).get("/api/journal").json()["detaille"] is True  # au redémarrage
    c.put("/api/journal", json={"detaille": False})


def test_masquage_des_montants_dans_les_messages():
    from facil_rappro import journal as J

    J.regler(False)
    assert J.texte("Écart non justifié de -1 234 567,89 : pointer") == "Écart non justifié de ••• : pointer"
    assert J.texte("Relevé du 01/09/2026 au 31/10/2026") == "Relevé du 01/09/2026 au 31/10/2026"
    assert J.compte("00012345678") == "…5678"
    assert J.texte("solde 1\u202f234\u202f567 et 1\u00a0500") == "solde ••• et •••"  # espaces insécables
