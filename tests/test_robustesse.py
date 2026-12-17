"""Non-régression des défauts relevés sur un rapprochement réel (relevé scanné annoté à la main).

Les données sont FICTIVES : elles reproduisent la forme des défauts, pas les pièces du client.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from facil_rappro.importers import disposition as D
from facil_rappro.importers import pdf as P
from facil_rappro.importers.disposition import (
    Mot,
    colonne_de,
    extraire_lignes,
    rangees,
    reparer_par_solde,
)
from facil_rappro.modeles import Ligne, Releve
from facil_rappro.moteur import (
    LIGNE_OUVERTURE,
    Compte,
    Parametres,
    controles,
    ecritures,
    etat,
    explication,
    nouvelle_session,
    suspens_pour_suite,
)
from facil_rappro.texte import reparer_date_ocr

# ── Lecture ─────────────────────────────────────────────────────────────────
COLS = {"date": (50, 110), "libelle": (200, 400), "date_valeur": (500, 560), "debit": (650, 720),
        "credit": (800, 870), "solde": (950, 1020)}


def _rangee(y: float, date_op: str, libelle: str, debit: str = "", credit: str = "", solde: str = "") -> list[Mot]:
    mots = [Mot(date_op, 50, y - 8, 110, y + 8), Mot(libelle, 200, y - 8, 380, y + 8),
            Mot(date_op, 500, y - 8, 560, y + 8)]
    for texte, (_, x1) in ((debit, COLS["debit"]), (credit, COLS["credit"]), (solde, COLS["solde"])):
        if texte:
            mots.append(Mot(texte, x1 - 8 * len(texte), y - 8, x1, y + 8))
    return mots


def _entete(y: float = 100, credit: str = "Crédit") -> list[Mot]:
    noms = {"date": "Date", "libelle": "Libellé", "date_valeur": "Val", "debit": "Débit", "credit": credit,
            "solde": "Solde"}
    return [Mot(noms[k], a, y - 8, b, y + 8) for k, (a, b) in COLS.items()]


@pytest.mark.parametrize("brut, attendu", [
    ("07109/2026", "07/09/2026"), ("27110/2026", "27/10/2026"), ("07/09l2026", "07/09/2026"),
    ("07/09/2026", "07/09/2026"), ("VIREMENT", "VIREMENT"), ("45199/2026", "45199/2026"),
])
def test_date_ocr_barre_lue_comme_un(brut, attendu):
    assert reparer_date_ocr(brut) == attendu


@pytest.mark.parametrize("brut, attendu", [
    ("Gredit", "credit"), ("Crédit", "credit"), ("Debil", "debit"), ("Solde", "solde"), ("CLIENT", None),
    ("Agence", None),
])
def test_entete_abime_par_un_cachet(brut, attendu):
    assert colonne_de(brut) == attendu


def test_colonne_credit_mal_lue_ne_bascule_plus_dans_le_libelle():
    """En-tête « Gredit » (cachet) : avant, les crédits finissaient dans le libellé avec un montant nul."""
    mots = _entete(credit="Gredit") + _rangee(140, "29/09/2026", "REMISE CHEQUE", credit="145.600", solde="1.145.600")
    rangs = rangees(mots)
    entete = D.detecter_entete(rangs)
    assert entete and "credit" in entete.colonnes
    (ligne,), _ = extraire_lignes(rangs, entete, "banque", 1, "B")
    assert ligne.credit == Decimal("145600") and "145" not in ligne.libelle


def test_dates_abimees_ne_font_plus_perdre_de_lignes():
    mots = _entete() + _rangee(140, "07109/2026", "VIREMENT ALPHA", debit="3.000", solde="97.000") \
        + _rangee(170, "07/09/2026", "VIREMENT BETA", debit="2.000", solde="95.000")
    rangs = rangees(mots)
    lignes, _ = extraire_lignes(rangs, D.detecter_entete(rangs), "banque", 1, "B")
    assert [(lg.date, lg.debit) for lg in lignes] == [(date(2026, 9, 7), 3000), (date(2026, 9, 7), 2000)]


def test_pied_de_page_ne_pollue_pas_le_dernier_libelle():
    mots = _entete() + _rangee(140, "15/10/2026", "MAD AUTRE 52", debit="640.000", solde="100.000") \
        + _rangee(170, "15/10/2026", "VIREMENT GAMMA", debit="10.000", solde="90.000") \
        + [Mot("NOTA: MERCI DE VOTRE CONFIANCE", 200, 600, 700, 616)] \
        + [Mot("Page 1 sur 2", 800, 640, 900, 656), Mot("SIEGE SOCIAL : rue fictive", 200, 660, 500, 676)]
    rangs = rangees(mots)
    lignes, _ = extraire_lignes(rangs, D.detecter_entete(rangs), "banque", 1, "B")
    assert [lg.libelle for lg in lignes] == ["MAD AUTRE 52", "VIREMENT GAMMA"]


def test_suite_de_libelle_proche_toujours_rattachee():
    mots = _entete() + _rangee(140, "15/10/2026", "VIREMENT DELTA", debit="640.000", solde="100.000") \
        + [Mot("FACTURE 12", 200, 157, 320, 171)]
    rangs = rangees(mots)
    (ligne,), _ = extraire_lignes(rangs, D.detecter_entete(rangs), "banque", 1, "B")
    assert ligne.libelle == "VIREMENT DELTA FACTURE 12"


def test_page_sans_entete_garde_sa_premiere_ligne(monkeypatch):
    """Page 2 sans en-tête répété, première opération plus haut que l'en-tête de la page 1 : elle était perdue."""
    page1 = [Mot("RELEVE DE COMPTE IBAN", 50, 20, 400, 36)] + _entete(y=700) \
        + _rangee(740, "15/10/2026", "VIREMENT UN", debit="1.000", solde="99.000")
    page2 = [Mot("REPORT SOLDE", 400, 620, 520, 636), Mot("99.000", 960, 620, 1020, 636)] \
        + _rangee(650, "15/10/2026", "FRAIS/COMM", debit="250", solde="98.750") \
        + _rangee(680, "16/10/2026", "VIREMENT DEUX", credit="1.250", solde="100.000")
    pages = iter([(page1, "pdf-ocr"), (page2, "pdf-ocr")])
    monkeypatch.setattr(P, "mots_page", lambda page, ocr, memo=None: next(pages))

    class FauxDoc(list):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    import pymupdf
    monkeypatch.setattr(pymupdf, "open", lambda chemin: FauxDoc([object(), object()]))
    (r,) = P.lire_pdf("faux.pdf", "banque")
    assert [lg.libelle for lg in r.lignes] == ["VIREMENT UN", "FRAIS/COMM", "VIREMENT DEUX"]
    assert r.lignes[1].debit == 250


