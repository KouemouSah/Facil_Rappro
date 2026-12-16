"""1.2.4 : d'où vient l'écart, points à vérifier, exemplaires multiples, dates rognées (données fictives)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from facil_rappro.importers import pdf as P
from facil_rappro.importers.disposition import Mot, detecter_entete, extraire_lignes, rangees
from facil_rappro.modeles import Ligne, Releve
from facil_rappro.moteur import (
    Compte,
    Parametres,
    analyse_ecart,
    ecritures,
    etat,
    nouvelle_session,
    pointer_manuellement,
    relancer,
)
from facil_rappro.texte import reparer_date_ocr


def _doc(cote, ouverture, lignes, cloture=None):
    flux = sum((x.flux for x in lignes), Decimal(0))
    return Releve(cote=cote, fichier=f"{cote}.csv", lignes=lignes, solde_ouverture=Decimal(ouverture),
                  solde_cloture=Decimal(cloture) if cloture is not None else Decimal(ouverture) + flux,
                  debut=date(2026, 9, 1), fin=date(2026, 9, 30))


def _session(banque, compta, precedent=None):
    return nouvelle_session(Compte(compte_comptable="5210", devise="XAF"), banque, compta, Parametres(), precedent)


B = lambda i, j, lib, deb=0, cre=0: Ligne(i, "banque", date(2026, 9, j), lib, debit=Decimal(deb), credit=Decimal(cre))  # noqa: E731
C = lambda i, j, lib, deb=0, cre=0: Ligne(i, "compta", date(2026, 9, j), lib, debit=Decimal(deb), credit=Decimal(cre))  # noqa: E731


def _somme(a):
    return sum((x["montant"] for x in a["parts"]), Decimal(0))


def test_ecart_decompose_exactement():
    """Ouverture + pointage avec différence + relevé incohérent : la somme des parts est l'écart."""
    b = _doc("banque", 1000, [B("B1", 3, "VIREMENT ALPHA", deb=300), B("B2", 5, "REMISE", cre=50)], cloture=760)
    c = _doc("compta", 990, [C("C1", 2, "Fournisseur alpha", cre=250), C("C2", 5, "Remise", deb=50)])
    s = _session(b, c)
    pointer_manuellement(s, ["B1"], ["C1"], Parametres())
    a = analyse_ecart(s, Parametres())
    cles = {x["cle"]: x["montant"] for x in a["parts"]}
    assert {"pointages", "lecture_banque"} <= set(cles)
    assert _somme(a) == a["ecart"] == etat(s, Parametres())["ecart"]
    assert cles["lecture_banque"] == -10  # clôture lue 10 au-dessus des opérations : écart diminué de 10


def test_rien_d_inexplique_quand_tout_se_tient():
    b = _doc("banque", 1000, [B("B1", 3, "VIREMENT ALPHA", deb=300), B("B2", 30, "FRAIS TENUE", deb=10)])
    c = _doc("compta", 1000, [C("C1", 2, "Fournisseur alpha", cre=300)])
    a = analyse_ecart(_session(b, c), Parametres())
    assert a["parts"] == [] and a["statut"] == "equilibre"


def test_indices_de_lecture():
    b = _doc("banque", 1000, [B("B1", 3, "FRAIS", deb=500), B("B2", 4, "FRAIS", deb=500)], cloture=500)
    a = analyse_ecart(_session(b, _doc("compta", 1000, [])), Parametres())
    lecture = next(x for x in a["parts"] if x["cle"] == "lecture_banque")
    assert "B1, B2" in lecture["indices"][0]  # une ligne de 500 lue deux fois ?


