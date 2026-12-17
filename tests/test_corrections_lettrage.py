"""1.2.3 : lettrage stable, corrections des données lues, image de la page, lecture plus sûre (données fictives)."""

from __future__ import annotations

import shutil
from datetime import date
from decimal import Decimal

import pytest

from facil_rappro.importers import pdf as P
from facil_rappro.importers.disposition import Mot
from facil_rappro.modeles import Ligne, Releve
from facil_rappro.moteur import (
    Compte,
    Parametres,
    ajouter_ligne,
    code_lettrage,
    controles,
    depointer,
    modifier_ligne,
    modifier_soldes,
    nouvelle_session,
    pointer_manuellement,
    relancer,
    session_depuis_json,
    session_en_json,
    supprimer_ligne,
)

from .test_api import FIX, _analyser, client  # noqa: F401  (fixture)


def _session():
    b = Releve(cote="banque", fichier="b.csv", solde_ouverture=Decimal(1000), solde_cloture=Decimal(700),
               debut=date(2026, 9, 1), fin=date(2026, 9, 30))
    c = Releve(cote="compta", fichier="c.xlsx", solde_ouverture=Decimal(1000), solde_cloture=Decimal(700))
    b.lignes = [Ligne("B1", "banque", date(2026, 9, 3), "VIREMENT ALPHA", debit=Decimal(100)),
                Ligne("B2", "banque", date(2026, 9, 8), "VIREMENT BETA", debit=Decimal(200)),
                Ligne("B3", "banque", date(2026, 9, 9), "REMISE GAMMA", credit=Decimal(50)),
                Ligne("B4", "banque", date(2026, 9, 9), "FRAIS GAMMA", debit=Decimal(50))]
    c.lignes = [Ligne("C1", "compta", date(2026, 9, 2), "Fournisseur alpha", credit=Decimal(100)),
                Ligne("C2", "compta", date(2026, 9, 7), "Fournisseur beta", credit=Decimal(200))]
    return nouvelle_session(Compte(compte_comptable="5210"), b, c, Parametres())


# ── Lettrage ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("n, code", [(0, "AA"), (1, "AB"), (25, "AZ"), (26, "BA"), (675, "ZZ"), (676, "AAA")])
def test_codes_de_lettrage(n, code):
    assert code_lettrage(n) == code


def test_lettrage_stable_et_jamais_reattribue():
    p, s = Parametres(), _session()
    codes = {pt.code for pt in s.pointages}
    assert codes == {"AA", "AB"}
    relancer(s, p)
    assert {pt.code for pt in s.pointages} == codes  # relancer ne renumérote pas
    depointer(s, "AA", p)  # par son code
    assert "AA" not in {pt.code for pt in s.pointages}
    pt = pointer_manuellement(s, ["B1"], ["C1"], p)
    assert pt.code == "AC"  # le code dépointé n'est pas repris
    s2 = session_depuis_json(session_en_json(s))
    assert {x.code for x in s2.pointages} == {"AB", "AC"} and s2.lettrage_suivant == s.lettrage_suivant


def test_brouillon_ancien_sans_code_recoit_des_codes():
    d = session_en_json(_session())
    for pt in d["pointages"]:
        pt.pop("code")
    d.pop("lettrage_suivant")
    s = session_depuis_json(d)
    assert sorted(pt.code for pt in s.pointages) == ["AA", "AB"]


def test_depointer_un_code_inconnu():
    with pytest.raises(ValueError):
        depointer(_session(), "ZZ", Parametres())


