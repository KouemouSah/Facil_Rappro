"""Génère un jeu de données FICTIF (aucune donnée réelle) : relevé bancaire et grand livre d'une société de démonstration.

Scénario couvert (septembre 2026, XAF) :
- correspondances exactes, une remise bancaire = 2 encaissements comptables (n↔1), frais et agios non comptabilisés,
- un chèque émis non encore débité (suspens comptable), un virement reçu non identifié (compte d'attente),
- écart résiduel nul après régularisation.

Usage : python tests/fixtures/generer.py   →  tests/fixtures/demo_*.{csv,xlsx,pdf,sta,xml}
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

ICI = Path(__file__).parent
OUV = 5_250_000  # solde d'ouverture identique des deux côtés

# (date, valeur, libellé, débit, crédit)  — vue banque
BANQUE = [
    (date(2026, 9, 2), date(2026, 9, 2), "VIR RECU CLIENT ALPHA FACT 2026-118", 0, 1_850_000),
    (date(2026, 9, 3), date(2026, 9, 3), "VRT EMIS FOURNISSEUR BETA SARL", 640_000, 0),
    (date(2026, 9, 3), date(2026, 9, 3), "FRAIS/COMM VRT FOURNISSEUR BETA", 11_500, 0),
    (date(2026, 9, 8), date(2026, 9, 9), "REMISE CHEQUES N 0045", 0, 975_000),
    (date(2026, 9, 10), date(2026, 9, 10), "CHQ 1002 GAMMA TRANSPORT", 312_500, 0),
    (date(2026, 9, 15), date(2026, 9, 15), "VIR RECU DELTA EQUIPEMENTS", 0, 2_400_000),
    (date(2026, 9, 18), date(2026, 9, 18), "PRLV CNSS COTISATIONS AOUT", 845_300, 0),
    (date(2026, 9, 21), date(2026, 9, 21), "VIR RECU ORDRE INCONNU REF 77812", 0, 150_000),
    (date(2026, 9, 25), date(2026, 9, 24), "VRT EMIS SALAIRES SEPTEMBRE", 3_120_000, 0),
    (date(2026, 9, 25), date(2026, 9, 24), "FRAIS/COMM VRT SALAIRES", 23_000, 0),
    (date(2026, 9, 30), date(2026, 9, 30), "AGIOS DU 01/09/26 AU 30/09/26", 18_750, 0),
    (date(2026, 9, 30), date(2026, 9, 30), "FRAIS TENUE DE COMPTE SEPT", 5_000, 0),
]
# (date, pièce, libellé, référence, débit, crédit) — vue comptabilité (compte 52110000)
COMPTA = [
    (date(2026, 9, 1), "BQ-26-09-001", "REGLEMENT CLIENT ALPHA", "FACT 2026-118", 1_850_000, 0),
    (date(2026, 9, 2), "BQ-26-09-002", "PAIEMENT BETA SARL", "FF-8841", 0, 640_000),
    (date(2026, 9, 7), "BQ-26-09-003", "CHEQUE CLIENT EPSILON", "CHQ 552301", 600_000, 0),
    (date(2026, 9, 7), "BQ-26-09-004", "CHEQUE CLIENT ZETA", "CHQ 118842", 375_000, 0),
    (date(2026, 9, 8), "BQ-26-09-005", "CHQ 1002 GAMMA TRANSPORT", "CHQ 1002", 0, 312_500),
    (date(2026, 9, 14), "BQ-26-09-006", "REGLEMENT DELTA EQUIPEMENTS", "FACT 2026-121", 2_400_000, 0),
    (date(2026, 9, 17), "BQ-26-09-007", "COTISATIONS CNSS AOUT", "CNSS-08", 0, 845_300),
    (date(2026, 9, 24), "BQ-26-09-008", "SALAIRES SEPTEMBRE", "PAIE-09", 0, 3_120_000),
    (date(2026, 9, 29), "BQ-26-09-009", "CHQ 1003 OMEGA FOURNITURES", "CHQ 1003", 0, 228_000),
]

ATTENDU = {
    "frais": 11_500 + 23_000 + 5_000,
    "agios": 18_750,
    "attente": 150_000,
    "suspens_compta": -228_000,
}


def soldes_banque():
    s = OUV
    out = []
    for d, v, lib, deb, cred in BANQUE:
        s += cred - deb
        out.append((d, v, lib, deb, cred, s))
    return out


def soldes_compta():
    s = OUV
    out = []
    for d, p, lib, ref, deb, cred in COMPTA:
        s += deb - cred
        out.append((d, p, lib, ref, deb, cred, s))
    return out


def ecrire_csv_banque(chemin: Path) -> None:
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["BANQUE DEMO SA — EXTRAIT DE COMPTE DU 01/09/2026 AU 30/09/2026"])
        w.writerow(["Compte : 00012345678-90", "Devise : XAF"])
        w.writerow([])
        w.writerow(["Date", "Date valeur", "Libellé", "Débit", "Crédit", "Solde"])
        w.writerow(["", "", "SOLDE AU 01/09/2026", "", "", f"{OUV}"])
        for d, v, lib, deb, cred, s in soldes_banque():
            w.writerow([f"{d:%d/%m/%Y}", f"{v:%d/%m/%Y}", lib, deb or "", cred or "", s])


def ecrire_xlsx_compta(chemin: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Grand livre"
    ws.append(["DEMO INDUSTRIES SARL — Grand livre"])
    ws.append(["Compte 52110000 BANQUE DEMO N° 00012345678-90", "Du 01/09/2026 au 30/09/2026", "Devise : XAF"])
    ws.append([])
    ws.append(["Date", "N° pièce", "Libellé", "Référence", "Débit", "Crédit", "Solde débiteur", "Solde créditeur"])
    ws.append([None, None, "Solde au 31/08/2026", None, None, None, OUV, None])
    for d, p, lib, ref, deb, cred, s in soldes_compta():
        ws.append([d, p, lib, ref, deb or None, cred or None, s if s >= 0 else None, -s if s < 0 else None])
    wb.save(chemin)


def ecrire_pdf_banque(chemin: Path) -> None:
    """Relevé PDF « texte » (comme ceux exportés par les banques en ligne)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(chemin), pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 13)
    c.drawString(15 * mm, h - 20 * mm, "BANQUE DEMO SA")
    c.setFont("Helvetica", 9)
    c.drawString(15 * mm, h - 27 * mm, "EXTRAIT DE COMPTE DU 01/09/2026 AU 30/09/2026")
    c.drawString(15 * mm, h - 32 * mm, "Titulaire : DEMO INDUSTRIES SARL   Compte : 00012345678-90   IBAN : XX00 0001 0000 1234 5678 90   Devise : XAF")
    cols = [15, 37, 59, 135, 160, 185]
    y = h - 45 * mm
    c.setFont("Helvetica-Bold", 9)
    for x, t in zip(cols, ["Date", "Valeur", "Libellé", "Débit", "Crédit", "Solde"], strict=True):
        c.drawString(x * mm, y, t)
    c.setFont("Helvetica", 8.5)
    y -= 6 * mm
    c.drawString(59 * mm, y, "SOLDE AU 01/09/2026")
    c.drawRightString(200 * mm, y, f"{OUV:,}".replace(",", "."))
    for d, v, lib, deb, cred, s in soldes_banque():
        y -= 5.5 * mm
        c.drawString(15 * mm, y, f"{d:%d/%m/%Y}")
        c.drawString(37 * mm, y, f"{v:%d/%m/%Y}")
        c.drawString(59 * mm, y, lib)
        if deb:
            c.drawRightString(152 * mm, y, f"{deb:,}".replace(",", "."))
        if cred:
            c.drawRightString(177 * mm, y, f"{cred:,}".replace(",", "."))
        c.drawRightString(200 * mm, y, f"{s:,}".replace(",", "."))
    y -= 8 * mm
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(59 * mm, y, "Solde au 30/09/2026")
    c.drawRightString(200 * mm, y, f"{soldes_banque()[-1][-1]:,}".replace(",", "."))
    c.save()