def test_meme_operation_avec_frais_proposee_puis_pointee():
    b = _doc("banque", 0, [B("B1", 10, "VIREMENT ALPHA", deb=2012500)])
    c = _doc("compta", 0, [C("C1", 11, "Appro caisse", cre=2000000)])
    s = _session(b, c)
    p = Parametres()
    quasi = [v for v in analyse_ecart(s, p)["verifications"] if v["type"] == "quasi"]
    assert len(quasi) == 1 and quasi[0]["frais"] and quasi[0]["banque"] == ["B1"]
    avant = etat(s, p)["ecart"]
    pt = pointer_manuellement(s, ["B1"], ["C1"], p, frais=True)
    assert pt.mode == "frais" and etat(s, p)["ecart"] == avant  # pointer ne change pas l'écart
    assert any(x["montant"] == 12500 and "6318" in {m["compte"] for m in x["mouvements"]} for x in ecritures(s, p))
    relancer(s, p)
    assert any(x.id == pt.id for x in s.pointages)  # pointage manuel « avec frais » conservé


def test_ecriture_globale_de_frais_signalee():
    b = _doc("banque", 0, [B("B1", 30, "AGIOS SEPTEMBRE", deb=120), B("B2", 30, "FRAIS/COMM", deb=80)])
    c = _doc("compta", 0, [C("C1", 30, "AGIOS+FRAIS BANQUE", cre=260), C("C2", 1, "Remboursement frais", cre=99000)])
    v = analyse_ecart(_session(b, c), Parametres())["verifications"]
    doubles = [x for x in v if x["type"] == "double"]
    assert [x["compta"] for x in doubles] == [["C1"]]  # pas le remboursement, sans commune mesure


# ── Lecture ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("brut, attendu", [("00703/2026", "07/03/2026"), ("0703/2026", "07/03/2026"),
                                           ("07/03/2026", "07/03/2026")])
def test_date_ocr_barre_perdue(brut, attendu):
    assert reparer_date_ocr(brut) == attendu


COLS = {"date": (50, 110), "libelle": (200, 400), "date_valeur": (500, 560), "debit": (650, 720),
        "credit": (800, 870), "solde": (950, 1020)}


def _entete():
    noms = {"date": "Date", "libelle": "Libellé", "date_valeur": "Val", "debit": "Débit", "credit": "Crédit",
            "solde": "Solde"}
    return [Mot(noms[k], a, 92, b, 108) for k, (a, b) in COLS.items()]


@pytest.mark.parametrize("fragment", ["705/", "/06/0", "3/20", "V017.", "D2/2026", ")2/2026", "0/04/2026"])
def test_toutes_formes_de_date_rognee(fragment):
    mots = _entete() + [Mot(fragment, 60, 132, 100, 148), Mot("AGIOS DU MOIS", 200, 132, 380, 148),
                        Mot("30/04/2026", 500, 132, 560, 148), Mot("11.500", 672, 132, 720, 148),
                        Mot("88.500", 972, 132, 1020, 148)]
    rangs = rangees(mots)
    (ligne,), info = extraire_lignes(rangs, detecter_entete(rangs), "banque", 1, "B")
    assert ligne.date == date(2026, 4, 30) and ligne.debit == 11500 and ligne.libelle == "AGIOS DU MOIS"
    assert "non_lues" not in info


def _ligne(i, page, j, montant):
    return Ligne(f"C{i}", "compta", date(2026, 1, j), "ECRITURE", credit=Decimal(montant), page=page)


def test_un_seul_exemplaire_du_grand_livre():
    """Grand livre imprimé trois fois (avant puis après une écriture de régularisation) : compté une fois."""
    v1 = [_ligne(1, 3, 2, 100), _ligne(2, 3, 5, 200), _ligne(3, 3, 9, 300)]
    v2 = [_ligne(4, 4, 2, 100), _ligne(5, 4, 5, 200), _ligne(6, 4, 9, 300), _ligne(7, 4, 31, 50)]
    v3 = [_ligne(8, 6, 2, 100), _ligne(9, 6, 5, 200), _ligne(10, 6, 9, 300), _ligne(11, 6, 31, 50)]
    r = Releve(cote="compta", fichier="x.pdf", lignes=v1 + v2 + v3)
    infos = {(id(r), 3): {"ouverture": Decimal(1000), "cloture": Decimal(400)},
             (id(r), 4): {"ouverture": Decimal(1000), "cloture": Decimal(350)},
             (id(r), 6): {"ouverture": Decimal(1000), "cloture": Decimal(350), "totaux": [{"credit": Decimal(650)}]}}
    notes: list[str] = []
    P.un_seul_exemplaire(r, infos, notes, "x.pdf")
    assert r.pages == [6] and len(r.lignes) == 4 and [x.id for x in r.lignes] == ["C1", "C2", "C3", "C4"]
    assert r.solde_cloture == 350 and r.total_credit_annonce == 650
    assert "3 exemplaires" in notes[0] and r.alertes  # versions différentes : signalé