# ── Corrections des données lues ─────────────────────────────────────────────
def test_corriger_un_montant_defait_le_lettrage_et_repointe():
    p, s = Parametres(), _session()
    b2 = s.index()["B2"]
    b2.alertes = ["montant corrigé par le solde courant (lu : 2000)"]
    assert next(c for c in controles(s, p) if c["code"] == "C3c")["statut"] == "alerte"
    modifier_ligne(s, "B2", {"debit": "210"}, p)
    assert b2.debit == 210 and b2.verifiee and "corrigée à la main" in b2.alertes[0]
    assert not any("B2" in pt.banque for pt in s.pointages)  # 210 ≠ 200 : plus de correspondance
    assert s.journal[-2]["action"] == "correction de ligne" and s.journal[-2]["avant"] == {"debit": 200}
    assert "C3c" not in {c["code"] for c in controles(s, p) if c["statut"] == "alerte"}  # ligne vérifiée


def test_confirmer_une_ligne_sans_la_changer():
    p, s = Parametres(), _session()
    s.index()["B1"].alertes = ["date d'opération rognée au scan : date de valeur retenue"]
    modifier_ligne(s, "B1", {}, p)
    assert s.index()["B1"].verifiee and s.journal[-1]["action"] == "ligne confirmée"
    assert any("B1" in pt.banque for pt in s.pointages)  # lettrage conservé


@pytest.mark.parametrize("champs", [{"debit": "abc"}, {"date": "31/02/2026"}, {"debit": "5", "credit": "5"}])
def test_correction_refusee_si_valeur_invalide(champs):
    with pytest.raises(ValueError):
        modifier_ligne(_session(), "B1", champs, Parametres())


def test_ajouter_puis_supprimer_une_ligne():
    p, s = Parametres(), _session()
    ligne = ajouter_ligne(s, "compta", {"date": "09/09/2026", "libelle": "Frais", "credit": "50"}, p)
    assert ligne.id == "MC1" and ligne.verifiee
    supprimer_ligne(s, "B3", p)
    assert "B3" not in s.index() and s.journal[-2]["action"] == "suppression de ligne"
    assert s.journal[-2]["valeurs"]["credit"] == 50
    with pytest.raises(ValueError):
        ajouter_ligne(s, "compta", {"date": "09/09/2026", "debit": "1", "credit": "1"}, p)


def test_corriger_un_solde_mal_lu():
    p, s = Parametres(), _session()
    modifier_soldes(s, "banque", {"solde_cloture": "1 700"})
    assert s.banque.solde_cloture == 1700 and s.journal[-1]["avant"] == {"solde_cloture": 700}
    assert next(c for c in controles(s, p) if c["code"] == "C3")["statut"] == "erreur"


# ── API ─────────────────────────────────────────────────────────────────────
def test_api_corrections_et_image_de_page(client, tmp_path):  # noqa: F811
    c, esp = client
    for f in esp.dossier_banque.iterdir():
        f.unlink()
    shutil.copy(FIX / "demo_releve_banque.pdf", esp.dossier_banque)
    sid = _analyser(c)["resultat"]["sessions"][0]
    v = c.get(f"/api/sessions/{sid}").json()
    ligne = v["session"]["banque"]["lignes"][0]
    code = v["session"]["pointages"][0]["code"]
    assert code == "AA"
    r = c.put(f"/api/sessions/{sid}/lignes/{ligne['id']}", json={"libelle": "LIBELLE CORRIGE"})
    assert r.status_code == 200 and r.json()["session"]["banque"]["lignes"][0]["libelle"] == "LIBELLE CORRIGE"
    # Les requêtes qui modifient l'état sont faites hors des assert (supprimés avec python -O).
    refus = c.put(f"/api/sessions/{sid}/lignes/{ligne['id']}", json={"debit": "x"})
    assert refus.status_code == 400
    ajout = c.post(f"/api/sessions/{sid}/lignes", json={"cote": "banque", "date": "2026-09-30", "debit": "12"})
    assert ajout.status_code == 200
    depointe = c.delete(f"/api/sessions/{sid}/pointages/{code}")
    assert depointe.status_code == 200
    encore = c.delete(f"/api/sessions/{sid}/pointages/{code}")
    assert encore.status_code == 404
    img = c.get(f"/api/sessions/{sid}/page", params={"cote": "banque", "page": 1})
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.content[:4] == b"\x89PNG"
    assert c.get(f"/api/sessions/{sid}/page", params={"cote": "banque", "page": 99}).status_code == 404
    assert c.get(f"/api/sessions/{sid}/page", params={"cote": "../x", "page": 1}).status_code == 400
    assert c.get(f"/api/sessions/{sid}/page", params={"cote": "compta", "page": 1}).status_code == 404  # xlsx