def ecrire_pdf_scanne(source: Path, chemin: Path) -> None:
    """Version « scannée » (image légèrement inclinée, sans texte) pour éprouver l'OCR."""
    import pymupdf

    src = pymupdf.open(source)
    pix = src[0].get_pixmap(dpi=170, matrix=pymupdf.Matrix(1, 1).prerotate(0.6))
    out = pymupdf.open()
    page = out.new_page(width=src[0].rect.width, height=src[0].rect.height)
    page.insert_image(page.rect, pixmap=pix)
    out.save(chemin)


def _swift_montant(v: int) -> str:
    return f"{v},"


def ecrire_mt940_banque(chemin: Path) -> None:
    """Le même relevé au format SWIFT MT940, en deux pages (:62M: puis :60M:) dans une enveloppe {1:}{2:}{4:}."""
    lignes = soldes_banque()
    coupe = 6

    def solde(tag: str, d: date, v: int) -> str:
        return f":{tag}:{'C' if v >= 0 else 'D'}{d:%y%m%d}XAF{_swift_montant(abs(v))}"

    def page(num: int, ouv_tag: str, ouv_d: date, ouv_v: int, mvts, clo_tag: str) -> list[str]:
        out = [":20:DEMO2609-" + str(num), ":25:BQDEMOCMCX/00012345678-90", f":28C:00009/{num:03d}",
               solde(ouv_tag, ouv_d, ouv_v)]
        for d, v, lib, deb, cred, _s in mvts:
            sens, montant = ("D", deb) if deb else ("C", cred)
            ref = f"REF{d:%m%d}{len(out):02d}"
            out.append(f":61:{v:%y%m%d}{d:%m%d}{sens}{_swift_montant(montant)}NTRF{ref}//BQ{d:%y%m%d}{len(out):03d}")
            out.append(f":86:{lib[:65]}")
            if len(lib) > 65:
                out.append(lib[65:])
        fin = mvts[-1]
        out.append(solde(clo_tag, fin[0], fin[5]))
        return out

    p1 = page(1, "60F", date(2026, 8, 31), OUV, lignes[:coupe], "62M")
    p2 = page(2, "60M", lignes[coupe - 1][0], lignes[coupe - 1][5], lignes[coupe:], "62F")
    blocs = []
    for corps in (p1, p2):
        blocs.append("{1:F01BQDEMOCMCXXX0000000000}{2:O9400000260930BQDEMOCMCXXX00000000002609300000N}{4:\n"
                     + "\n".join(corps) + "\n-}")
    chemin.write_text("\r\n".join(blocs) + "\r\n", encoding="utf-8")


