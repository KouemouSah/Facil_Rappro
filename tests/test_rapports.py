"""Présentation des banques : état en comptes réciproques et compte général (jeu fictif)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from facil_rappro import rapports
from facil_rappro.moteur import vue_complete
from tests.test_moteur import _session, jeu  # noqa: F401  (fixture de génération du jeu)


@pytest.fixture()
def vue():
    s, p = _session()
    return vue_complete(s, p)


def test_comptes_reciproques_se_recoupent(vue):
    er = rapports.etat_comptes_reciproques(vue)
    e = vue["etat"]
    assert er["gauche"]["solde_rapproche"] == Decimal(str(e["compta"]["solde_rapproche"]))
    assert er["droite"]["solde_rapproche"] == Decimal(str(e["banque"]["solde_rapproche"]))
    assert er["ecart"] == Decimal(str(e["ecart"]))
    for cote, entree_au_debit in ((er["gauche"], True), (er["droite"], False)):
        rangs = cote["rangs"]
        depart = next(r for r in rangs if r["libelle"] == "Solde à rapprocher")
        total = next(r for r in rangs if r["type"] == "total")
        sens = 1 if entree_au_debit else -1
        solde = sens * ((depart["debit"] or 0) - (depart["credit"] or 0))
        assert solde + sens * (total["debit"] - total["credit"]) == cote["solde_rapproche"]
        regs = [r for r in rangs if r["type"] == "regularisation"]
        assert sum((r["debit"] or 0) for r in regs) == total["debit"]
        assert sum((r["credit"] or 0) for r in regs) == total["credit"]


def test_frais_regroupes_par_nature(vue):
    er = rapports.etat_comptes_reciproques(vue)
    libelles = [r["libelle"] for r in er["gauche"]["rangs"] if r["type"] == "regularisation"]
    assert sum(lib.startswith("Frais et commissions bancaires") for lib in libelles) <= 1


def test_compte_general_apres_ecritures(vue):
    rangs = rapports.compte_general(vue)
    s = vue["session"]
    assert rangs[0]["solde"] == Decimal(str(s["compta"]["solde_ouverture"]))
    a_passer = [r for r in rangs if r["type"] == "a_passer"]
    assert len(a_passer) == len(vue["ecritures"])
    total = rangs[-1]
    assert total["type"] == "total" and total["solde"] == rangs[0]["solde"] + total["debit"] - total["credit"]
    # Après les écritures à passer, le compte est au solde comptable rapproché (hors opérations à justifier).
    a_justifier = sum((Decimal(str(a["flux"])) for a in vue["etat"]["compta"]["a_justifier"]), Decimal(0))
    assert total["solde"] == Decimal(str(vue["etat"]["compta"]["solde_rapproche"])) - a_justifier


def test_pdf_et_excel_contiennent_la_presentation_banque(vue, tmp_path):
    import pymupdf
    from openpyxl import load_workbook

    p = rapports.pdf(vue, {"nom": "Démo"}, tmp_path / "r.pdf")
    texte = " ".join(page.get_text() for page in pymupdf.open(p))
    assert "CHEZ NOUS" in texte and "Compte général" in texte and "Solde rapproché" in texte
    pages = pymupdf.open(p)
    assert pages[-1].rect.width > pages[-1].rect.height  # pages paysage
    wb = load_workbook(rapports.excel(vue, {"nom": "Démo"}, tmp_path / "r.xlsx"))
    assert {"État (comptes réciproques)", "Compte général"} <= set(wb.sheetnames)