# ── Lecture ─────────────────────────────────────────────────────────────────
def test_fils_ocr_bornes_sous_windows_seulement():
    assert P.fils_ocr(22, "win32") == 8 and P.fils_ocr(8, "win32") == 4 and P.fils_ocr(1, "win32") == 1
    assert P.fils_ocr(22, "linux") is None


def _page(soldes_lus):
    """Page fictive : en-tête, ouverture 1000, puis des débits de 100 avec les soldes donnés."""
    mots = [Mot("Date", 50, 92, 110, 108), Mot("Libellé", 200, 92, 400, 108), Mot("Débit", 650, 92, 720, 108),
            Mot("Crédit", 800, 92, 870, 108), Mot("Solde", 950, 92, 1020, 108),
            Mot("SOLDE AU 01/09/2026", 200, 112, 400, 128), Mot("1.000", 980, 112, 1020, 128)]
    for i, solde in enumerate(soldes_lus):
        y = 140 + 30 * i
        mots += [Mot(f"0{i + 2}/09/2026", 50, y - 8, 110, y + 8), Mot("PRELEVEMENT", 200, y - 8, 380, y + 8),
                 Mot("100", 696, y - 8, 720, y + 8), Mot(solde, 1020 - 8 * len(solde), y - 8, 1020, y + 8)]
    return mots


def test_ruptures_apres_reparation_seulement():
    assert P.ruptures(_page(["900", "800", "700"])) == (0, 3)
    assert P.ruptures(_page(["900", "300", "700"]))[0] == 0  # un solde mal lu : réparé, pas de relecture
    assert P.ruptures(_page(["900", "500", "300"]))[0] > 0  # le solde ne suit plus : à relire


def test_relecture_garde_la_meilleure(monkeypatch):
    mauvaise, bonne = _page(["900", "500", "300"]), _page(["900", "800", "700"])
    monkeypatch.setattr(P, "_ocr", lambda page, rot, memo, dpi=200: bonne)
    mots, note = P.relire_si_incoherente(object(), mauvaise, {})
    assert mots is bonne and "→ 0" in note
    monkeypatch.setattr(P, "_ocr", lambda page, rot, memo, dpi=200: mauvaise)
    mots, note = P.relire_si_incoherente(object(), mauvaise, {})
    assert mots is mauvaise and "sans amélioration" in note
    assert P.relire_si_incoherente(object(), bonne, {}) == (bonne, "")


def test_rangee_chiffree_non_interpretee_signalee():
    from facil_rappro.importers.disposition import detecter_entete, extraire_lignes, rangees

    mots = _page(["900"]) + [Mot("XX", 50, 172, 70, 188), Mot("OPERATION SANS DATE", 200, 172, 380, 188),
                             Mot("250", 696, 172, 720, 188), Mot("650", 996, 172, 1020, 188)]
    rangs = rangees(mots)
    lignes, info = extraire_lignes(rangs, detecter_entete(rangs), "banque", 1, "B")
    assert len(lignes) == 1 and info["non_lues"] and "OPERATION SANS DATE" in info["non_lues"][0]


def test_api_liste_des_rapprochements_pour_le_selecteur(client):  # noqa: F811
    c, esp = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    (x,) = c.get("/api/rapprochements").json()
    assert x["id"] == sid and x["statut"] == "brouillon" and x["statut_ecart"] == "equilibre"
    assert set(x) >= {"intitule", "debut", "fin", "a_traiter", "ecart", "devise"}