def ecrire_camt053_banque(chemin: Path) -> None:
    """Le même relevé au format ISO 20022 camt.053.001.08 (relevé de fin de journée)."""
    from xml.sax.saxutils import escape

    def bal(code: str, v: int, d: date) -> str:
        return (f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy=\"XAF\">{abs(v)}</Amt>"
                f"<CdtDbtInd>{'CRDT' if v >= 0 else 'DBIT'}</CdtDbtInd><Dt><Dt>{d:%Y-%m-%d}</Dt></Dt></Bal>")

    ntry = []
    for i, (d, v, lib, deb, cred, _s) in enumerate(soldes_banque(), 1):
        ntry.append(
            f"<Ntry><NtryRef>{i}</NtryRef><Amt Ccy=\"XAF\">{deb or cred}</Amt>"
            f"<CdtDbtInd>{'DBIT' if deb else 'CRDT'}</CdtDbtInd><Sts><Cd>BOOK</Cd></Sts>"
            f"<BookgDt><Dt>{d:%Y-%m-%d}</Dt></BookgDt><ValDt><Dt>{v:%Y-%m-%d}</Dt></ValDt>"
            f"<AcctSvcrRef>BQ{d:%y%m%d}{i:03d}</AcctSvcrRef>"
            f"<NtryDtls><TxDtls><Refs><EndToEndId>NOTPROVIDED</EndToEndId></Refs>"
            f"<RmtInf><Ustrd>{escape(lib)}</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>")
    # Une écriture en attente : doit être écartée à la lecture.
    ntry.append("<Ntry><Amt Ccy=\"XAF\">99000</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts><Cd>PDNG</Cd></Sts>"
                "<BookgDt><Dt>2026-09-30</Dt></BookgDt><AddtlNtryInf>VIR EN COURS</AddtlNtryInf></Ntry>")
    fin = soldes_banque()[-1]
    xml = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
           "<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:camt.053.001.08\"><BkToCstmrStmt>"
           "<GrpHdr><MsgId>DEMO-CAMT-2609</MsgId><CreDtTm>2026-09-30T23:00:00</CreDtTm></GrpHdr>"
           "<Stmt><Id>DEMO-2609</Id><FrToDt><FrDtTm>2026-09-01T00:00:00</FrDtTm><ToDtTm>2026-09-30T23:59:59</ToDtTm>"
           "</FrToDt><Acct><Id><Othr><Id>00012345678-90</Id></Othr></Id><Ccy>XAF</Ccy><Nm>DEMO INDUSTRIES SARL</Nm>"
           "</Acct>" + bal("OPBD", OUV, date(2026, 8, 31)) + bal("CLBD", fin[5], fin[0]) + "".join(ntry)
           + "</Stmt></BkToCstmrStmt></Document>\n")
    chemin.write_text(xml, encoding="utf-8")


def main() -> None:
    ecrire_csv_banque(ICI / "demo_releve_banque.csv")
    ecrire_xlsx_compta(ICI / "demo_grand_livre.xlsx")
    ecrire_pdf_banque(ICI / "demo_releve_banque.pdf")
    ecrire_pdf_scanne(ICI / "demo_releve_banque.pdf", ICI / "demo_releve_banque_scanne.pdf")
    ecrire_mt940_banque(ICI / "demo_releve_banque.sta")
    ecrire_camt053_banque(ICI / "demo_releve_banque_camt053.xml")
    print("Jeu de données fictif généré dans", ICI)


if __name__ == "__main__":
    main()
