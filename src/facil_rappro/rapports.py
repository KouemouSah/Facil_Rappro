"""Rapports : Excel (classeur de travail), PDF (état signable + rapport explicatif), CSV d'import comptable.

Charte : identité du client en tête (nom, logo, adresse), mention de l'éditeur FACIL en pied de page.
"""

from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from . import EDITEUR, PRODUIT_COMPLET, __version__
from .texte import fmt_date, fmt_montant

VERT = "468C00"
NUIT = "1B4A1F"
FOND = "EEF5E4"
GRIS = "5E645A"
STATUTS = {"ok": "Conforme", "alerte": "À vérifier", "erreur": "Anomalie", "info": "Information"}


def _d(v) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def _n(v) -> float:
    return float(v or 0)


def nom_fichier(vue: dict) -> str:
    s = vue["session"]
    compte = (s["compte"].get("compte_comptable") or s["compte"].get("intitule") or "compte").replace(" ", "_")
    debut, fin = _d(s["debut"]), _d(s["fin"])
    return f"Rapprochement_{compte}_{debut:%Y%m%d}-{fin:%Y%m%d}" if debut and fin else f"Rapprochement_{compte}"


def lignes_index(vue: dict) -> dict:
    s = vue["session"]
    return {ligne["id"]: ligne for ligne in s["banque"]["lignes"] + s["compta"]["lignes"]}


