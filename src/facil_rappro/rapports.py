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


# ── Présentation « comptes réciproques » (état des banques) ────────────────
def _dc(flux: Decimal, entree_au_debit: bool) -> tuple[Decimal | None, Decimal | None]:
    """Flux signé → (débit, crédit) dans le compte voulu."""
    v = abs(flux)
    if not v:
        return None, None
    return (v, None) if (flux > 0) == entree_au_debit else (None, v)


def etat_comptes_reciproques(vue: dict) -> dict:
    """État de rapprochement présenté comme dans les cabinets : « le compte banque chez nous » (compte 52, solde
    débiteur au débit) face à « notre compte à la banque » (relevé, solde créditeur au crédit).

    Chaque côté : solde à rapprocher, régularisations (opérations connues de l'autre côté seulement), totaux,
    solde rapproché. Les frais et agios sont regroupés par nature ; les opérations à identifier sont détaillées.
    """
    s, e = vue["session"], vue["etat"]
    debut, fin = _d(s["debut"]), _d(s["fin"])
    D = lambda v: Decimal(str(v)) if v is not None else Decimal(0)  # noqa: E731
    lignes_c = [x for x in s["compta"]["lignes"] if not x["id"].startswith("R")]
    lignes_b = [x for x in s["banque"]["lignes"] if not x["id"].startswith("R")]

    def cote(nom: str, rel: dict, lignes: list[dict], solde: Decimal, regs: list[tuple], entree_au_debit: bool) -> dict:
        rangs = []
        if rel.get("solde_ouverture") is not None:
            o = D(rel["solde_ouverture"])
            rangs.append({"date": debut, "libelle": "Solde précédent", "type": "info",
                          "debit": _dc(o, entree_au_debit)[0], "credit": _dc(o, entree_au_debit)[1]})
            rangs.append({"date": fin, "libelle": f"Opérations au {fmt_date(fin)}", "type": "info",
                          "debit": sum((D(x["debit"]) for x in lignes), Decimal(0)) or None,
                          "credit": sum((D(x["credit"]) for x in lignes), Decimal(0)) or None})
        d0, c0 = _dc(solde, entree_au_debit)
        rangs.append({"date": fin, "libelle": "Solde à rapprocher", "type": "solde", "debit": d0, "credit": c0})
        td, tc = Decimal(0), Decimal(0)
        for jour, libelle, flux in regs:
            d, c = _dc(flux, entree_au_debit)
            td += d or 0
            tc += c or 0
            rangs.append({"date": jour, "libelle": libelle, "type": "regularisation", "debit": d, "credit": c})
        rangs.append({"date": None, "libelle": "Total régularisations", "type": "total", "debit": td, "credit": tc})
        rapproche = solde + sum((f for _, _, f in regs), Decimal(0))
        d1, c1 = _dc(rapproche, entree_au_debit)
        rangs.append({"date": fin, "libelle": "Solde rapproché", "type": "solde", "debit": d1, "credit": c1})
        return {"titre": nom, "rangs": rangs, "solde_rapproche": rapproche}

    # Régularisations en comptabilité : opérations de la banque absentes de nos livres.
    regs_c: list[tuple] = []
    groupes: dict[str, list] = {}
    for a in e["compta"]["ajustements"] + e["compta"]["a_justifier"]:
        flux = D(a["flux"])
        if a.get("compte") and a.get("compte") != "4711" and a.get("action") == "a_comptabiliser":
            groupes.setdefault(a["categorie"], []).append(flux)
        else:
            regs_c.append((_d(a["date"]), a["libelle"] or a["categorie"], flux))
    periode = f"{debut:%m/%y}–{fin:%m/%y}" if debut and fin else ""
    regs_c = [(fin, f"{cat} {periode}".strip() + (f" ({len(v)} op.)" if len(v) > 1 else ""), sum(v, Decimal(0)))
              for cat, v in groupes.items()] + regs_c
    # Régularisations à la banque : nos écritures pas encore passées par la banque (suspens).
    regs_b = [(_d(a["date"]), a["libelle"], D(a["flux"])) for a in e["banque"]["ajustements"]]

    banque = s["compte"].get("banque") or "BANQUE"
    gauche = cote(f"LE COMPTE {banque.upper()} CHEZ NOUS", s["compta"], lignes_c, D(e["compta"]["solde"]), regs_c, True)
    droite = cote(f"NOTRE COMPTE À LA {banque.upper()}", s["banque"], lignes_b, D(e["banque"]["solde"]), regs_b, False)
    return {"gauche": gauche, "droite": droite, "ecart": gauche["solde_rapproche"] - droite["solde_rapproche"],
            "compte_comptable": s["compte"].get("compte_comptable") or s["compta"].get("numero_compte", ""),
            "numero_bancaire": s["banque"].get("numero_compte") or s["compte"].get("numero_bancaire", "")}


