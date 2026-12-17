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
