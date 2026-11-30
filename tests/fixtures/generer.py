"""Génère un jeu de données FICTIF (aucune donnée réelle) : relevé bancaire et grand livre d'une société de démonstration.

Scénario couvert (septembre 2026, XAF) :
- correspondances exactes, une remise bancaire = 2 encaissements comptables (n↔1), frais et agios non comptabilisés,
- un chèque émis non encore débité (suspens comptable), un virement reçu non identifié (compte d'attente),
- écart résiduel nul après régularisation.

Usage : python tests/fixtures/generer.py   →  tests/fixtures/demo_*.{csv,xlsx,pdf}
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


def main() -> None:
    ecrire_csv_banque(ICI / "demo_releve_banque.csv")
    ecrire_xlsx_compta(ICI / "demo_grand_livre.xlsx")
    ecrire_pdf_banque(ICI / "demo_releve_banque.pdf")
    ecrire_pdf_scanne(ICI / "demo_releve_banque.pdf", ICI / "demo_releve_banque_scanne.pdf")
    print("Jeu de données fictif généré dans", ICI)


if __name__ == "__main__":
    main()
