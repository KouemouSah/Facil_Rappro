"""Tests unitaires et d'intégration sur le jeu de données fictif."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from facil_rappro.importers import lire_fichier
from facil_rappro.moteur import (
    Compte,
    Parametres,
    controles,
    depointer,
    ecritures,
    etat,
    nouvelle_session,
    pointer_manuellement,
    reclasser,
    session_depuis_json,
    session_en_json,
    suspens_pour_suite,
    vue_complete,
)
from facil_rappro.texte import fmt_montant, lire_date, lire_montant

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module", autouse=True)
def jeu():
    if not (FIX / "demo_grand_livre.xlsx").exists():
        from tests.fixtures import generer  # noqa: F401  (import pour exécution)

        generer.main()


@pytest.mark.parametrize("brut, attendu", [
    ("3.418.275", "3418275"), ("3 418 274,61", "3418274.61"), ("57.318204", "57318204"), ("1180.000", "1180000"),
    ("11.500", "11500"), ("-1 200,50", "-1200.50"), ("(300)", "-300"), ("12.5", "12.5"), ("", None), ("—", None),
])
def test_lire_montant(brut, attendu):
    v = lire_montant(brut)
    assert (str(v) if v is not None else None) == attendu


@pytest.mark.parametrize("brut, attendu", [
    ("31/10/2026", "2026-10-31"), ("29/09/26", "2026-09-29"), ("2026-08-01", "2026-08-01"), ("24-nov.-2026", "2026-11-24"),
    ("32/13/2026", None),
])
def test_lire_date(brut, attendu):
    d = lire_date(brut)
    assert (d.isoformat() if d else None) == attendu


def test_fmt_montant_ne_masque_pas_les_centimes():
    assert fmt_montant(Decimal("28078768.43"), 0) == "28 078 768,43"
    assert fmt_montant(-152818) == "-152\u00a0818"


def _session(fichier_banque="demo_releve_banque.csv"):
    (b,) = lire_fichier(FIX / fichier_banque, "banque")
    (c,) = lire_fichier(FIX / "demo_grand_livre.xlsx", "compta")
    p = Parametres()
    return nouvelle_session(Compte(id="demo", intitule="Banque Démo", compte_comptable="52110000", journal="BQ1", devise="XAF"),
                            b, c, p), p


def test_import_csv_et_excel():
    (b,) = lire_fichier(FIX / "demo_releve_banque.csv", "banque")
    (c,) = lire_fichier(FIX / "demo_grand_livre.xlsx", "compta")
    assert len(b.lignes) == 12 and len(c.lignes) == 9
    assert b.numero_compte == "00012345678"
    assert c.numero_compte == "52110000"
    assert b.solde_ouverture == 5_250_000 and c.solde_ouverture == 5_250_000
    assert b.debut.isoformat() == "2026-09-01" and b.fin.isoformat() == "2026-09-30"
    assert all(not ligne.alertes for ligne in b.lignes)


def test_import_pdf_texte_identique_au_csv():
    (pdf,) = lire_fichier(FIX / "demo_releve_banque.pdf", "banque")
    (csv_,) = lire_fichier(FIX / "demo_releve_banque.csv", "banque")
    assert pdf.methode == "pdf-texte"
    assert [ligne.flux for ligne in pdf.lignes] == [ligne.flux for ligne in csv_.lignes]
    assert pdf.solde_cloture == csv_.solde_cloture


def test_rapprochement_complet():
    s, p = _session()
    e = etat(s, p)
    assert e["statut"] == "equilibre", e
    assert e["ecart"] == 0
    modes = sorted(pt.mode for pt in s.pointages)
    assert modes.count("combinaison") == 1  # remise de 2 chèques
    ecr = {x["mouvements"][0]["compte"] if x["mouvements"][0]["debit"] and x["mouvements"][0]["compte"] != "52110000"
           else x["mouvements"][1]["compte"]: x["montant"] for x in ecritures(s)}
    assert ecr["6318"] == 39_500
    assert ecr["6745"] == 18_750
    assert ecr["4711"] == 150_000
    suspens = [a for a in e["banque"]["ajustements"]]
    assert len(suspens) == 1 and suspens[0]["flux"] == -228_000


def test_controles():
    s, p = _session()
    res = {c["code"]: c["statut"] for c in controles(s, p)}
    assert res["C3"] == "ok" and res["C4"] == "ok" and res["C8"] == "ok"
    assert res["C10"] == "alerte"  # virement non identifié en 4711


def test_pointage_manuel_et_depointage():
    s, p = _session()
    pt = s.pointages[0]
    depointer(s, pt.id, p)
    # Les deux lignes se compensent dans l'état, mais la correspondance probable doit être signalée
    # et la ligne bancaire ne doit pas être proposée à la comptabilisation (risque de doublon).
    assert any(c["code"] == "C11" and c["statut"] == "erreur" for c in controles(s, p))
    assert all(pt.banque[0] not in x["lignes"] for x in ecritures(s))
    pointer_manuellement(s, pt.banque, pt.compta, p)
    assert etat(s, p)["statut"] == "equilibre"
    with pytest.raises(ValueError):
        pointer_manuellement(s, pt.banque, pt.compta, p)


def test_reclassement_utilisateur_conserve():
    s, p = _session()
    inconnu = next(lid for lid, c in s.classements.items() if c["compte"] == "4711")
    reclasser(s, inconnu, p, compte="4111", categorie="Règlement client", action="a_comptabiliser")
    assert s.classements[inconnu]["compte"] == "4111"
    assert any(x["mouvements"][1]["compte"] == "4111" for x in ecritures(s))


def test_serialisation_aller_retour():
    s, p = _session()
    s2 = session_depuis_json(session_en_json(s))
    assert etat(s2, p) == etat(s, p)
    assert vue_complete(s2, p)["explication"] == vue_complete(s, p)["explication"]


def test_report_des_suspens_sur_periode_suivante():
    s, p = _session()
    rep = suspens_pour_suite(s)
    assert len(rep["suspens_compta"]) == 1  # chèque 1003 non encaissé
    # Solde comptable d'ouverture suivant = clôture + écritures passées au 30/09.
    assert Decimal(str(rep["solde_compta"])) == s.compta.solde_cloture - 39_500 - 18_750 + 150_000


@pytest.mark.ocr
def test_ocr_releve_scanne():
    pytest.importorskip("rapidocr_onnxruntime")
    (r,) = lire_fichier(FIX / "demo_releve_banque_scanne.pdf", "banque")
    (csv_,) = lire_fichier(FIX / "demo_releve_banque.csv", "banque")
    assert r.methode == "pdf-ocr"
    assert [ligne.flux for ligne in r.lignes] == [ligne.flux for ligne in csv_.lignes]
    assert r.solde_cloture == csv_.solde_cloture