# ── Excel ───────────────────────────────────────────────────────────────────
def excel(vue: dict, entreprise: dict, chemin: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XlImage
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    s, e = vue["session"], vue["etat"]
    dec = e.get("decimales", 0)
    fmt = "#,##0" if dec == 0 else "#,##0.00"
    couleur = (entreprise.get("couleur") or VERT).lstrip("#")
    titre_font = Font(name="Calibri", size=16, bold=True, color=couleur)
    gras = Font(bold=True)
    blanc = Font(bold=True, color="FFFFFF")
    entete_fill = PatternFill("solid", fgColor=couleur)
    fond_fill = PatternFill("solid", fgColor=FOND)
    fin_trait = Side(style="thin", color="D9DDD4")
    cadre = Border(left=fin_trait, right=fin_trait, top=fin_trait, bottom=fin_trait)

    wb = Workbook()

    def entete(ws, titre: str, ligne: int = 1) -> int:
        logo = entreprise.get("logo")
        if logo and Path(logo).exists():
            try:
                img = XlImage(logo)
                ratio = 48 / max(img.height, 1)
                img.height, img.width = 48, int(img.width * ratio)
                ws.add_image(img, "A1")
                ligne = 4
            except Exception:  # logo illisible : le rapport est produit sans logo
                ligne = 1
        ws.cell(ligne, 1, entreprise.get("nom") or "Entreprise").font = Font(bold=True, size=12)
        adresse = " · ".join(x for x in (entreprise.get("adresse"), entreprise.get("ville"), entreprise.get("pays")) if x)
        if adresse:
            ws.cell(ligne + 1, 1, adresse).font = Font(color=GRIS, size=9)
        ws.cell(ligne + 2, 1, titre).font = titre_font
        ws.cell(ligne + 3, 1, f"Compte {s['compte'].get('intitule') or s['banque']['numero_compte']} — compte comptable "
                f"{s['compte'].get('compte_comptable') or s['compta']['numero_compte']} — du {fmt_date(_d(s['debut']))} "
                f"au {fmt_date(_d(s['fin']))}").font = Font(color=GRIS)
        return ligne + 5

    def tableau(ws, ligne: int, colonnes: list[str], rangs: list[list], montants: set[int], largeurs=None) -> int:
        for j, c in enumerate(colonnes, start=1):
            cell = ws.cell(ligne, j, c)
            cell.font, cell.fill, cell.border = blanc, entete_fill, cadre
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for i, rang in enumerate(rangs, start=1):
            for j, v in enumerate(rang, start=1):
                cell = ws.cell(ligne + i, j, v)
                cell.border = cadre
                if j - 1 in montants and isinstance(v, (int, float)):
                    cell.number_format = fmt
                if isinstance(v, date):
                    cell.number_format = "DD/MM/YYYY"
                if i % 2 == 0:
                    cell.fill = fond_fill
        for j, w in enumerate(largeurs or [], start=1):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.freeze_panes = ws.cell(ligne + 1, 1)
        return ligne + len(rangs) + 2

    # 1. État
    ws = wb.active
    ws.title = "État de rapprochement"
    ligne = entete(ws, "État de rapprochement bancaire")
    cc, cb = e["compta"], e["banque"]
    rangs = [["COMPTABILITÉ (compte banque dans nos livres)", None, None, "BANQUE (relevé)", None, None],
             ["Solde au " + fmt_date(_d(s["fin"])), None, _n(cc["solde"]), "Solde au " + fmt_date(_d(s["fin"])), None, _n(cb["solde"])]]
    gauche = [[a["libelle"] or a["categorie"], fmt_date(_d(a["date"])), _n(a["flux"])] for a in cc["ajustements"] + cc["a_justifier"]]
    droite = [[a["libelle"], fmt_date(_d(a["date"])), _n(a["flux"])] for a in cb["ajustements"]]
    for k in range(max(len(gauche), len(droite))):
        g = gauche[k] if k < len(gauche) else [None, None, None]
        d = droite[k] if k < len(droite) else [None, None, None]
        rangs.append(g + d)
    rangs.append(["Solde rapproché", None, _n(cc["solde_rapproche"]), "Solde rapproché", None, _n(cb["solde_rapproche"])])
    rangs.append(["Écart", None, _n(e["ecart"]), None, None, None])
    fin_l = tableau(ws, ligne, ["Libellé", "Date", "Montant", "Libellé", "Date", "Montant"], rangs, {2, 5},
                    [46, 12, 18, 46, 12, 18])
    for r in (ligne + 1, ligne + len(rangs) - 1, ligne + len(rangs)):
        for j in range(1, 7):
            ws.cell(r, j).font = gras
    ligne = fin_l
    ws.cell(ligne, 1, "Explications").font = Font(bold=True, size=12, color=couleur)
    for k, para in enumerate(vue["explication"], start=1):
        c = ws.cell(ligne + k, 1, para)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=ligne + k, start_column=1, end_row=ligne + k, end_column=6)
        ws.row_dimensions[ligne + k].height = 32
    ligne += len(vue["explication"]) + 2
    ws.cell(ligne, 1, f"Généré par {PRODUIT_COMPLET} {__version__} — {EDITEUR['copyright']} — "
                      f"{datetime.now():%d/%m/%Y %H:%M}").font = Font(color=GRIS, size=8, italic=True)

    # 2. Écritures à passer
    ws = wb.create_sheet("Écritures à passer")
    ligne = entete(ws, "Écritures à passer en comptabilité")
    rangs = []
    for x in vue["ecritures"]:
        for m in x["mouvements"]:
            rangs.append([_d(x["date"]), x.get("journal") or "", m["compte"], m["libelle"], _n(m["debit"]) or None,
                          _n(m["credit"]) or None])
    tableau(ws, ligne, ["Date", "Journal", "Compte", "Libellé", "Débit", "Crédit"], rangs, {4, 5}, [12, 10, 12, 44, 16, 16])

    # 3. Pointages
    idx = lignes_index(vue)
    ws = wb.create_sheet("Pointages")
    ligne = entete(ws, "Correspondances banque ↔ comptabilité")
    rangs = []
    for pt in s["pointages"]:
        n = max(len(pt["banque"]), len(pt["compta"]))
        for k in range(n):
            b = idx.get(pt["banque"][k]) if k < len(pt["banque"]) else None
            c = idx.get(pt["compta"][k]) if k < len(pt["compta"]) else None
            rangs.append([pt["mode"] if k == 0 else "",
                          _d(b["date"]) if b else None, b["libelle"] if b else "", _n(b["flux"]) if b else None,
                          _d(c["date"]) if c else None, c["libelle"] if c else "", c.get("piece", "") if c else "",
                          _n(c["flux"]) if c else None])
    tableau(ws, ligne, ["Mode", "Date banque", "Libellé banque", "Montant banque", "Date compta", "Libellé compta",
                        "Pièce", "Montant compta"], rangs, {3, 7}, [12, 12, 36, 16, 12, 36, 18, 16])

    # 4. Non pointées
    ws = wb.create_sheet("Non pointées")
    ligne = entete(ws, "Opérations non rapprochées")
    pointes = {i for pt in s["pointages"] for i in pt["banque"] + pt["compta"]}
    rangs = []
    for li in s["banque"]["lignes"] + s["compta"]["lignes"]:
        if li["id"] in pointes:
            continue
        c = s["classements"].get(li["id"], {})
        rangs.append(["Banque" if li["cote"] == "banque" else "Comptabilité", _d(li["date"]), li["libelle"], _n(li["flux"]),
                      c.get("categorie", ""), c.get("compte", ""), {"a_comptabiliser": "À comptabiliser",
                      "suspens": "Suspens reporté", "ignorer": "Ignorée"}.get(c.get("action", ""), "")])
    tableau(ws, ligne, ["Côté", "Date", "Libellé", "Montant", "Catégorie", "Compte", "Traitement"], rangs, {3},
            [14, 12, 40, 16, 36, 10, 18])

    # 5. Contrôles
    ws = wb.create_sheet("Contrôles")
    ligne = entete(ws, "Contrôles réalisés")
    tableau(ws, ligne, ["Code", "Contrôle", "Résultat", "Détail"],
            [[c["code"], c["titre"], STATUTS.get(c["statut"], c["statut"]), c["message"]] for c in vue["controles"]],
            set(), [8, 36, 14, 90])

    # 6-7. Sources normalisées
    for cle, titre in (("banque", "Relevé bancaire"), ("compta", "Extrait comptable")):
        ws = wb.create_sheet(titre)
        ligne = entete(ws, f"{titre} — données lues ({s[cle]['methode']})")
        tableau(ws, ligne, ["Réf.", "Date", "Valeur", "Libellé", "Référence", "Pièce", "Débit", "Crédit", "Solde", "Alertes"],
                [[li["id"], _d(li["date"]), _d(li["date_valeur"]), li["libelle"], li["reference"], li["piece"],
                  _n(li["debit"]) or None, _n(li["credit"]) or None, _n(li["solde"]) if li["solde"] is not None else None,
                  "; ".join(li["alertes"])] for li in s[cle]["lignes"]], {6, 7, 8}, [7, 12, 12, 40, 18, 18, 16, 16, 16, 30])

    # 8. Journal d'audit
    ws = wb.create_sheet("Journal d'audit")
    ligne = entete(ws, "Journal d'audit")
    tableau(ws, ligne, ["Quand", "Action", "Détails"],
            [[j["quand"], j["action"], ", ".join(f"{k}={v}" for k, v in j.items() if k not in ("quand", "action"))]
             for j in s["journal"]], set(), [20, 30, 90])
    wb.properties.creator = f"{PRODUIT_COMPLET} {__version__} — {EDITEUR['mention']}"
    wb.properties.title = "État de rapprochement bancaire"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    wb.save(chemin)
    return chemin


