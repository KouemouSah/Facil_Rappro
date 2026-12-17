"""Analyse et dossier annuel des rapprochements (plusieurs périodes, un ou plusieurs comptes).

Ce que les données permettent, et seulement cela : les comptes de banque (52) tels que rapprochés.
- Frais et agios bancaires par mois : lignes de frais/agios du relevé + frais retenus dans des virements
  (pointages « frais »), comptés une fois.
- Encaissements et décaissements bancaires par mois : lignes réelles du relevé (les frais inclus n'y sont pas
  ajoutés une seconde fois).
- Suspens ouverts à la fin de chaque période, avec leur ancienneté.
- Qualité : taux de pointage, montants à identifier (4711), écart final.
Ce n'est pas une analyse financière de l'entreprise : ni chiffre d'affaires, ni charges par nature, ni tiers fiables.

Périodes qui se chevauchent pour un même compte (deux brouillons tirés de fichiers différents) : une seule est
retenue (validée d'abord, sinon la plus récente), pour ne jamais compter deux fois les mêmes opérations.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .modeles import ZERO, en_json
from .moteur import Parametres, Session, etat, non_pointees

FRAIS, AGIOS = "Frais bancaires", "Agios et intérêts débiteurs"


def _nature_charge(compte: str, categorie: str) -> str | None:
    c = (categorie or "").lower()
    if compte == "6745" or "agio" in c or "intérêts débiteurs" in c:
        return AGIOS
    if compte == "6318" or "frais" in c or "commission" in c:
        return FRAIS
    return None


def _mois(d: date | None) -> str:
    return d.strftime("%Y-%m") if d else ""


def retenir(sessions: list[Session]) -> tuple[list[Session], list[Session]]:
    """Une période par compte et par intervalle : (retenues, écartées pour chevauchement)."""
    ordre = sorted(sessions, key=lambda s: (s.statut != "valide", s.valide_le or "", s.cree_le or ""), reverse=False)
    # Validées d'abord ; parmi les brouillons, le plus récent d'abord.
    ordre = [s for s in ordre if s.statut == "valide"] + sorted(
        (s for s in ordre if s.statut != "valide"), key=lambda s: s.cree_le or "", reverse=True)
    retenues: list[Session] = []
    ecartees: list[Session] = []
    for s in ordre:
        chevauche = any(r.compte.id == s.compte.id and s.debut and s.fin and r.debut and r.fin
                        and s.debut <= r.fin and r.debut <= s.fin for r in retenues)
        (ecartees if chevauche else retenues).append(s)
    return sorted(retenues, key=lambda s: (s.compte.intitule, s.debut or date.min)), ecartees


def _regle(p: Parametres, ligne):
    return next((r for r in p.regles if r.s_applique(ligne)), None)


def lignes_plates(s: Session, p: Parametres) -> list[dict]:
    """Une ligne par opération réelle (hors suspens reportés de la période précédente, déjà comptés avant), avec
    ses dimensions : prête pour un tableau croisé dynamique."""
    pointe = {i: pt for pt in s.pointages for i in pt.banque + pt.compta}
    out = []
    for ligne in s.banque.lignes + s.compta.lignes:
        if ligne.id.startswith("R"):
            continue
        c = s.classements.get(ligne.id, {})
        pt = pointe.get(ligne.id)
        regle = _regle(p, ligne) if ligne.cote == "banque" else None
        specifique = regle is not None and regle.motif != "."
        categorie = c.get("categorie") or (regle.categorie if specifique else "")
        compte = c.get("compte") or (regle.compte if specifique else "")
        if not categorie:
            categorie = "Opérations rapprochées" if pt else ("Encaissement à identifier" if ligne.flux > 0
                                                              else "Décaissement à identifier")
        traitement = ("Rapprochée" if pt else {"a_comptabiliser": "À comptabiliser", "suspens": "Suspens",
                                               "ignorer": "Ignorée"}.get(c.get("action", ""), "Suspens"))
        out.append({
            "rapprochement": s.id, "compte": s.compte.intitule or s.banque.numero_compte, "compte_id": s.compte.id,
            "periode": f"{s.debut} → {s.fin}", "statut": "Validé" if s.statut == "valide" else "Brouillon",
            "mois": _mois(ligne.date), "date": ligne.date, "cote": "Banque" if ligne.cote == "banque" else "Comptabilité",
            "libelle": ligne.libelle, "montant": ligne.flux, "sens": "Entrée" if ligne.flux > 0 else "Sortie",
            "categorie": categorie, "compte_comptable": compte, "traitement": traitement,
            "lettrage": pt.code if pt else "", "charge": _nature_charge(compte, categorie) if ligne.cote == "banque" else None,
        })
    return out


def _frais_inclus(s: Session) -> list[dict]:
    """Frais retenus par la banque à l'intérieur d'un virement (pointages « frais ») : une charge, pas un flux."""
    idx = s.index()
    out = []
    for pt in s.pointages:
        if pt.mode == "frais" and pt.ecart < 0 and pt.banque and pt.banque[0] in idx:
            b = idx[pt.banque[0]]
            out.append({"mois": _mois(b.date), "montant": -pt.ecart, "libelle": f"Frais inclus dans « {b.libelle} »",
                        "compte": s.compte.intitule, "date": b.date})
    return out


def analyser(sessions: list[Session], p: Parametres, du: date | None = None, au: date | None = None) -> dict:
    retenues, ecartees = retenir(sessions)
    dans = lambda d: d is not None and (du is None or d >= du) and (au is None or d <= au)  # noqa: E731
    lignes, periodes, suspens = [], [], []
    frais_mois: dict[str, dict[str, Decimal]] = {}
    frais_inclus = ZERO
    flux_mois: dict[str, dict[str, Decimal]] = {}
    for s in retenues:
        e = etat(s, p)
        rows = [x for x in lignes_plates(s, p) if dans(x["date"])]
        lignes += rows
        for x in rows:
            if x["cote"] != "Banque":
                continue
            f = flux_mois.setdefault(x["mois"], {"entrees": ZERO, "sorties": ZERO})
            f["entrees" if x["montant"] > 0 else "sorties"] += abs(x["montant"])
            if x["charge"] and x["montant"] < 0:
                c = frais_mois.setdefault(x["mois"], {FRAIS: ZERO, AGIOS: ZERO})
                c[x["charge"]] += -x["montant"]
        for fi in _frais_inclus(s):
            if dans(fi["date"]):
                frais_mois.setdefault(fi["mois"], {FRAIS: ZERO, AGIOS: ZERO})[FRAIS] += fi["montant"]
                frais_inclus += fi["montant"]
        nb, nc = non_pointees(s)
        ouverts = [x for x in nb + nc if s.classements.get(x.id, {}).get("action") != "a_comptabiliser"]
        for x in ouverts:
            suspens.append({"compte": s.compte.intitule, "periode_fin": s.fin, "cote": "Banque" if x.cote == "banque"
                            else "Comptabilité", "date": x.date, "libelle": x.libelle, "montant": x.flux,
                            "anciennete": (s.fin - x.date).days if s.fin and x.date else None})
        a_identifier = sum((abs(x.flux) for x in nb if s.classements.get(x.id, {}).get("compte") == "4711"), ZERO)
        periodes.append({
            "id": s.id, "compte": s.compte.intitule or s.banque.numero_compte, "compte_id": s.compte.id,
            "debut": s.debut, "fin": s.fin, "statut": "Validé" if s.statut == "valide" else "Brouillon",
            "solde_banque": s.banque.solde_cloture, "solde_compta": s.compta.solde_cloture, "ecart": e["ecart"],
            "statut_ecart": e["statut"], "taux_pointage": e["taux_pointage"], "nb_suspens": len(ouverts),
            "montant_suspens": sum((x.flux for x in ouverts), ZERO), "a_identifier": a_identifier,
            "devise": s.compte.devise or s.banque.devise,
        })
    mois = sorted(set(flux_mois) | set(frais_mois))
    total_frais = sum((v[FRAIS] for v in frais_mois.values()), ZERO)
    total_agios = sum((v[AGIOS] for v in frais_mois.values()), ZERO)
    return en_json({
        "periodes": periodes, "mois": mois, "lignes": lignes,
        "frais_mois": [{"mois": m, **{k: frais_mois.get(m, {}).get(k, ZERO) for k in (FRAIS, AGIOS)}} for m in mois],
        "flux_mois": [{"mois": m, **flux_mois.get(m, {"entrees": ZERO, "sorties": ZERO})} for m in mois],
        "suspens": sorted(suspens, key=lambda x: -(x["anciennete"] or 0)),
        "indicateurs": {
            "frais": total_frais, "agios": total_agios, "charges_bancaires": total_frais + total_agios,
            "frais_inclus": frais_inclus,
            "entrees": sum((v["entrees"] for v in flux_mois.values()), ZERO),
            "sorties": sum((v["sorties"] for v in flux_mois.values()), ZERO),
            "nb_periodes": len(periodes), "nb_brouillons": sum(1 for x in periodes if x["statut"] == "Brouillon"),
            "suspens_nb": len(suspens), "suspens_montant": sum((abs(x["montant"]) for x in suspens), ZERO),
            "a_identifier": sum((x["a_identifier"] for x in periodes), ZERO),
            "ecart_max": max((abs(x["ecart"]) for x in periodes), default=ZERO),
        },
        "ecartees": [{"id": s.id, "compte": s.compte.intitule, "debut": s.debut, "fin": s.fin} for s in ecartees],
        "series": [FRAIS, AGIOS],
    })


# ── Dossier annuel : Excel (avec table de données prête pour un tableau croisé) et PDF ──────────────────────
def _titre_perimetre(a: dict, du: date | None, au: date | None) -> str:
    comptes = sorted({x["compte"] for x in a["periodes"]})
    fr = lambda v: date.fromisoformat(v).strftime("%d/%m/%Y") if v else ""  # noqa: E731
    debut = du.strftime("%d/%m/%Y") if du else (fr(min(x["debut"] for x in a["periodes"])) if a["periodes"] else "")
    fin = au.strftime("%d/%m/%Y") if au else (fr(max(x["fin"] for x in a["periodes"])) if a["periodes"] else "")
    periode = f"du {debut} au {fin}" if debut and fin else ""
    return f"{', '.join(comptes) or 'Aucun compte'} — {periode}"


def dossier_excel(a: dict, entreprise: dict, chemin, du=None, au=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    from .rapports import GRIS, VERT

    couleur = (entreprise.get("couleur") or VERT).lstrip("#")
    wb = Workbook()

    def feuille(ws, titre, colonnes, rangs, largeurs, montants=(), table_nom=None):
        ws.cell(1, 1, entreprise.get("nom") or "Entreprise").font = Font(bold=True, size=12)
        ws.cell(2, 1, titre).font = Font(bold=True, size=15, color=couleur)
        ws.cell(3, 1, _titre_perimetre(a, du, au)).font = Font(color=GRIS)
        for j, c in enumerate(colonnes, start=1):
            x = ws.cell(5, j, c)
            x.font, x.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=couleur)
            ws.column_dimensions[get_column_letter(j)].width = largeurs[j - 1]
        for i, r in enumerate(rangs, start=6):
            for j, v in enumerate(r, start=1):
                est_date = isinstance(v, str) and len(v) == 10 and v[4] == "-" and v[7] == "-"
                x = ws.cell(i, j, date.fromisoformat(v) if est_date else v)  # vraies dates : regroupables par mois
                if est_date:
                    x.number_format = "dd/mm/yyyy"
                elif j - 1 in montants:
                    x.number_format = "#,##0.##"
        if table_nom and rangs:
            t = Table(displayName=table_nom, ref=f"A5:{get_column_letter(len(colonnes))}{5 + len(rangs)}")
            t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium7", showRowStripes=True)
            ws.add_table(t)
        ws.freeze_panes = "A6"

    ind = a["indicateurs"]
    ws = wb.active
    ws.title = "Synthèse"
    feuille(ws, "Dossier de rapprochement — synthèse", ["Indicateur", "Valeur"], [
        ["Périodes rapprochées", ind["nb_periodes"]], ["dont brouillons (non validés)", ind["nb_brouillons"]],
        ["Frais bancaires", ind["frais"]], ["Agios et intérêts débiteurs", ind["agios"]],
        ["Total charges bancaires", ind["charges_bancaires"]], ["Encaissements bancaires", ind["entrees"]],
        ["Décaissements bancaires", ind["sorties"]], ["Suspens ouverts (nombre)", ind["suspens_nb"]],
        ["Suspens ouverts (montant)", ind["suspens_montant"]], ["Montants à identifier (4711)", ind["a_identifier"]],
        ["Écart final le plus élevé", ind["ecart_max"]]], [38, 20], montants={1})
    ws.cell(18, 1, "Périmètre : comptes de banque rapprochés. Les frais retenus dans des virements sont comptés dans "
                   "les frais, pas une seconde fois dans les décaissements.").font = Font(italic=True, color=GRIS)
    feuille(wb.create_sheet("Périodes"), "Rapprochements de la période",
            ["Compte", "Début", "Fin", "Statut", "Solde banque", "Solde comptable", "Écart", "Taux de pointage %",
             "Suspens (nb)", "Suspens (montant)", "À identifier (4711)"],
            [[x["compte"], x["debut"], x["fin"], x["statut"], x["solde_banque"], x["solde_compta"], x["ecart"],
              x["taux_pointage"], x["nb_suspens"], x["montant_suspens"], x["a_identifier"]] for x in a["periodes"]],
            [26, 12, 12, 11, 16, 16, 12, 12, 10, 16, 16], montants={4, 5, 6, 9, 10})
    feuille(wb.create_sheet("Frais par mois"), "Frais et agios bancaires par mois",
            ["Mois", FRAIS, AGIOS, "Total"],
            [[x["mois"], x[FRAIS], x[AGIOS], x[FRAIS] + x[AGIOS]] for x in a["frais_mois"]], [12, 18, 26, 16],
            montants={1, 2, 3})
    feuille(wb.create_sheet("Flux par mois"), "Encaissements et décaissements bancaires par mois",
            ["Mois", "Encaissements", "Décaissements", "Solde des flux"],
            [[x["mois"], x["entrees"], x["sorties"], x["entrees"] - x["sorties"]] for x in a["flux_mois"]],
            [12, 18, 18, 18], montants={1, 2, 3})
    feuille(wb.create_sheet("Suspens"), "Suspens ouverts en fin de période",
            ["Compte", "Fin de période", "Côté", "Date", "Libellé", "Montant", "Ancienneté (jours)"],
            [[x["compte"], x["periode_fin"], x["cote"], x["date"], x["libelle"], x["montant"], x["anciennete"]]
             for x in a["suspens"]], [24, 14, 14, 12, 44, 16, 14], montants={5})
    cols = ["compte", "periode", "statut", "mois", "date", "cote", "libelle", "montant", "sens", "categorie",
            "compte_comptable", "traitement", "lettrage"]
    noms = ["Compte", "Période", "Statut", "Mois", "Date", "Côté", "Libellé", "Montant", "Sens", "Catégorie",
            "Compte comptable", "Traitement", "Lettrage"]
    feuille(wb.create_sheet("Données"), "Toutes les opérations (Insertion → Tableau croisé dynamique)", noms,
            [[x[c] for c in cols] for x in a["lignes"]], [22, 24, 11, 9, 12, 13, 40, 15, 9, 30, 12, 15, 9],
            montants={7}, table_nom="Operations")
    wb.save(chemin)
    return chemin


def dossier_pdf(a: dict, entreprise: dict, chemin, du=None, au=None, logo_editeur=None):
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing, Rect, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from . import EDITEUR, PRODUIT_COMPLET, __version__
    from .rapports import FOND, GRIS, NUIT, VERT
    from .texte import fmt_date, fmt_montant

    couleur = colors.HexColor("#" + (entreprise.get("couleur") or VERT).lstrip("#"))
    st = getSampleStyleSheet()
    corps = ParagraphStyle("c", parent=st["BodyText"], fontName="Helvetica", fontSize=9, leading=12.5)
    petit = ParagraphStyle("p", parent=corps, fontSize=8, leading=10, textColor=colors.HexColor("#" + GRIS))
    h1 = ParagraphStyle("h1", parent=corps, fontName="Helvetica-Bold", fontSize=17, leading=21,
                        textColor=colors.HexColor("#" + NUIT))
    h2 = ParagraphStyle("h2", parent=corps, fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=couleur,
                        spaceBefore=10, spaceAfter=5)
    f = lambda v: fmt_montant(Decimal(str(v)), 0) if v not in (None, "") else ""  # noqa: E731
    noms_mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    m_fr = lambda m: f"{noms_mois[int(m[5:7]) - 1]} {m[:4]}" if m else ""  # noqa: E731
    pct = lambda v: f"{Decimal(str(v)):.1f} %".replace(".", ",")  # noqa: E731
    d = lambda v: fmt_date(date.fromisoformat(v)) if v else ""  # noqa: E731

    def table(data, largeurs, totaux=False, droite_depuis=1):
        t = Table(data, colWidths=largeurs, repeatRows=1)
        style = [("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                 ("BACKGROUND", (0, 0), (-1, 0), couleur), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                 ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (droite_depuis, 0), (-1, -1), "RIGHT"),
                 ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#D9DDD4"))]
        if totaux:
            style += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                      ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#" + FOND))]
        t.setStyle(TableStyle(style))
        return t

    def pied(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#" + GRIS))
        canvas.drawString(15 * mm, 9 * mm, f"Généré par {PRODUIT_COMPLET} {__version__} — {EDITEUR['copyright']}")
        canvas.drawRightString(195 * mm, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    ind = a["indicateurs"]
    el = [Paragraph(entreprise.get("nom") or "", corps), Paragraph("Dossier de rapprochement bancaire", h1),
          Paragraph(_titre_perimetre(a, du, au), petit), Spacer(1, 6)]
    if ind["nb_brouillons"]:
        el.append(Paragraph(f"<b>{ind['nb_brouillons']} période(s) non validée(s)</b> : chiffres provisoires.", petit))
    el += [Paragraph("Synthèse", h2), table([["Indicateur", "Montant"],
           ["Frais bancaires", f(ind["frais"])], ["Agios et intérêts débiteurs", f(ind["agios"])],
           ["Total charges bancaires", f(ind["charges_bancaires"])], ["Encaissements bancaires", f(ind["entrees"])],
           ["Décaissements bancaires", f(ind["sorties"])], ["Suspens ouverts", f(ind["suspens_montant"])],
           ["À identifier (4711)", f(ind["a_identifier"])]], [90 * mm, 50 * mm])]
    el += [Paragraph("Rapprochements", h2), table(
        [["Compte", "Période", "Statut", "Solde banque", "Solde compta", "Écart", "Pointage", "Suspens"]]
        + [[x["compte"][:22], f"{d(x['debut'])} → {d(x['fin'])}", x["statut"], f(x["solde_banque"]),
            fmt_montant(Decimal(str(x["solde_compta"] or 0)), 2), fmt_montant(Decimal(str(x["ecart"])), 2),
            pct(x["taux_pointage"]), str(x["nb_suspens"])] for x in a["periodes"]],
        [36 * mm, 37 * mm, 17 * mm, 21 * mm, 23 * mm, 12 * mm, 15 * mm, 13 * mm], droite_depuis=3)]
    if a["frais_mois"]:
        dessin = Drawing(180 * mm, 62 * mm)
        g = VerticalBarChart()
        g.x, g.y, g.width, g.height = 12 * mm, 10 * mm, 160 * mm, 45 * mm
        g.data = [[float(x[FRAIS]) for x in a["frais_mois"]], [float(x[AGIOS]) for x in a["frais_mois"]]]
        g.categoryAxis.categoryNames = [m_fr(x["mois"]).replace(" 20", " ") for x in a["frais_mois"]]
        g.categoryAxis.labels.fontSize = g.valueAxis.labels.fontSize = 7
        g.valueAxis.labelTextFormat = lambda v: f"{v / 1000:.0f} k" if v >= 1000 else f"{v:.0f}"
        g.valueAxis.valueMin = 0
        g.groupSpacing, g.barSpacing = 6, 1
        g.bars[0].fillColor, g.bars[1].fillColor = colors.HexColor("#2a78d6"), colors.HexColor("#eb6834")
        g.bars.strokeWidth = 0
        g.valueAxis.gridStrokeColor = colors.HexColor("#E2E6DD")
        g.valueAxis.visibleGrid = True
        dessin.add(g)
        texte = colors.HexColor("#" + GRIS)  # légende : pastille de couleur, texte neutre (lisibilité)
        for x0, nom, coul in ((12, FRAIS, "#2a78d6"), (55, AGIOS, "#eb6834")):
            dessin.add(Rect(x0 * mm, 57.6 * mm, 2.6 * mm, 2.6 * mm, fillColor=colors.HexColor(coul), strokeWidth=0))
            dessin.add(String((x0 + 4) * mm, 58 * mm, nom, fontSize=7.5, fillColor=texte))
        el += [Paragraph("Frais et agios bancaires par mois", h2), dessin, table(
            [["Mois", FRAIS, AGIOS, "Total"]]
            + [[m_fr(x["mois"]), f(x[FRAIS]), f(x[AGIOS]), f(x[FRAIS] + x[AGIOS])] for x in a["frais_mois"]]
            + [["Total", f(ind["frais"]), f(ind["agios"]), f(ind["charges_bancaires"])]],
            [30 * mm, 40 * mm, 50 * mm, 40 * mm], totaux=True)]
    if a["flux_mois"]:
        el += [Paragraph("Encaissements et décaissements bancaires par mois", h2), table(
            [["Mois", "Encaissements", "Décaissements", "Solde des flux"]]
            + [[m_fr(x["mois"]), f(x["entrees"]), f(x["sorties"]), f(x["entrees"] - x["sorties"])] for x in a["flux_mois"]],
            [30 * mm, 45 * mm, 45 * mm, 45 * mm])]
    el.append(Paragraph("Suspens ouverts en fin de période", h2))
    el.append(table([["Compte", "Côté", "Date", "Libellé", "Montant", "Ancienneté"]]
                    + [[x["compte"][:20], x["cote"], d(x["date"]), x["libelle"][:44], f(x["montant"]),
                        f"{x['anciennete']} j" if x["anciennete"] is not None else ""] for x in a["suspens"]],
                    [30 * mm, 22 * mm, 18 * mm, 70 * mm, 24 * mm, 18 * mm], droite_depuis=4) if a["suspens"]
              else Paragraph("Aucun suspens ouvert.", corps))
    el += [Spacer(1, 8), Paragraph("Périmètre : comptes de banque rapprochés dans Easy Rappro. Les frais retenus à "
                                   "l'intérieur d'un virement sont comptés dans les frais, pas une seconde fois dans "
                                   "les décaissements. Ce dossier n'est pas une analyse financière de l'entreprise.",
                                   petit)]
    SimpleDocTemplate(str(chemin), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                      bottomMargin=18 * mm, title="Dossier de rapprochement").build(el, onFirstPage=pied,
                                                                                    onLaterPages=pied)
    return chemin