def _ligne(i, jour, libelle, debit=0, credit=0, solde=None, cote="banque"):
    return Ligne(id=f"{'B' if cote == 'banque' else 'C'}{i}", cote=cote, date=date(2026, 9, jour), libelle=libelle,
                 debit=Decimal(debit), credit=Decimal(credit), solde=Decimal(solde) if solde is not None else None)


def test_montants_illisibles_consecutifs_deduits_du_solde():
    """Trois crédits de suite lus à 0 : chaque solde est lu, chaque montant s'en déduit."""
    rel = Releve(cote="banque", fichier="x", solde_ouverture=Decimal(1000), solde_cloture=Decimal(5450))
    rel.lignes = [_ligne(1, 29, "REMISE", solde=1200), _ligne(2, 29, "APPRO", solde=3200),
                  _ligne(3, 29, "APPRO", solde=5500), _ligne(4, 30, "FRAIS", debit=50, solde=5450)]
    reparer_par_solde(rel)
    assert [lg.flux for lg in rel.lignes] == [200, 2000, 2300, -50]
    assert all("solde courant" in lg.alertes[0] for lg in rel.lignes[:3])


# ── Moteur ──────────────────────────────────────────────────────────────────
def _releves(banque: list[Ligne], compta: list[Ligne], b_ouv, c_ouv):
    b = Releve(cote="banque", fichier="b", lignes=banque, debut=date(2026, 9, 1), fin=date(2026, 9, 30),
               solde_ouverture=Decimal(b_ouv), devise="XAF")
    c = Releve(cote="compta", fichier="c", lignes=compta, debut=date(2026, 9, 1), fin=date(2026, 9, 30),
               solde_ouverture=Decimal(c_ouv), devise="XAF")
    b.solde_cloture = b.solde_ouverture + sum(lg.flux for lg in banque)
    c.solde_cloture = c.solde_ouverture + sum(lg.flux for lg in compta)
    return b, c