def test_document_sur_plusieurs_pages_non_confondu_avec_une_copie():
    r = Releve(cote="compta", fichier="x.pdf",
               lignes=[_ligne(1, 1, 2, 100), _ligne(2, 1, 5, 200), _ligne(3, 2, 9, 300), _ligne(4, 2, 12, 400)])
    P.un_seul_exemplaire(r, {}, [], "x.pdf")
    assert len(r.lignes) == 4 and r.pages == []


def test_relecture_haute_resolution_ramenee_a_l_echelle(monkeypatch):
    """Une page relue à 300 dpi transmettait des colonnes 1,5 fois trop larges à la page suivante."""
    monkeypatch.setattr(P, "_image", lambda page, dpi, rot: dpi)
    monkeypatch.setattr(P, "_ocr_image_brute", lambda dpi: [Mot("Date", 150, 300, 300, 330)])
    monkeypatch.setattr(P, "_redresse", lambda mots: mots)
    (m,) = P._ocr(object(), 0, {}, P.DPI_RELECTURE)
    assert (m.x0, m.y0, m.x1, m.y1) == (100, 200, 200, 220)


# ── Écriture globale de frais (pas de double comptabilisation) ─────────────────────────────────────────────────
def _avec_globale(montant_global):
    b = _doc("banque", 0, [B("B1", 30, "AGIOS SEPTEMBRE", deb=120), B("B2", 15, "FRAIS/COMM", deb=80),
                           B("B3", 10, "VIREMENT ALPHA", deb=2012500), B("B4", 30, "REMISE CLIENT", cre=5000)])
    c = _doc("compta", 0, [C("C1", 11, "Appro caisse", cre=2000000), C("C2", 30, "AGIOS+FRAIS BANQUE", cre=montant_global),
                           C("C3", 30, "Client beta", deb=5000)])
    return _session(b, c)


def test_ecriture_globale_exacte_reconnue_sans_double_comptabilisation():
    p = Parametres()
    s = _avec_globale(120 + 80 + 12500)  # agios + frais + frais retenus dans le virement : égalité exacte
    glob = [pt for pt in s.pointages if pt.mode == "frais_global"]
    assert len(glob) == 1 and glob[0].compta == ["C2"] and sorted(glob[0].banque) == ["B1", "B2"]
    assert any(pt.mode == "frais" and pt.banque == ["B3"] and pt.compta == ["C1"] for pt in s.pointages)
    assert not [x for x in ecritures(s, p) if {"6318", "6745"} & {m["compte"] for m in x["mouvements"]}]
    a = analyse_ecart(s, p)
    assert a["statut"] == "equilibre" and not a["parts"] and a["verifications"][0]["type"] == "info"
    relancer(s, p)
    assert len([pt for pt in s.pointages if pt.mode == "frais_global"]) == 1 and etat(s, p)["ecart"] == 0


def test_ecriture_globale_approchee_seulement_signalee():
    p = Parametres()
    s = _avec_globale(999)  # sans commune mesure exacte : on ne décide pas à la place du comptable
    assert not [pt for pt in s.pointages if pt.mode == "frais_global"]
    assert {x["compte"] for e in ecritures(s, p) for x in e["mouvements"]} >= {"6318", "6745"}
