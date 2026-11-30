"""Formats bancaires normalisés (MT940, CAMT.053), devises et intitulés de colonnes."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from facil_rappro.importers import EXTENSIONS, lire_fichier
from facil_rappro.importers.disposition import DEVISES, colonne_de
from facil_rappro.moteur import DECIMALES, Compte, Parametres, etat, nouvelle_session
from facil_rappro.texte import fmt_montant
from tests.fixtures import generer

FIX = Path(__file__).parent / "fixtures"
CLOTURE = generer.soldes_banque()[-1][5]


@pytest.fixture(scope="module", autouse=True)
def jeu():
    if not (FIX / "demo_grand_livre.xlsx").exists():
        generer.main()
    generer.ecrire_mt940_banque(FIX / "demo_releve_banque.sta")
    generer.ecrire_camt053_banque(FIX / "demo_releve_banque_camt053.xml")


def test_extensions_acceptees():
    assert {".sta", ".mt940", ".940", ".xml"} <= EXTENSIONS


def test_mt940_deux_pages_fusionnees():
    (r,) = lire_fichier(FIX / "demo_releve_banque.sta", "banque")
    assert r.methode == "mt940" and r.cote == "banque"
    assert r.numero_compte == "00012345678-90" and r.devise == "XAF"
    assert len(r.lignes) == len(generer.BANQUE) == 12
    assert r.solde_ouverture == generer.OUV and r.solde_cloture == CLOTURE
    assert r.solde_ouverture + r.total_flux() == r.solde_cloture
    l1, l2 = r.lignes[0], r.lignes[1]
    assert l1.credit == 1_850_000 and l1.debit == 0 and l1.flux == 1_850_000
    assert l2.debit == 640_000 and l2.flux == -640_000
    assert l1.libelle == "VIR RECU CLIENT ALPHA FACT 2026-118"
    remise = r.lignes[3]  # date comptable 08/09, date de valeur 09/09
    assert remise.date == date(2026, 9, 8) and remise.date_valeur == date(2026, 9, 9)
    assert r.debut == date(2026, 9, 2) and r.fin == date(2026, 9, 30)
    assert not r.alertes


def test_mt940_plusieurs_releves_et_annulation(tmp_path):
    f = tmp_path / "multi.940"
    f.write_text(
        ":20:A1\n:25:111/0001\n:28C:1/1\n:60F:C261130EUR1000,00\n"
        ":61:2612011201C250,50NTRFNONREF//B1\n:86:?20VIREMENT ?21CLIENT X\n"
        ":61:2612021202RC50,00NMSCREF2\n:86:ANNULATION\nSUITE DU LIBELLE\n:62F:C261202EUR1200,50\n"
        ":20:A2\n:25:FR7630006000011234567890189\n:28C:2/1\n:60F:D261231EUR10,00\n"
        ":61:2701020102D5,25NCHK123\n:62F:D270102EUR15,25\n-",
        encoding="utf-8")
    a, b = lire_fichier(f)
    assert (a.numero_compte, a.devise, len(a.lignes)) == ("0001", "EUR", 2)
    assert a.lignes[0].credit == Decimal("250.50") and a.lignes[0].reference == "B1"
    assert a.lignes[0].libelle == "VIREMENT CLIENT X"
    assert a.lignes[1].debit == Decimal("50.00") and a.lignes[1].alertes  # RC : annulation d'un crédit
    assert a.lignes[1].libelle == "ANNULATION SUITE DU LIBELLE"
    assert a.solde_ouverture + a.total_flux() == a.solde_cloture
    assert b.numero_compte == "FR7630006000011234567890189"
    assert b.solde_ouverture == Decimal("-10.00") and b.solde_cloture == Decimal("-15.25")
    assert b.lignes[0].date == date(2027, 1, 2) and b.lignes[0].debit == Decimal("5.25")
    assert b.lignes[0].reference == "123" and b.lignes[0].piece == "NCHK"


def test_mt940_dans_un_txt(tmp_path):
    f = tmp_path / "export.txt"
    f.write_text((FIX / "demo_releve_banque.sta").read_text(encoding="utf-8"), encoding="utf-8")
    (r,) = lire_fichier(f, "banque")
    assert r.methode == "mt940" and len(r.lignes) == 12


def test_camt053():
    (r,) = lire_fichier(FIX / "demo_releve_banque_camt053.xml", "banque")
    assert r.methode == "camt053" and r.devise == "XAF" and r.numero_compte == "00012345678-90"
    assert r.intitule == "DEMO INDUSTRIES SARL"
    assert len(r.lignes) == 12  # l'écriture « PDNG » est écartée et signalée
    assert any("non comptabilisée" in a for a in r.alertes)
    assert r.solde_ouverture == generer.OUV and r.solde_cloture == CLOTURE
    assert r.debut == date(2026, 9, 1) and r.fin == date(2026, 9, 30)
    assert r.lignes[0].libelle == "VIR RECU CLIENT ALPHA FACT 2026-118"
    assert r.lignes[0].reference.startswith("BQ")  # EndToEndId « NOTPROVIDED » ignoré
    assert r.lignes[3].date_valeur == date(2026, 9, 9)


def test_camt_ancienne_version_iban_et_annulation(tmp_path):
    f = tmp_path / "camt.xml"
    f.write_text(
        '<?xml version="1.0"?><Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02"><BkToCstmrStmt>'
        "<Stmt><Acct><Id><IBAN>FR7630006000011234567890189</IBAN></Id></Acct>"
        '<Bal><Tp><CdOrPrtry><Cd>PRCD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">100.00</Amt><CdtDbtInd>DBIT</CdtDbtInd></Bal>'
        '<Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">80.00</Amt><CdtDbtInd>DBIT</CdtDbtInd></Bal>'
        '<Ntry><Amt Ccy="EUR">30.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts>'
        "<BookgDt><DtTm>2026-10-02T10:00:00</DtTm></BookgDt><AddtlNtryInf>VIREMENT</AddtlNtryInf>"
        "<NtryDtls><TxDtls><Refs><EndToEndId>E2E-1</EndToEndId></Refs><RltdPties><Dbtr><Nm>CLIENT Y</Nm></Dbtr>"
        "</RltdPties></TxDtls></NtryDtls></Ntry>"
        '<Ntry><Amt Ccy="EUR">10.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><RvslInd>true</RvslInd><Sts>BOOK</Sts>'
        "<BookgDt><Dt>2026-10-03</Dt></BookgDt></Ntry>"
        "</Stmt></BkToCstmrStmt></Document>", encoding="utf-8")
    (r,) = lire_fichier(f)
    assert r.devise == "EUR" and r.numero_compte.startswith("FR76")
    assert r.solde_ouverture == Decimal("-100.00") and r.solde_cloture == Decimal("-80.00")
    assert r.lignes[0].credit == Decimal("30.00") and r.lignes[0].reference == "E2E-1"
    assert "CLIENT Y" in r.lignes[0].libelle and r.lignes[0].date == date(2026, 10, 2)
    assert r.lignes[1].debit == Decimal("10.00") and r.lignes[1].alertes
    assert not [a for a in r.alertes if "≠" in a]


@pytest.mark.parametrize("contenu", [
    '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><Document>&x;</Document>',
    '<?xml version="1.0"?><!DOCTYPE Document><Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"/>',
])
def test_xml_avec_doctype_refuse(tmp_path, contenu):
    f = tmp_path / "piege.xml"
    f.write_text(contenu + "<!-- camt.053 -->", encoding="utf-8")
    with pytest.raises(ValueError, match="refusé"):
        lire_fichier(f)


def test_xml_non_camt_refuse(tmp_path):
    f = tmp_path / "autre.xml"
    f.write_text("<?xml version='1.0'?><facture/>", encoding="utf-8")
    with pytest.raises(ValueError, match="non reconnu"):
        lire_fichier(f)


@pytest.mark.parametrize("fichier", ["demo_releve_banque.sta", "demo_releve_banque_camt053.xml"])
def test_rapprochement_complet_formats_normalises(fichier):
    (b,) = lire_fichier(FIX / fichier, "banque")
    (c,) = lire_fichier(FIX / "demo_grand_livre.xlsx", "compta")
    p = Parametres()
    s = nouvelle_session(Compte(id="demo", intitule="Banque Démo", compte_comptable="52110000", journal="BQ1",
                                devise="XAF"), b, c, p)
    e = etat(s, p)
    assert e["statut"] == "equilibre", e
    assert e["ecart"] == 0


def test_devises():
    for code in ("XAF", "XOF", "EUR", "USD", "GBP", "CHF", "CAD", "MAD", "NGN", "GHS", "KES", "ZAR", "CNY", "JPY"):
        assert code in DEVISES.values()
    assert DECIMALES["JPY"] == 0 and DECIMALES["XAF"] == 0 and DECIMALES["TND"] == 3
    assert DECIMALES.get("EUR", 2) == 2
    assert fmt_montant(Decimal("1234.567"), DECIMALES["TND"]).endswith("567")


@pytest.mark.parametrize("entete, cle", [
    ("Value date", "date_valeur"), ("Date de valeur", "date_valeur"), ("Transaction date", "date"),
    ("Booking date", "date"), ("Date d'opération", "date"), ("Narrative", "libelle"), ("Particulars", "libelle"),
    ("Description", "libelle"), ("Nature de l'opération", "libelle"), ("Debit", "debit"), ("Withdrawals", "debit"),
    ("Montant débit", "debit"), ("Credit", "credit"), ("Deposits", "credit"), ("Montant crédit", "credit"),
    ("Amount", "montant"), ("Balance", "solde"), ("Running balance", "solde"), ("Solde progressif", "solde"),
    ("Reference", "reference"), ("Cheque No", "reference"),
])
def test_synonymes_de_colonnes(entete, cle):
    assert colonne_de(entete) == cle


def test_tableau_en_anglais(tmp_path):
    f = tmp_path / "statement.csv"
    f.write_text("DEMO BANK - Statement - Currency: USD\n\nTransaction date,Value date,Narrative,Withdrawals,Deposits,"
                 "Running balance\n,,OPENING BALANCE,,,1000.00\n02/10/2026,02/10/2026,SALARY,,2500.00,3500.00\n"
                 "03/10/2026,03/10/2026,RENT,1200.00,,2300.00\n", encoding="utf-8")
    (r,) = lire_fichier(f, "banque")
    assert r.devise == "USD" and len(r.lignes) == 2
    assert r.lignes[0].credit == Decimal("2500.00") and r.lignes[1].debit == Decimal("1200.00")
    assert r.solde_ouverture == Decimal("1000.00")
