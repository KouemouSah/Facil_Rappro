"""Validation sur les pièces réelles des pilotes. Les pièces ET les valeurs attendues restent dans datas/ (jamais
versionné, dépôt public) : ce test est ignoré en CI et s'exécute sur le poste qui détient les pièces.

Un cas = un fichier datas/attendu_*.json (motif du PDF, soldes, pointages, écritures, état attendus ; option
« precedent » : soldes du rapprochement précédent saisis à la main)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from facil_rappro.importers import lire_fichier
from facil_rappro.moteur import Compte, Parametres, controles, ecritures, etat, nouvelle_session

DATAS = Path(__file__).parent.parent / "datas"
CAS = sorted(DATAS.glob("attendu_*.json"))

pytestmark = [pytest.mark.donnees_reelles, pytest.mark.ocr,
              pytest.mark.skipif(not CAS, reason="pièces réelles absentes (normal en CI)")]


@pytest.mark.parametrize("fichier_attendu", CAS, ids=[f.stem for f in CAS])
def test_reproduit_le_rapprochement_du_comptable(fichier_attendu):
    pytest.importorskip("rapidocr_onnxruntime")
    A = json.loads(fichier_attendu.read_text(encoding="utf-8"))
    doc = next(iter(DATAS.glob(A["fichier_motif"])), None)
    if doc is None:
        pytest.skip(f"pièce absente : {A['fichier_motif']}")
    releves = lire_fichier(doc)
    b = next(r for r in releves if r.cote == "banque")
    c = next(r for r in releves if r.cote == "compta")
    assert (len(b.lignes), len(c.lignes)) == (A["lignes_banque"], A["lignes_compta"])
    assert b.solde_ouverture == Decimal(A["banque_ouverture"]) and b.solde_cloture == Decimal(A["banque_cloture"])
    assert c.solde_ouverture == Decimal(A["compta_ouverture"]) and c.solde_cloture == Decimal(A["compta_cloture"])
    p = Parametres()
    s = nouvelle_session(Compte(compte_comptable=A["compte_comptable"], devise="XAF"), b, c, p, A.get("precedent"))
    assert len(s.pointages) == A["pointages"]
    montants = {(x["mouvements"][0]["compte"] if x["mouvements"][0]["compte"] != A["compte_comptable"]
                 else x["mouvements"][1]["compte"]): x["montant"] for x in ecritures(s, p)}
    assert montants == {k: Decimal(str(v)) for k, v in A["ecritures"].items()}  # écritures passées par le comptable
    e = etat(s, p)
    assert e["banque"]["solde_rapproche"] == Decimal(A["banque_rapproche"])  # état final du comptable
    assert e["statut"] == A["statut"] and e["ecart"] == Decimal(A["ecart"])
    res = {x["code"]: x["statut"] for x in controles(s, p)}
    assert res["C3"] == res["C4"] == res["C3b"] == res["C4b"] == res["C5"] == "ok"
    for code in A.get("controles_ok", []):
        assert res[code] == "ok", code
