"""Analyse et dossier annuel (données fictives) : frais comptés une fois, périodes en double écartées, exports."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from facil_rappro.analyse import AGIOS, FRAIS, analyser, retenir
from facil_rappro.modeles import Ligne, Releve
from facil_rappro.moteur import Compte, Parametres, nouvelle_session, pointer_manuellement

from .test_api import _analyser, client  # noqa: F401  (fixture)

B = lambda i, j, lib, deb=0, cre=0, m=9: Ligne(i, "banque", date(2026, m, j), lib, debit=Decimal(deb), credit=Decimal(cre))  # noqa: E731
C = lambda i, j, lib, deb=0, cre=0, m=9: Ligne(i, "compta", date(2026, m, j), lib, debit=Decimal(deb), credit=Decimal(cre))  # noqa: E731


def _session(m=9, cree="2026-10-01T00:00:00"):
    b = Releve(cote="banque", fichier="b.csv", debut=date(2026, m, 1), fin=date(2026, m, 28), solde_ouverture=Decimal(0))
    b.lignes = [B("B1", 5, "REMISE CLIENT", cre=5000, m=m), B("B2", 10, "VIREMENT ALPHA", deb=2012500, m=m),
                B("B3", 28, "FRAIS TENUE DE COMPTE", deb=80, m=m), B("B4", 28, "AGIOS DU MOIS", deb=120, m=m)]
    b.solde_cloture = sum((x.flux for x in b.lignes), Decimal(0))
    c = Releve(cote="compta", fichier="c.xlsx", solde_ouverture=Decimal(0))
    c.lignes = [C("C1", 5, "Client beta", deb=5000, m=m), C("C2", 11, "Appro caisse", cre=2000000, m=m)]
    c.solde_cloture = sum((x.flux for x in c.lignes), Decimal(0))
    s = nouvelle_session(Compte(id="cpt", intitule="Banque fictive", compte_comptable="5210"), b, c, Parametres())
    s.cree_le = cree
    if not any("B2" in pt.banque for pt in s.pointages):
        pointer_manuellement(s, ["B2"], ["C2"], Parametres(), frais=True)
    return s


def test_frais_comptes_une_fois_et_flux_sans_doublon():
    a = analyser([_session()], Parametres())
    ind = a["indicateurs"]
    assert ind["frais"] == 80 + 12500 and ind["agios"] == 120 and ind["frais_inclus"] == 12500
    assert ind["sorties"] == 2012500 + 80 + 120  # les 12 500 sont dans le virement, pas ajoutés en plus
    assert ind["entrees"] == 5000
    (m,) = a["frais_mois"]
    assert m["mois"] == "2026-09" and m[FRAIS] == 12580 and m[AGIOS] == 120


def test_periodes_qui_se_chevauchent_comptees_une_fois():
    ancien, recent = _session(cree="2026-10-01T00:00:00"), _session(cree="2026-10-05T00:00:00")
    retenues, ecartees = retenir([ancien, recent])
    assert retenues == [recent] and ecartees == [ancien]
    autre_mois = _session(m=10)
    assert len(retenir([recent, autre_mois])[0]) == 2
    assert analyser([ancien, recent], Parametres())["indicateurs"]["agios"] == 120


def test_filtre_de_dates_et_lignes_pour_tableau_croise():
    a = analyser([_session(), _session(m=10)], Parametres(), du=date(2026, 10, 1), au=date(2026, 10, 31))
    assert {x["mois"] for x in a["lignes"]} == {"2026-10"}
    assert {"compte", "mois", "categorie", "sens", "traitement", "montant", "lettrage"} <= set(a["lignes"][0])


def test_api_analyse_et_dossiers(client):  # noqa: F811
    c, _ = client
    _analyser(c)
    a = c.get("/api/analyse").json()
    assert a["periodes"] and a["comptes"] and a["annees"] == ["2026"]
    assert c.get("/api/analyse", params={"brouillons": "false"}).json()["periodes"] == []
    assert c.get("/api/analyse", params={"du": "31/12/2026"}).status_code == 400
    pdf = c.get("/api/analyse/dossier.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    xlsx = c.get("/api/analyse/dossier.xlsx")
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    assert c.get("/api/analyse/dossier.exe").status_code == 404


# ── Analyses d'expert et dossier PDF ────────────────────────────────────────
def test_concordance_decomposee_exactement_et_decalage_de_periode():
    """Une opération comptabilisée en septembre et passée en banque en octobre : écart de septembre compensé en
    octobre, et la somme des causes de chaque mois égale exactement son écart."""
    s = _session(m=9)
    s.banque.lignes.append(B("B9", 2, "VIR RECU CLIENT", cre=800, m=10))
    s.banque.solde_cloture += 800
    s.compta.lignes.append(C("C9", 29, "Client gamma", deb=800, m=9))
    s.compta.solde_cloture += 800
    pointer_manuellement(s, ["B9"], ["C9"], Parametres())
    a = analyser([s], Parametres())
    for m in a["concordance"]:
        assert abs(sum(Decimal(str(c["montant"])) for c in m["causes"]) - Decimal(str(m["ecart"]))) < Decimal("0.01")
    sept = next(m for m in a["concordance"] if m["mois"] == "2026-09")
    octo = next(m for m in a["concordance"] if m["mois"] == "2026-10")
    dec = lambda m: next(Decimal(str(c["montant"])) for c in m["causes"] if c["cle"] == "decalage")  # noqa: E731
    assert dec(sept) == -800 and dec(octo) == 800
    assert any(c["theme"] == "Décalages de période" for c in a["constats"])


def test_soldes_delais_natures_et_constats():
    a = analyser([_session()], Parametres())
    assert a["soldes_mois"][-1]["banque"] is not None and a["soldes_mois"][-1]["compta"] is not None
    assert a["delais"]["Sortie"]["n"] >= 1
    assert {n["nature"] for n in a["natures"]} >= {"Virement", "Frais et agios"}
    assert a["operations_significatives"][0]["libelle"] == "VIREMENT ALPHA"
    themes = {c["theme"] for c in a["constats"]}
    assert {"Charges bancaires", "Suspens", "Statut"} <= themes


def _pdf(a, entreprise, tmp_path):
    import pymupdf

    from facil_rappro.dossier import generer

    sortie = tmp_path / "dossier.pdf"
    ressources = __import__("pathlib").Path(__file__).parent.parent / "src/facil_rappro/web/assets/dossier"
    generer(a, entreprise, sortie, ressources)
    return pymupdf.open(sortie)


def test_dossier_orientation_automatique_et_coordonnees(tmp_path):
    # 1 mois : tout en portrait ; 8 mois : flux et charges en paysage.
    court = _pdf(analyser([_session()], Parametres()), {"nom": "Société Fictive"}, tmp_path)
    assert all(p.rect.width < p.rect.height for p in court)
    texte = "".join(p.get_text() for p in court)
    assert "Société Fictive" in texte and "Figure 1" in texte and "Glossaire" in texte
    assert "@" not in texte  # aucune coordonnée saisie : aucune n'est inventée
    long = _pdf(analyser([_session(m=m) for m in range(3, 11)], Parametres()),
                {"nom": "Société Fictive", "telephone": "+000 00 00 00", "email": "compta@fictive.test"}, tmp_path)
    sens = ["L" if p.rect.width > p.rect.height else "P" for p in long]
    assert sens[0] == "P" and "L" in sens and sens[-1] == "P"  # couverture et annexe en portrait
    assert "compta@fictive.test" in long[1].get_text()  # pied de page : coordonnées de l'entreprise utilisatrice
    assert "/ " in long[1].get_text()  # pagination n / N