def compte_general(vue: dict) -> list[dict]:
    """Le compte banque (52) tel qu'un grand livre : solde d'ouverture, écritures lues, écritures à passer
    proposées (marquées), solde progressif, total des mouvements."""
    s = vue["session"]
    D = lambda v: Decimal(str(v)) if v is not None else Decimal(0)  # noqa: E731
    debut, fin = _d(s["debut"]), _d(s["fin"])
    solde = D(s["compta"].get("solde_ouverture"))
    banque = s["compte"].get("compte_comptable") or s["compta"].get("numero_compte", "")
    rangs = [{"date": debut, "piece": "", "libelle": f"Solde au {fmt_date(debut)}", "type": "solde",
              "debit": None, "credit": None, "solde": solde}]
    td, tc = Decimal(0), Decimal(0)
    mouvements = [(_d(x["date"]), x.get("piece") or "", x["libelle"], D(x["debit"]), D(x["credit"]), "ecriture",
                   x.get("reference") or "")
                  for x in s["compta"]["lignes"] if not x["id"].startswith("R")]
    for x in vue["ecritures"]:
        for m in x["mouvements"]:
            if m["compte"] == banque:
                mouvements.append((_d(x["date"]) or fin, "À PASSER", m["libelle"], D(m["debit"]), D(m["credit"]),
                                   "a_passer", f"contrepartie {x['mouvements'][0 if m is x['mouvements'][1] else 1]['compte']}"))
    for jour, piece, libelle, debit, credit, type_, ref in mouvements:
        solde += debit - credit
        td += debit
        tc += credit
        rangs.append({"date": jour, "piece": piece, "libelle": libelle, "reference": ref, "type": type_,
                      "debit": debit or None, "credit": credit or None, "solde": solde})
    rangs.append({"date": None, "piece": "", "libelle": f"Total des mouvements du {fmt_date(debut)} au {fmt_date(fin)}",
                  "type": "total", "debit": td, "credit": tc, "solde": solde})
    return rangs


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

    # 1 bis. Présentation des banques : comptes réciproques, puis compte général du compte banque.
    er = etat_comptes_reciproques(vue)
    ws = wb.create_sheet("État (comptes réciproques)")
    ligne = entete(ws, "État de rapprochement — comptes réciproques")
    g, d = er["gauche"]["rangs"], er["droite"]["rangs"]
    rangs = [[er["gauche"]["titre"], None, None, None, er["droite"]["titre"], None, None, None]]
    for k in range(max(len(g), len(d))):
        rang = []
        for r in (g[k] if k < len(g) else None, d[k] if k < len(d) else None):
            rang += [r["date"], r["libelle"], _n(r["debit"]) or None, _n(r["credit"]) or None] if r else [None] * 4
        rangs.append(rang)
    tableau(ws, ligne, ["Dates", "Libellés", "Débit", "Crédit", "Dates", "Libellés", "Débit", "Crédit"], rangs,
            {2, 3, 6, 7}, [12, 44, 16, 16, 12, 44, 16, 16])
    ws.merge_cells(start_row=ligne + 1, start_column=1, end_row=ligne + 1, end_column=4)
    ws.merge_cells(start_row=ligne + 1, start_column=5, end_row=ligne + 1, end_column=8)
    for j in (1, 5):
        ws.cell(ligne + 1, j).font = gras
        ws.cell(ligne + 1, j).alignment = Alignment(horizontal="center")
    for k in range(max(len(g), len(d))):
        for col, cote in ((1, g), (5, d)):
            if k < len(cote) and cote[k]["type"] in ("solde", "total"):
                for j in range(col, col + 4):
                    ws.cell(ligne + 2 + k, j).font = gras
    fin_l = ligne + len(rangs) + 2
    ws.cell(fin_l, 1, "Écart entre soldes rapprochés").font = gras
    ws.cell(fin_l, 3, _n(er["ecart"])).number_format = "#,##0.00"

    ws = wb.create_sheet("Compte général")
    ligne = entete(ws, "Compte général — compte banque après écritures à passer")
    cg = compte_general(vue)
    rangs = [[r["date"], r["piece"], r["libelle"], r.get("reference", ""), _n(r["debit"]) or None,
              _n(r["credit"]) or None, _n(r["solde"]) if r["solde"] >= 0 else None,
              -_n(r["solde"]) if r["solde"] < 0 else None] for r in cg]
    tableau(ws, ligne, ["Date", "Pièce", "Libellé", "Référence", "Débit", "Crédit", "Solde débiteur",
                        "Solde créditeur"], rangs, {4, 5, 6, 7}, [12, 18, 44, 24, 16, 16, 18, 18])
    for i, r in enumerate(cg, start=1):
        if r["type"] == "a_passer":
            for j in range(1, 9):
                ws.cell(ligne + i, j).font = Font(italic=True, color=couleur)
        elif r["type"] in ("solde", "total"):
            for j in range(1, 9):
                ws.cell(ligne + i, j).font = gras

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
            rangs.append([pt.get("code", "") if k == 0 else "", pt["mode"] if k == 0 else "",
                          _d(b["date"]) if b else None, b["libelle"] if b else "", _n(b["flux"]) if b else None,
                          _d(c["date"]) if c else None, c["libelle"] if c else "", c.get("piece", "") if c else "",
                          _n(c["flux"]) if c else None])
    tableau(ws, ligne, ["Lettrage", "Mode", "Date banque", "Libellé banque", "Montant banque", "Date compta",
                        "Libellé compta", "Pièce", "Montant compta"], rangs, {4, 8}, [10, 12, 12, 36, 16, 12, 36, 18, 16])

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
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        BaseDocTemplate,
        CondPageBreak,
        Frame,
        Image,
        KeepTogether,
        NextPageTemplate,
        PageBreak,
        PageTemplate,
        Paragraph,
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
        w, h = canvas._pagesize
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
    data = [["Lettr.", "Date banque", "Libellé banque", "Date compta", "Libellé / pièce compta", "Montant", "Mode"]]
    for pt in s["pointages"]:
        n = max(len(pt["banque"]), len(pt["compta"]))
        for k in range(n):
            b = idx.get(pt["banque"][k]) if k < len(pt["banque"]) else None
            c = idx.get(pt["compta"][k]) if k < len(pt["compta"]) else None
            data.append([pt.get("code", "") if k == 0 else "",
                         fmt_date(_d(b["date"])) if b else "", Paragraph(b["libelle"] if b else "", cell),
                         fmt_date(_d(c["date"])) if c else "",
                         Paragraph((c["libelle"] + (f" · {c['piece']}" if c.get("piece") else "")) if c else "", cell),
                         f(abs(Decimal(str((b or c)["flux"])))), Paragraph(pt["mode"], cell) if k == 0 else ""])
    elements.append(table(data, [11 * mm, 17 * mm, 45 * mm, 17 * mm, 45 * mm, 24 * mm, 21 * mm],
                          styles_sup=[("ALIGN", (5, 0), (5, -1), "RIGHT")]))

    elements += _pages_presentation_banque(vue, entreprise, f, corps, petit, h1, h2, cell, table, couleur, mm,
                                           NextPageTemplate, PageBreak, Paragraph, Spacer, Table, devise)

    doc = BaseDocTemplate(str(chemin), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=17 * mm,
                          bottomMargin=19 * mm, title="État de rapprochement bancaire",
                          author=entreprise.get("nom") or "", creator=f"{PRODUIT_COMPLET} {__version__} — {EDITEUR['mention']}")
    lw, lh = landscape(A4)
    doc.addPageTemplates([
        PageTemplate("portrait", [Frame(15 * mm, 19 * mm, A4[0] - 30 * mm, A4[1] - 36 * mm, id="p")], onPage=pied,
                     pagesize=A4),
        PageTemplate("paysage", [Frame(15 * mm, 19 * mm, lw - 30 * mm, lh - 36 * mm, id="l")], onPage=pied,
                     pagesize=landscape(A4)),
    ])
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc.build(elements)
    return chemin


