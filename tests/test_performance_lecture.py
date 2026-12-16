"""Lecture des scans : orientation sans OCR inutile, pages ignorées, PDF refermé, journal des durées."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest

from facil_rappro.importers import pdf as P
from facil_rappro.importers.disposition import Mot

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("texte, attendu", [
    ("ETATDERAPPR0CHEMENT BANCAIREDU 01/01/2026", True),  # zéro lu à la place du O
    ("ETAT DE RAPPROCHEMENT", True), ("CRITERE(S)DE TRI:", True),
    ("EXTRAIT DE COMPTE DU 01/09/2026 VIREMENT CLIENT", False), ("Comptes generaux Solde au 31/08/26", False),
])
def test_page_ignoree_tolere_l_ocr(texte, attendu):
    assert P.page_ignoree(texte) is attendu


def _tableau(a_l_endroit: bool) -> list[Mot]:
    """Mots d'un en-tête lu à l'endroit (Date à gauche des montants), ou du charabia d'une page à l'envers."""
    if not a_l_endroit:
        return [Mot("ƎꓕⱯᗡ", 900, 10, 960, 26), Mot("ʇıqəᗡ", 100, 10, 160, 26)]
    noms = [("Date", 50, 110), ("Libellé", 200, 300), ("Débit", 650, 720), ("Crédit", 800, 870), ("Solde", 950, 1020)]
    return [Mot(t, a, 92, b, 108) for t, a, b in noms]


def test_page_couchee_une_seule_passe_quand_le_sens_est_connu(monkeypatch):
    """Avant : 3 OCR complets par page couchée (droit, 90°, 270°). Maintenant : la détection seule dit que la page
    est couchée, puis on lit d'abord dans le sens qui a marché à la page précédente."""
    lus = []

    def faux_ocr(page, rotation, memo):
        memo["passes"] = memo.get("passes", 0) + 1
        lus.append(rotation)
        return _tableau(rotation == 270)

    monkeypatch.setattr(P, "_ocr", faux_ocr)
    monkeypatch.setattr(P, "_page_couchee", lambda page: True)

    class Page:
        def get_text(self, _):
            return []

    memo: dict = {}
    P.mots_page(Page(), True, memo)  # 1re page : 90° échoue, 270° réussit
    assert lus == [90, 270] and memo["rotation"] == 270
    lus.clear()
    P.mots_page(Page(), True, memo)  # pages suivantes : directement 270°
    assert lus == [270] and memo["passes"] == 1


def test_page_droite_une_seule_passe(monkeypatch):
    lus = []
    monkeypatch.setattr(P, "_page_couchee", lambda page: False)
    monkeypatch.setattr(P, "_ocr", lambda page, rot, memo: lus.append(rot) or _tableau(True))

    class Page:
        def get_text(self, _):
            return []

    P.mots_page(Page(), True, {})
    assert lus == [0]


@pytest.mark.ocr
def test_pdf_referme_et_journal_des_durees(tmp_path, caplog):
    """Le PDF est refermé après lecture (sous Windows, sinon impossible de le retirer) ; chaque page est journalisée."""
    pytest.importorskip("rapidocr_onnxruntime")
    import pymupdf

    src = tmp_path / "releve.pdf"
    shutil.copy(FIX / "demo_releve_banque_scanne.pdf", src)
    ouverts = []
    vrai_open = pymupdf.open

    def espion(*a, **k):
        doc = vrai_open(*a, **k)
        ouverts.append(doc)
        return doc

    pymupdf.open = espion
    try:
        with caplog.at_level(logging.INFO, logger="facil_rappro.lecture"):
            (r,) = P.lire_pdf(str(src), "banque")
    finally:
        pymupdf.open = vrai_open
    assert r.lignes and all(d.is_closed for d in ouverts)
    messages = [m for m in caplog.messages if "releve.pdf" in m]
    assert any("p.1/" in m and "passe(s) OCR" in m for m in messages)
    assert any("page(s) lue(s) en" in m for m in messages)


def test_retirer_un_fichier_verrouille_renvoie_409(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from facil_rappro.api import creer_app
    from facil_rappro.espace import Espace

    monkeypatch.setenv("FACIL_RAPPRO_SANS_MAJ", "1")
    esp = Espace(tmp_path / "Facil_Rappro")
    f = esp.dossier_banque / "releve.csv"
    shutil.copy(FIX / "demo_releve_banque.csv", f)

    def verrouille(self, *a, **k):
        raise PermissionError(32, "fichier utilisé par un autre processus")

    monkeypatch.setattr(Path, "unlink", verrouille)
    r = TestClient(creer_app(esp)).delete("/api/fichiers", params={"chemin": str(f)})
    assert r.status_code == 409 and "ouvert" in r.json()["detail"]
