"""Tests de l'API locale : parcours complet dépôt → analyse → ajustement → validation → archivage."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from facil_rappro.api import creer_app
from facil_rappro.espace import Espace

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FACIL_RAPPRO_SANS_MAJ", "1")
    esp = Espace(tmp_path / "Facil_Rappro")
    shutil.copy(FIX / "demo_releve_banque.csv", esp.dossier_banque)
    shutil.copy(FIX / "demo_grand_livre.xlsx", esp.dossier_compta)
    return TestClient(creer_app(esp)), esp


def _analyser(c):
    assert c.post("/api/analyser").status_code == 200
    for _ in range(200):
        t = c.get("/api/tache").json()
        if not t["en_cours"]:
            return t
        time.sleep(0.05)
    raise AssertionError("analyse trop longue")


def test_espace_cree_automatiquement(client):
    _, esp = client
    for d in ("1_A_TRAITER/RELEVES_BANQUE", "1_A_TRAITER/EXTRAITS_COMPTABLES", "2_TRAITES", "3_PARAMETRES"):
        assert (esp.racine / d).is_dir()
    assert (esp.racine / "LISEZ-MOI.txt").exists()


def test_parcours_complet(client):
    c, esp = client
    etat = c.get("/api/etat").json()
    assert len(etat["fichiers"]) == 2
    t = _analyser(c)
    assert not t["erreur"] and len(t["resultat"]["sessions"]) == 1
    sid = t["resultat"]["sessions"][0]
    v = c.get(f"/api/sessions/{sid}").json()
    assert v["etat"]["statut"] == "equilibre"
    # Relancer l'analyse ne duplique pas le brouillon (cache par empreinte).
    assert _analyser(c)["resultat"]["sessions"] == [sid]
    # Identifier le virement en attente, avec apprentissage de la règle.
    lid = next(k for k, x in v["session"]["classements"].items() if x["compte"] == "4711")
    v = c.post(f"/api/sessions/{sid}/classer", json={"ligne": lid, "compte": "4111", "categorie": "Règlement client",
                                                       "memoriser": True}).json()
    assert v["session"]["classements"][lid]["compte"] == "4111"
    assert any(s["compte"] == "4111" for s in c.get("/api/suggestions").json()["comptes"])
    c.put("/api/entreprise", json={"nom": "DEMO INDUSTRIES SARL", "ville": "Douala"})
    assert c.get(f"/api/sessions/{sid}/apercu.pdf").headers["content-type"] == "application/pdf"
    r = c.post(f"/api/sessions/{sid}/valider", json={"utilisateur": "Testeur"}).json()
    dossier = Path(r["dossier"])
    for k in ("pdf", "excel", "csv"):
        assert Path(r["produits"][k]).exists()
    assert (dossier / "audit.json").exists()
    assert len(list((dossier / "sources").iterdir())) == 2
    assert c.get("/api/etat").json()["fichiers"] == []  # dossiers sources vidés
    assert len(c.get("/api/historique").json()) == 1
    assert c.post(f"/api/sessions/{sid}/valider", json={}).status_code == 400


def test_report_vers_periode_suivante(client):
    c, esp = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    c.post(f"/api/sessions/{sid}/valider", json={"utilisateur": "T"})
    sess = esp.stockage.sessions("valide")[0]
    prec = esp.stockage.precedent(sess["compte_id"], "2026-10-01")
    assert prec and len(prec["suspens_compta"]) == 1


def test_securite_hote_et_chemins(client):
    c, _ = client
    assert c.get("/api/version", headers={"host": "evil.example"}).status_code == 403
    assert c.get("/api/telecharger", params={"chemin": "/etc/passwd"}).status_code == 403


def test_interface_servie(client):
    c, _ = client
    r = c.get("/")
    assert r.status_code == 200 and "Easy Rappro" in r.text
    assert c.get("/app.js").status_code == 200


def test_validation_verrouille_et_csrf(client):
    c, _ = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    assert c.post(f"/api/sessions/{sid}/relancer", headers={"origin": "https://malveillant.example"}).status_code == 403
    c.post(f"/api/sessions/{sid}/valider", json={"utilisateur": "T"})
    assert c.post(f"/api/sessions/{sid}/relancer").status_code == 409
    r = c.delete("/api/fichiers", params={"chemin": str(_.racine / "3_PARAMETRES" / "facil_rappro.db")})
    assert r.status_code == 403
    r = c.get("/api/telecharger", params={"chemin": "../../etc/passwd"})
    assert r.status_code == 403


def test_validation_refusee_si_anomalie_non_confirmee(client):
    c, _ = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    v = c.get(f"/api/sessions/{sid}").json()
    pid = v["session"]["pointages"][0]["id"]
    c.delete(f"/api/sessions/{sid}/pointages/{pid}")  # crée une correspondance probable (C11)
    assert c.post(f"/api/sessions/{sid}/valider", json={}).status_code == 409
    assert c.post(f"/api/sessions/{sid}/valider", json={"forcer": True}).status_code == 200


def test_ouvrir_dossier_et_liens(client, monkeypatch):
    """« Ouvrir le dossier » accepte la racine de l'espace (refusée en 1.0.0) ; les liens externes sont filtrés."""
    from facil_rappro import systeme

    c, esp = client
    ouverts, liens = [], []
    monkeypatch.setattr(systeme, "ouvrir_dossier", ouverts.append)
    monkeypatch.setattr(systeme, "ouvrir_lien", liens.append)
    assert c.post("/api/ouvrir", json={"chemin": str(esp.racine)}).status_code == 200
    assert c.post("/api/ouvrir", json={}).status_code == 200
    assert c.post("/api/ouvrir", json={"chemin": str(esp.dossier_banque)}).status_code == 200
    assert [p.name for p in ouverts] == [esp.racine.name, esp.racine.name, esp.dossier_banque.name]
    assert c.post("/api/ouvrir", json={"chemin": str(esp.racine.parent)}).status_code == 403
    assert c.post("/api/ouvrir", json={"chemin": str(esp.racine) + "_voisin"}).status_code == 403
    assert c.post("/api/ouvrir-lien", json={"url": "https://github.com/KouemouSah/Facil_Rappro/releases/latest"}).status_code == 200
    assert c.post("/api/ouvrir-lien", json={"url": "mailto:sah@emacsah.com"}).status_code == 200
    for refuse in ("javascript:alert(1)", "file:///C:/Windows/System32/calc.exe", "ms-settings:", "https:", ""):
        assert c.post("/api/ouvrir-lien", json={"url": refuse}).status_code == 400, refuse
    assert len(liens) == 2


def test_version_et_marque(client):
    c, _ = client
    v = c.get("/api/version").json()
    assert v["produit"] == "Easy Rappro by Facil"
    assert v["editeur"]["mention"] == "Studio Facil par Emac SAH"
