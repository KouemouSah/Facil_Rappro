"""Validation sur les pièces réelles du pilote. Les pièces ET les valeurs attendues restent dans datas/ (jamais
versionné, dépôt public) : ce test est ignoré en CI et s'exécute sur le poste qui détient les pièces."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from facil_rappro.importers import lire_fichier
from facil_rappro.moteur import Compte, Parametres, controles, ecritures, etat, nouvelle_session

DATAS = Path(__file__).parent.parent / "datas"
ATTENDU_F = DATAS / "attendu_pilote.json"
A = json.loads(ATTENDU_F.read_text(encoding="utf-8")) if ATTENDU_F.exists() else None
DOC = next(iter(DATAS.glob(A["fichier_motif"])), None) if A else None

pytestmark = [pytest.mark.donnees_reelles, pytest.mark.ocr,
              pytest.mark.skipif(DOC is None, reason="pièces réelles absentes (normal en CI)")]


def test_pilote_reproduit_le_rapprochement_du_comptable():
    pytest.importorskip("rapidocr_onnxruntime")
    releves = lire_fichier(DOC)
    b = next(r for r in releves if r.cote == "banque")
    c = next(r for r in releves if r.cote == "compta")
    assert (len(b.lignes), len(c.lignes)) == (A["lignes_banque"], A["lignes_compta"])
    assert b.solde_ouverture == Decimal(A["banque_ouverture"]) and b.solde_cloture == Decimal(A["banque_cloture"])
    assert c.solde_ouverture == Decimal(A["compta_ouverture"]) and c.solde_cloture == Decimal(A["compta_cloture"])
    p = Parametres()
    s = nouvelle_session(Compte(compte_comptable=A["compte_comptable"], devise="XAF"), b, c, p)
    assert len(s.pointages) == A["pointages"]
    montants = {x["mouvements"][0]["compte"]: x["montant"] for x in ecritures(s)}
    assert montants == A["ecritures"]  # écritures passées par le comptable (pièce 2/3)
    e = etat(s, p)
    assert e["banque"]["solde_rapproche"] == Decimal(A["banque_rapproche"])  # état final (pièce 3/3)
    assert e["statut"] == A["statut"] and e["ecart"] == Decimal(A["ecart"])
    res = {x["code"]: x["statut"] for x in controles(s, p)}
    assert res["C3"] == res["C4"] == res["C3b"] == res["C4b"] == res["C5"] == "ok"