def test_suspens_du_rapprochement_precedent_saisi_a_la_main():
    """Soldes précédents saisis (banque 1 275 000, compta 1 000 000) : les 275 000 de suspens sont débités le 01/09."""
    b, c = _releves([_ligne(1, 1, "VRT REGLEMENT", debit=275000), _ligne(2, 5, "VIREMENT CLIENT", credit=50000)],
                    [_ligne(1, 5, "ENC CLIENT", debit=50000, cote="compta")], "1275000", "999999.94")
    p = Parametres()
    s = nouvelle_session(Compte(compte_comptable="5211", devise="XAF"), b, c, p,
                         {"fin": "2026-08-31", "solde_banque": "1275000", "solde_compta": "1000000"})
    assert any(LIGNE_OUVERTURE in pt.compta and "B1" in pt.banque for pt in s.pointages)
    e = etat(s, p)
    assert e["statut"] == "arrondi" and e["ecart"] == Decimal("-0.06")
    res = {k["code"]: k for k in controles(s, p)}
    assert res["C2"]["statut"] == "ok" and "arrondi" in res["C2"]["message"]
    assert "déjà à l'ouverture" in res["C8"]["message"]


def test_sans_precedent_l_ecart_d_ouverture_reste_reporte():
    b, c = _releves([_ligne(1, 3, "VIREMENT", credit=1000)], [_ligne(1, 3, "ENC", debit=1000, cote="compta")],
                    "500000", "480000")
    p = Parametres()
    s = nouvelle_session(Compte(devise="XAF"), b, c, p)
    (ouv,) = [lg for lg in s.compta.lignes if lg.id == LIGNE_OUVERTURE]
    assert ouv.flux == -20000 and etat(s, p)["statut"] == "equilibre"
    assert suspens_pour_suite(s)["suspens_compta"][0]["id"] == LIGNE_OUVERTURE  # reporté tant qu'il n'est pas dénoué


def test_precedent_valide_detaille_pas_de_ligne_d_ouverture():
    b, c = _releves([], [], "500000", "480000")
    s = nouvelle_session(Compte(devise="XAF"), b, c, Parametres(),
                         {"fin": "2026-08-31", "solde_banque": "500000", "solde_compta": "480000",
                          "suspens_banque": [], "suspens_compta": []})
    assert all(lg.id != LIGNE_OUVERTURE for lg in s.compta.lignes)


def test_ecart_de_centimes_seul_pas_de_ligne_d_ouverture():
    b, c = _releves([], [], "2169686", "2169685.43")
    s = nouvelle_session(Compte(devise="XAF"), b, c, Parametres())
    assert all(lg.id != LIGNE_OUVERTURE for lg in s.compta.lignes)


def test_commission_jumelle_classee_en_frais():
    """« MAD X 41 » 4 250 000 puis « MAD X 41 » 9 800 le même jour : la seconde est une commission."""
    b, c = _releves([_ligne(1, 30, "MAD MEME AGENCE 41", debit=4250000), _ligne(2, 30, "MADMEMEAGENCE 41", debit=9800),
                     _ligne(3, 30, "VIREMENT FOURNISSEUR", debit=9800)],
                    [_ligne(1, 30, "APPRO CAISSE", credit=4250000, cote="compta")], "9000000", "9000000")
    p = Parametres()
    s = nouvelle_session(Compte(devise="XAF"), b, c, p)
    assert s.classements["B2"]["categorie"] == "Frais et commissions bancaires"
    assert s.classements["B3"]["categorie"] == "Décaissement à identifier"  # libellé différent : pas une commission


def test_paiement_debite_frais_compris():
    """Banque 2 009 800 pour un acompte comptabilisé 2 000 000 : 9 800 de frais, comme les autres commissions."""
    b, c = _releves([_ligne(1, 7, "VIREMENT OMEGA", debit=2009800), _ligne(2, 8, "FRAIS/COMM ALPHA", debit=9800)],
                    [_ligne(1, 7, "ACOMPTE S/FACTURE", credit=2000000, cote="compta")], "5000000", "5000000")
    p = Parametres()
    s = nouvelle_session(Compte(compte_comptable="5211", devise="XAF"), b, c, p)
    (pt,) = s.pointages
    assert pt.mode == "frais" and pt.ecart == -9800
    e = etat(s, p)
    assert e["statut"] == "equilibre" and e["banque"]["ajustements"] == []
    (ecr,) = ecritures(s, p)
    assert ecr["mouvements"][0]["compte"] == "6318" and ecr["montant"] == 19600
    assert any("frais compris" in t for t in explication(s, p))
    assert Decimal(str(suspens_pour_suite(s)["solde_compta"])) == b.solde_cloture