# ── CSV d'import comptable ─────────────────────────────────────────────────
def csv_ecritures(vue: dict, chemin: Path) -> Path:
    with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Journal", "Date", "Compte", "Libelle", "Debit", "Credit"])
        for x in vue["ecritures"]:
            for m in x["mouvements"]:
                w.writerow([x.get("journal") or "", fmt_date(_d(x["date"])), m["compte"], m["libelle"],
                            str(m["debit"]).replace(".", ",") if m["debit"] else "",
                            str(m["credit"]).replace(".", ",") if m["credit"] else ""])
    return chemin


# ── PDF ─────────────────────────────────────────────────────────────────────
def pdf(vue: dict, entreprise: dict, chemin: Path, logo_editeur: Path | None = None) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        CondPageBreak,
        Image,
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    s, e = vue["session"], vue["etat"]
    dec = e.get("decimales", 0)
    devise = s["compte"].get("devise") or s["banque"].get("devise") or ""
    couleur = colors.HexColor("#" + (entreprise.get("couleur") or VERT).lstrip("#"))
    nuit = colors.HexColor("#" + NUIT)
    gris = colors.HexColor("#" + GRIS)
    fond = colors.HexColor("#" + FOND)
    st = getSampleStyleSheet()
    corps = ParagraphStyle("corps", parent=st["BodyText"], fontName="Helvetica", fontSize=9, leading=12.5)
    petit = ParagraphStyle("petit", parent=corps, fontSize=8, leading=10, textColor=gris)
    h1 = ParagraphStyle("h1", parent=corps, fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=nuit)
    h2 = ParagraphStyle("h2", parent=corps, fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=couleur,
                        spaceBefore=10, spaceAfter=5)
    cell = ParagraphStyle("cell", parent=corps, fontSize=8, leading=10)
    f = lambda v: fmt_montant(v, dec) if v not in (None, "") else ""  # noqa: E731

    def pied(canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setStrokeColor(couleur)
        canvas.setLineWidth(2)
        canvas.line(15 * mm, h - 12 * mm, w - 15 * mm, h - 12 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(gris)
        canvas.drawString(15 * mm, h - 10 * mm, (entreprise.get("nom") or "") + " — État de rapprochement bancaire")
        canvas.drawRightString(w - 15 * mm, h - 10 * mm, "Document confidentiel")
        canvas.setLineWidth(0.5)
        canvas.line(15 * mm, 14 * mm, w - 15 * mm, 14 * mm)
        if logo_editeur and logo_editeur.exists():
            canvas.drawImage(str(logo_editeur), 15 * mm, 6.5 * mm, width=16 * mm, height=6 * mm,
                             preserveAspectRatio=True, mask="auto")
        canvas.drawString(33 * mm, 9 * mm, f"Généré par {PRODUIT_COMPLET} {__version__} — {EDITEUR['copyright']} "
                                           f"— {datetime.now():%d/%m/%Y %H:%M}")
        canvas.drawRightString(w - 15 * mm, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    def table(data, largeurs, entete=True, gras_lignes=(), styles_sup=()):
        t = Table(data, colWidths=largeurs, repeatRows=1 if entete else 0)
        style = [
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#D9DDD4")),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
        if entete:
            style += [("BACKGROUND", (0, 0), (-1, 0), couleur), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                      ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
        for r in gras_lignes:
            style += [("FONTNAME", (0, r), (-1, r), "Helvetica-Bold"), ("BACKGROUND", (0, r), (-1, r), fond)]
        t.setStyle(TableStyle(style + list(styles_sup)))
        return t

    elements = []
    # En-tête client
    logo = entreprise.get("logo")
    bloc_id = [Paragraph(f"<b>{entreprise.get('nom') or 'Entreprise'}</b>", ParagraphStyle("n", parent=corps, fontSize=12, leading=15))]
    for x in (entreprise.get("adresse"), " ".join(v for v in (entreprise.get("ville"), entreprise.get("pays")) if v),
              entreprise.get("telephone"), entreprise.get("email"), entreprise.get("identifiant")):
        if x:
            bloc_id.append(Paragraph(x, petit))
    if logo and Path(logo).exists():
        img = Image(logo)
        ratio = img.imageWidth / max(img.imageHeight, 1)
        img.drawHeight, img.drawWidth = 18 * mm, min(18 * mm * ratio, 55 * mm)
        elements.append(Table([[img, bloc_id]], colWidths=[60 * mm, 120 * mm],
                              style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    else:
        elements += bloc_id
    elements += [Spacer(1, 6 * mm), Paragraph("État de rapprochement bancaire", h1)]
    compte = s["compte"]
    elements.append(Paragraph(
        f"{'' if (compte.get('intitule') or '').lower().startswith('compte') else 'Compte '}"
        f"<b>{compte.get('intitule') or s['banque']['numero_compte']}</b>"
        f"{' n° ' + s['banque']['numero_compte'] if s['banque']['numero_compte'] and s['banque']['numero_compte'] not in (compte.get('intitule') or '') else ''}"
        f" — compte comptable <b>{compte.get('compte_comptable') or s['compta']['numero_compte']}</b> — période du "
        f"<b>{fmt_date(_d(s['debut']))}</b> au <b>{fmt_date(_d(s['fin']))}</b> — devise {devise}", corps))
    statut = {"equilibre": ("ÉQUILIBRÉ", couleur), "arrondi": ("ÉQUILIBRÉ À L'ARRONDI PRÈS", couleur),
              "ecart": ("ÉCART À JUSTIFIER", colors.HexColor("#B42318"))}[e["statut"]]
    elements += [Spacer(1, 3 * mm), Table([[Paragraph(f"<font color='white'><b>{statut[0]}</b> — écart "
                                                       f"{fmt_montant(e['ecart'], 2)} {devise}</font>", corps)]],
                                          colWidths=[180 * mm], style=[("BACKGROUND", (0, 0), (-1, -1), statut[1]),
                                                                       ("LEFTPADDING", (0, 0), (-1, -1), 8)]),
                 Spacer(1, 4 * mm)]

    # État en deux colonnes
    cc, cb = e["compta"], e["banque"]
    data = [["Comptabilité (compte banque)", "Montant", "Banque (relevé)", "Montant"],
            [f"Solde au {fmt_date(_d(s['fin']))}", f(cc["solde"]), f"Solde au {fmt_date(_d(s['fin']))}", f(cb["solde"])]]
    g = [(Paragraph(f"{a['categorie']}<br/><font size=7 color='#5E645A'>{fmt_date(_d(a['date']))} · {a['libelle']}</font>", cell),
          f(a["flux"])) for a in cc["ajustements"] + cc["a_justifier"]]
    dr = [(Paragraph(f"{a['categorie']}<br/><font size=7 color='#5E645A'>{fmt_date(_d(a['date']))} · {a['libelle']}</font>", cell),
           f(a["flux"])) for a in cb["ajustements"]]
    # Pour rester lisible, on regroupe par catégorie au-delà de 8 lignes.
    if len(g) > 8:
        par: dict[str, Decimal] = {}
        nbr: dict[str, int] = {}
        for a in cc["ajustements"] + cc["a_justifier"]:
            par[a["categorie"]] = par.get(a["categorie"], Decimal(0)) + Decimal(str(a["flux"]))
            nbr[a["categorie"]] = nbr.get(a["categorie"], 0) + 1
        g = [(Paragraph(f"{k} <font color='#5E645A'>({nbr[k]} opérations)</font>", cell), f(v)) for k, v in par.items()]
    for k in range(max(len(g), len(dr))):
        a = g[k] if k < len(g) else ("", "")
        b = dr[k] if k < len(dr) else ("", "")
        data.append([a[0], a[1], b[0], b[1]])
    data.append(["Solde rapproché", f(cc["solde_rapproche"]), "Solde rapproché", f(cb["solde_rapproche"])])
    elements.append(table(data, [62 * mm, 28 * mm, 62 * mm, 28 * mm], gras_lignes=(1, len(data) - 1),
                          styles_sup=[("ALIGN", (1, 0), (1, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                                      ("LINEAFTER", (1, 0), (1, -1), 1, couleur)]))

    # Écritures à passer
    if vue["ecritures"]:
        elements.append(Paragraph("Écritures à passer", h2))
        data = [["Date", "Journal", "Compte", "Libellé", "Débit", "Crédit"]]
        for x in vue["ecritures"]:
            for m in x["mouvements"]:
                data.append([fmt_date(_d(x["date"])), x.get("journal") or "", m["compte"], Paragraph(m["libelle"], cell),
                             f(m["debit"]) if m["debit"] else "", f(m["credit"]) if m["credit"] else ""])
        tot = sum(Decimal(str(x["montant"])) for x in vue["ecritures"])
        data.append(["", "", "", "Total", f(tot), f(tot)])
        elements.append(table(data, [20 * mm, 18 * mm, 22 * mm, 72 * mm, 24 * mm, 24 * mm], gras_lignes=(len(data) - 1,),
                              styles_sup=[("ALIGN", (4, 0), (5, -1), "RIGHT")]))

    # Explications
    elements.append(Paragraph("Analyse et explications", h2))
    for para in vue["explication"]:
        elements += [Paragraph(para, corps), Spacer(1, 1.5 * mm)]

    # Signatures
    sign = Table([["Établi par", "Vérifié par", "Approuvé par"],
                  [entreprise.get("utilisateur") or "", "", ""], ["Date et signature :", "Date et signature :", "Date et signature :"],
                  ["\n\n\n", "", ""]], colWidths=[60 * mm] * 3,
                 style=[("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("BOX", (0, 0), (0, -1), 0.5, gris), ("BOX", (1, 0), (1, -1), 0.5, gris),
                        ("BOX", (2, 0), (2, -1), 0.5, gris), ("TEXTCOLOR", (0, 2), (-1, 2), gris)])
    elements += [Spacer(1, 5 * mm), KeepTogether([Paragraph("Validation", h2), sign])]

    # Annexes
    # Saut de page seulement si la place manque : la page 2 n'est plus laissée presque vide.
    elements += [CondPageBreak(70 * mm), Paragraph("Annexe 1 — Contrôles réalisés", h2)]
    couleurs_statut = {"ok": "#326E00", "alerte": "#B54708", "erreur": "#B42318", "info": "#5E645A"}
    data = [["Code", "Contrôle", "Résultat", "Détail"]]
    for c in vue["controles"]:
        data.append([c["code"], Paragraph(c["titre"], cell),
                     Paragraph(f"<font color='{couleurs_statut.get(c['statut'], '#000')}'><b>{STATUTS.get(c['statut'], c['statut'])}</b></font>", cell),
                     Paragraph(c["message"], cell)])
    elements.append(table(data, [12 * mm, 42 * mm, 22 * mm, 104 * mm]))

    idx = lignes_index(vue)
    elements.append(Paragraph("Annexe 2 — Correspondances établies", h2))
    data = [["Date banque", "Libellé banque", "Date compta", "Libellé / pièce compta", "Montant", "Mode"]]
    for pt in s["pointages"]:
        n = max(len(pt["banque"]), len(pt["compta"]))
        for k in range(n):
            b = idx.get(pt["banque"][k]) if k < len(pt["banque"]) else None
            c = idx.get(pt["compta"][k]) if k < len(pt["compta"]) else None
            data.append([fmt_date(_d(b["date"])) if b else "", Paragraph(b["libelle"] if b else "", cell),
                         fmt_date(_d(c["date"])) if c else "",
                         Paragraph((c["libelle"] + (f" · {c['piece']}" if c.get("piece") else "")) if c else "", cell),
                         f(abs(Decimal(str((b or c)["flux"])))), Paragraph(pt["mode"], cell) if k == 0 else ""])
    elements.append(table(data, [18 * mm, 49 * mm, 18 * mm, 49 * mm, 24 * mm, 22 * mm],
                          styles_sup=[("ALIGN", (4, 0), (4, -1), "RIGHT")]))

    doc = SimpleDocTemplate(str(chemin), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=17 * mm,
                            bottomMargin=19 * mm, title="État de rapprochement bancaire",
                            author=entreprise.get("nom") or "", creator=f"{PRODUIT_COMPLET} {__version__} — {EDITEUR['mention']}")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc.build(elements, onFirstPage=pied, onLaterPages=pied)
    return chemin
