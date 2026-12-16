"""Annuler une analyse, retirer ou changer un fichier pendant qu'elle tourne."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from facil_rappro import espace as module_espace
from facil_rappro.api import creer_app
from facil_rappro.espace import Espace

FIX = Path(__file__).parent / "fixtures"
vraie_lecture = module_espace.lire_fichier


def _lecture_lente(pages=50, duree=0.2):
    """Simule un PDF scanné : une « page » toutes les `duree` secondes, avec suivi de progression."""
    def lire(chemin, cote, progression=None):
        for n in range(1, pages + 1):
            if progression:
                progression(n, pages)
            time.sleep(duree)
        return vraie_lecture(chemin, cote)
    return lire


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FACIL_RAPPRO_SANS_MAJ", "1")
    esp = Espace(tmp_path / "Facil_Rappro")
    shutil.copy(FIX / "demo_releve_banque.csv", esp.dossier_banque)
    shutil.copy(FIX / "demo_grand_livre.xlsx", esp.dossier_compta)
    return TestClient(creer_app(esp)), esp


def _attendre(c, condition, delai=15):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        t = c.get("/api/tache").json()
        if condition(t):
            return t
        time.sleep(0.05)
    raise AssertionError(f"condition non atteinte : {t}")


def test_annuler_une_analyse_en_cours(client, monkeypatch):
    c, esp = client
    monkeypatch.setattr(module_espace, "lire_fichier", _lecture_lente())
    c.post("/api/analyser")
    _attendre(c, lambda t: "page" in t["message"])
    r = c.post("/api/analyser/annuler").json()
    assert r["annulation"] is True
    t = _attendre(c, lambda t: not t["en_cours"], delai=5)  # arrêt à la page suivante, pas à la fin du fichier
    assert t["annulee"] and t["message"] == "Analyse annulée" and not t["erreur"]
    assert t["resultat"] == {}
    # Rien n'est mis en cache : le fichier sera relu entièrement à la prochaine analyse.
    assert not any(f["lu"] for f in c.get("/api/etat").json()["fichiers"])
    # Relance possible aussitôt, et elle va au bout.
    monkeypatch.setattr(module_espace, "lire_fichier", vraie_lecture)
    c.post("/api/analyser")
    t = _attendre(c, lambda t: not t["en_cours"])
    assert not t["annulee"] and len(t["resultat"]["sessions"]) == 1


def test_annuler_sans_analyse_ne_fait_rien(client):
    c, _ = client
    assert c.post("/api/analyser/annuler").json() == {"en_cours": False}


def test_retirer_le_fichier_en_cours_de_lecture_arrete_l_analyse(client, monkeypatch):
    """« Changer de fichier » : retirer celui qu'on lit arrête l'analyse, puis le fichier est supprimé."""
    c, esp = client
    monkeypatch.setattr(module_espace, "lire_fichier", _lecture_lente())
    c.post("/api/analyser")
    _attendre(c, lambda t: "page" in t["message"])
    cible = next(esp.dossier_banque.iterdir())
    r = c.delete("/api/fichiers", params={"chemin": str(cible)})
    assert r.status_code == 200 and not cible.exists()
    t = c.get("/api/tache").json()
    assert not t["en_cours"] and t["annulee"]


def test_fichier_retire_avant_son_tour_est_ignore(client, monkeypatch):
    c, esp = client
    releve = next(esp.dossier_banque.iterdir())
    extrait = next(esp.dossier_compta.iterdir())
    retire_avant_lecture_de_l_extrait = []

    def lire(chemin, cote, progression=None):
        if Path(chemin) == releve and extrait.exists():
            extrait.unlink()  # l'utilisateur retire l'extrait pendant la lecture du relevé
            retire_avant_lecture_de_l_extrait.append(True)
        return vraie_lecture(chemin, cote)

    monkeypatch.setattr(module_espace, "lire_fichier", lire)
    c.post("/api/analyser")
    t = _attendre(c, lambda t: not t["en_cours"])
    assert retire_avant_lecture_de_l_extrait and not t["erreur"]
    assert t["resultat"]["erreurs"] == []  # pas d'erreur « fichier introuvable »


def test_aucun_rapprochement_est_explique_sans_montant():
    """Avant la 1.2.3, un fichier dont seul l'extrait comptable était lisible ne produisait qu'un message fugace :
    le bouton « Lancer » semblait ne rien faire."""
    from types import SimpleNamespace as NS

    from facil_rappro.api import bilan_sans_rapprochement

    f = NS(nom="etat.pdf", erreur=None, releves=[NS(cote="compta", lignes=[1] * 17)])
    msg = bilan_sans_rapprochement([f])
    assert "Aucun relevé bancaire" in msg and "extrait comptable (17 lignes)" in msg
    vide = NS(nom="scan.pdf", erreur=None, releves=[])
    assert "Aucun tableau" in bilan_sans_rapprochement([vide])