def test_pas_de_pointage_frais_sans_montant_de_frais_connu():
    b, c = _releves([_ligne(1, 7, "VIREMENT OMEGA", debit=2009800)],
                    [_ligne(1, 7, "ACOMPTE", credit=2000000, cote="compta")], "5000000", "5000000")
    s = nouvelle_session(Compte(devise="XAF"), b, c, Parametres())
    assert s.pointages == []


# ── Scans tête-bêche, rognés (fichier pilote 2 sur 3 : 0 ligne bancaire lue avant la 1.2.3) ─────────────────────
def test_date_rognee_au_bord_du_scan_reprend_la_date_de_valeur():
    """« /10/2026 » ou « 6/08/2026 » (pour 26/08) : la ligne était perdue ou mal datée ; on garde la date de valeur."""
    mots = _entete() + [Mot("/10/2026", 50, 132, 110, 148), Mot("VIREMENT GAMMA", 200, 132, 380, 148),
                        Mot("15/10/2026", 500, 132, 560, 148), Mot("4.000", 680, 132, 720, 148),
                        Mot("96.000", 972, 132, 1020, 148)] \
        + [Mot("6/08/2026", 50, 162, 110, 178), Mot("FRAIS TENUE", 200, 162, 380, 178),
           Mot("25/08/2026", 500, 162, 560, 178), Mot("1.000", 680, 162, 720, 178), Mot("95.000", 972, 162, 1020, 178)]
    rangs = rangees(mots)
    lignes, _ = extraire_lignes(rangs, D.detecter_entete(rangs), "banque", 1, "B")
    # « /10/2026 » : aucun chiffre du jour, date de valeur ; « 6/08/2026 » + valeur 25/08 : le 26 est reconstitué.
    assert [(lg.date, lg.debit) for lg in lignes] == [(date(2026, 10, 15), 4000), (date(2026, 8, 26), 1000)]
    assert all("rognée" in lg.alertes[0] for lg in lignes)
    assert [lg.libelle for lg in lignes] == ["VIREMENT GAMMA", "FRAIS TENUE"]  # pas de « /10/2026 » au libellé


def test_date_entiere_inchangee_meme_avec_colonne_valeur():
    mots = _entete() + _rangee(140, "07/09/2026", "VIREMENT BETA", debit="2.000", solde="95.000")
    rangs = rangees(mots)
    (ligne,), _ = extraire_lignes(rangs, D.detecter_entete(rangs), "banque", 1, "B")
    assert ligne.date == date(2026, 9, 7) and not ligne.alertes


def test_page_tete_beche_reconnue_par_son_entete_inverse():
    a_l_endroit = _entete()
    miroir = [Mot(m.texte, 1100 - m.x1, m.y0, 1100 - m.x0, m.y1) for m in a_l_endroit]
    assert not P._a_l_envers(a_l_endroit)
    assert P._a_l_envers(miroir)


def test_page_tete_beche_relue_retournee(monkeypatch):
    endroit = _entete() + _rangee(140, "07/09/2026", "VIREMENT BETA", debit="2.000", solde="95.000")
    miroir = [Mot(m.texte, 1100 - m.x1, 1000 - m.y1, 1100 - m.x0, 1000 - m.y0) for m in endroit]
    rotations = []

    def faux_ocr(page, rotation, memo):
        rotations.append(rotation)
        return endroit if rotation == 180 else miroir

    class Page:
        def get_text(self, *_):
            return []

    monkeypatch.setattr(P, "_page_couchee", lambda page: False)
    monkeypatch.setattr(P, "_ocr", faux_ocr)
    memo: dict = {}
    mots, _ = P.mots_page(Page(), True, memo)
    assert rotations == [0, 180] and memo["rotation_page"] == 180 and mots is endroit


def test_periode_lue_dans_un_libelle_etendue_aux_operations(tmp_path, monkeypatch):
    from facil_rappro import importers as I

    r = Releve(cote="banque", fichier="x.pdf", debut=date(2026, 8, 1), fin=date(2026, 8, 31),
               solde_ouverture=Decimal(100), solde_cloture=Decimal(90))
    r.lignes = [Ligne(id="B1", cote="banque", date=date(2026, 10, 28), libelle="FRAIS", debit=Decimal(10),
                      solde=Decimal(90))]
    monkeypatch.setattr("facil_rappro.importers.pdf.lire_pdf", lambda *a, **k: [r])
    f = tmp_path / "x.pdf"
    f.write_bytes(b"%PDF")
    (lu,) = I.lire_fichier(f, "banque")
    assert lu.fin == date(2026, 10, 28) and any("Période" in a for a in lu.alertes)