def _pages_presentation_banque(vue, entreprise, f, corps, petit, h1, h2, cell, table, couleur, mm,
                               NextPageTemplate, PageBreak, Paragraph, Spacer, Table, devise) -> list:
    """Pages paysage : état en comptes réciproques, puis compte général du compte banque."""
    from reportlab.lib import colors

    s = vue["session"]
    er = etat_comptes_reciproques(vue)
    gris_trait = colors.HexColor("#9AA394")
    out = [NextPageTemplate("paysage"), PageBreak(),
           Paragraph(f"État de rapprochement bancaire du {fmt_date(_d(s['debut']))} au {fmt_date(_d(s['fin']))}", h1),
           Paragraph(f"Compte n° <b>{er['numero_bancaire']}</b> — compte comptable <b>{er['compte_comptable']}</b>"
                     f" — devise {devise} — présentation en comptes réciproques", corps), Spacer(1, 4 * mm)]
    g, d = er["gauche"]["rangs"], er["droite"]["rangs"]
    data = [[er["gauche"]["titre"], "", "", "", er["droite"]["titre"], "", "", ""],
            ["Dates", "Libellés", "Débit", "Crédit", "Dates", "Libellés", "Débit", "Crédit"]]
    styles = []
    for k in range(max(len(g), len(d))):
        rang = []
        for cote in (g, d):
            r = cote[k] if k < len(cote) else None
            rang += [fmt_date(r["date"]) if r and r["date"] else "", Paragraph(r["libelle"], cell) if r else "",
                     f(r["debit"]) if r and r["debit"] else "", f(r["credit"]) if r and r["credit"] else ""]
            if r and r["type"] in ("solde", "total"):
                col = 0 if cote is g else 4
                styles += [("FONTNAME", (col, k + 2), (col + 3, k + 2), "Helvetica-Bold"),
                           ("BACKGROUND", (col, k + 2), (col + 3, k + 2), colors.HexColor("#" + FOND))]
        data.append(rang)
    largeurs = [19 * mm, 62 * mm, 26 * mm, 26 * mm] * 2
    t = table(data, largeurs, gras_lignes=(), styles_sup=[
        ("SPAN", (0, 0), (3, 0)), ("SPAN", (4, 0), (7, 0)), ("ALIGN", (0, 0), (-1, 1), "CENTER"),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#" + FOND)), ("TEXTCOLOR", (0, 1), (-1, 1), colors.black),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("ALIGN", (2, 2), (3, -1), "RIGHT"), ("ALIGN", (6, 2), (7, -1), "RIGHT"),
        ("LINEAFTER", (3, 0), (3, -1), 1.2, couleur), ("BOX", (0, 0), (-1, -1), 0.6, gris_trait),
        ("INNERGRID", (0, 1), (-1, -1), 0.25, gris_trait), *styles])
    t.repeatRows = 2
    out.append(t)
    ecart = er["ecart"]
    out += [Spacer(1, 3 * mm), Paragraph(
        f"Solde rapproché chez nous : <b>{f(er['gauche']['solde_rapproche'])}</b> — solde rapproché à la banque : "
        f"<b>{f(er['droite']['solde_rapproche'])}</b> — écart : <b>{fmt_montant(ecart, 2)}</b> {devise}", corps)]

    # Compte général du compte banque après les écritures à passer.
    rangs = compte_general(vue)
    out += [PageBreak(), Paragraph("Compte général — compte banque après écritures à passer", h1),
            Paragraph(f"Compte <b>{er['compte_comptable']}</b> — {s['compte'].get('intitule') or ''} — du "
                      f"{fmt_date(_d(s['debut']))} au {fmt_date(_d(s['fin']))} — devise {devise}. Les écritures "
                      "« À PASSER » sont celles proposées par le rapprochement (en italique).", petit), Spacer(1, 3 * mm)]
    data = [["Date", "Pièce", "Libellé", "Référence", "Débit", "Crédit", "Solde débiteur", "Solde créditeur"]]
    styles = []
    for i, r in enumerate(rangs, start=1):
        solde = r["solde"]
        lib = f"<i>{r['libelle']}</i>" if r["type"] == "a_passer" else r["libelle"]
        data.append([fmt_date(r["date"]) if r["date"] else "", r["piece"], Paragraph(lib, cell),
                     Paragraph(r.get("reference", ""), cell), f(r["debit"]) if r["debit"] else "",
                     f(r["credit"]) if r["credit"] else "", f(solde) if solde >= 0 else "", f(-solde) if solde < 0 else ""])
        if r["type"] == "a_passer":
            styles.append(("FONTNAME", (0, i), (-1, i), "Helvetica-Oblique"))
            styles.append(("TEXTCOLOR", (0, i), (-1, i), couleur))
        if r["type"] in ("solde", "total"):
            styles += [("FONTNAME", (0, i), (-1, i), "Helvetica-Bold"),
                       ("BACKGROUND", (0, i), (-1, i), colors.HexColor("#" + FOND))]
    out.append(table(data, [18 * mm, 30 * mm, 75 * mm, 42 * mm, 26 * mm, 26 * mm, 25 * mm, 25 * mm],
                     styles_sup=[("ALIGN", (4, 0), (-1, -1), "RIGHT"), *styles]))
    return out
