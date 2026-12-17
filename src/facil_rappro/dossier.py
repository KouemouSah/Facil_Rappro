"""Dossier de rapprochement bancaire (PDF) : charte documents-pro (thème Facil), mise en page du modèle Studio Facil.

- Couverture : logo du logiciel en haut à droite (signature), surtitre, titre en deux couleurs, sous-titre, filet,
  bloc entreprise utilisatrice | périmètre, bandeau en dégradé vert nuit.
- Pages intérieures : en-tête (icône du logiciel, titre du document, section à droite), pied (coordonnées de
  l'entreprise utilisatrice si elle en a saisi, sinon aucune ; pagination « n / N » en vert).
- Orientation automatique, section par section : portrait pour le texte, paysage quand le contenu a besoin de
  largeur (tableaux de plus de 7 colonnes, graphiques de plus de 6 mois).
- Chaque figure : titre numéroté, légende (pastille + texte neutre), « comment lire », source, commentaire.
Polices Poppins (titres) et Inter (texte), licence OFL, embarquées : rendu identique hors ligne.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from . import PRODUIT_COMPLET, __version__

# ── Charte (thème Facil de documents-pro) ───────────────────────────────────
ACCENT, ACCENT_TEXTE, ENCRE, TEXTE, GRIS = "#468C00", "#326E00", "#141414", "#33372F", "#5E645A"
FILET, FOND, FOND_GRIS, NUIT, DEGRADE = "#D9DDD4", "#EEF5E4", "#F4F6F2", "#1B4A1F", ("#0E3416", "#105C2C")
SERIE_1, SERIE_2 = "#2a78d6", "#eb6834"  # palette validée (daltonisme, contraste) pour les graphiques
ALERTE = "#B54708"
REMPLACEMENTS = {" ": " ", "→": "au", "≈": "env.", "≥": ">=", "≤": "<="}  # glyphes absents des polices


def _t(s) -> str:
    """Texte sûr pour les polices embarquées et pour le balisage des paragraphes."""
    s = "" if s is None else str(s)
    for a, b in REMPLACEMENTS.items():
        s = s.replace(a, b)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _montant(v, dec: int = 0) -> str:
    """Montant au format français ; les centimes ne s'affichent que s'il y en a."""
    from .texte import fmt_montant

    d = Decimal(str(v or 0))
    return _t(fmt_montant(d, dec if d != d.to_integral_value() else 0))


def _mois(m: str, court: bool = False) -> str:
    noms = (["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
            if court else ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                           "octobre", "novembre", "décembre"])
    return f"{noms[int(m[5:7]) - 1]} {m[2:4] if court else m[:4]}" if m else ""


def _date(v) -> str:
    return date.fromisoformat(v).strftime("%d/%m/%Y") if v else ""


def _polices(dossier: Path) -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for nom in ("Poppins-Bold", "Poppins-SemiBold", "Inter-Regular", "Inter-SemiBold", "Inter-Bold"):
        if nom not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(nom, str(dossier / f"{nom}.ttf")))
    pdfmetrics.registerFontFamily("Inter", normal="Inter-Regular", bold="Inter-Bold", italic="Inter-Regular",
                                  boldItalic="Inter-Bold")


def coordonnees(ent: dict) -> str:
    """Contacts de l'entreprise utilisatrice, seulement ceux qu'elle a saisis (rien sinon)."""
    adresse = ", ".join(x for x in (ent.get("adresse"), ent.get("ville"), ent.get("pays")) if x)
    morceaux = [adresse, ent.get("telephone"), ent.get("email"),
                f"RCCM / NIF {ent['identifiant']}" if ent.get("identifiant") else ""]
    return " | ".join(x for x in morceaux if x)


def generer(a: dict, entreprise: dict, chemin: Path, ressources: Path, du: date | None = None,
            au: date | None = None) -> Path:
    from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import (
        BaseDocTemplate,
        CondPageBreak,
        Frame,
        KeepTogether,
        NextPageTemplate,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )

    _polices(ressources)
    C = colors.HexColor
    ent = entreprise or {}
    ind = a["indicateurs"]
    nb_mois = len(a["mois"])

    # ── Styles ──
    def style(nom, **k):
        base = {"fontName": "Inter-Regular", "fontSize": 9, "leading": 13, "textColor": C(TEXTE)}
        return ParagraphStyle(nom, **{**base, **k})

    corps = style("corps")
    corps_j = style("corps_j", alignment=4)
    chapeau = style("chapeau", fontName="Inter-SemiBold", fontSize=10.5, leading=15, textColor=C(ENCRE), spaceAfter=6)
    petit = style("petit", fontSize=7.5, leading=10, textColor=C(GRIS))
    surtitre = style("surtitre", fontName="Inter-SemiBold", fontSize=7, leading=9, textColor=C(ACCENT_TEXTE))
    h1 = style("h1", fontName="Poppins-Bold", fontSize=20, leading=25, textColor=C(ENCRE), spaceAfter=2)
    h2 = style("h2", fontName="Poppins-SemiBold", fontSize=12, leading=16, textColor=C(ACCENT_TEXTE), spaceBefore=10,
               spaceAfter=5)
    cell = style("cell", fontSize=8, leading=10.5)
    cell_g = style("cell_g", fontName="Inter-SemiBold", fontSize=8, leading=10.5, textColor=C(ENCRE))
    cell_d = style("cell_d", fontSize=8, leading=10.5, alignment=2)
    tete = style("tete", fontName="Inter-SemiBold", fontSize=6.5, leading=8.5, textColor=C(GRIS))
    tete_d = style("tete_d", fontName="Inter-SemiBold", fontSize=6.5, leading=8.5, textColor=C(GRIS), alignment=2)

    def espace(s: str) -> str:  # surtitres espacés comme dans le modèle (lettres espacées, mots bien séparés)
        return "\u00a0\u00a0\u00a0".join("\u00a0".join(mot) for mot in s.upper().split())  # espaces insécables

    def P(txt, st=corps):
        return Paragraph(txt, st)

    # ── Composants ──
    def titre_section(numero: str, rubrique: str, titre: str, accent: str = "") -> list:
        t = _t(titre) + (f' <font color="{ACCENT}">{_t(accent)}</font>' if accent else "")
        bloc = [P(_t(espace(f"{numero} · {rubrique}" if numero else rubrique)), surtitre), Spacer(1, 2), P(t, h1)]
        return [KeepTogether(bloc + [Filet()])]

    class Filet(Spacer):
        """Filet vert sous le titre de section (largeur du cadre)."""

        def __init__(self):
            super().__init__(1, 6)

        def draw(self):
            self.canv.setStrokeColor(C(ACCENT))
            self.canv.setLineWidth(1.4)
            self.canv.line(0, 3, self._largeur, 3)

        def wrap(self, aw, ah):
            self._largeur = aw
            return aw, 8

    def tableau(entetes: list[str], rangs: list[list], largeurs: list[float], droite: set[int] = frozenset(),
                total: bool = False, gras_col0: bool = True) -> Table:
        data = [[P(_t(h.upper()), tete_d if i in droite else tete) for i, h in enumerate(entetes)]]
        for r in rangs:
            data.append([v if not isinstance(v, str) else P(_t(v), cell_d if i in droite else
                                                            (cell_g if i == 0 and gras_col0 else cell))
                         for i, v in enumerate(r)])
        t = Table(data, colWidths=largeurs, repeatRows=1, hAlign="LEFT")
        st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, C(ENCRE)),
              ("LINEBELOW", (0, 1), (-1, -1), 0.3, C(FILET)), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
              ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 4),
              ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        if total:
            st += [("LINEABOVE", (0, -1), (-1, -1), 0.8, C(ENCRE)), ("BACKGROUND", (0, -1), (-1, -1), C(FOND_GRIS))]
        t.setStyle(TableStyle(st))
        return t

    def encadre(titre: str, texte: str, couleur: str = ACCENT) -> Table:
        t = Table([[P(f"<b>{_t(titre)}</b> {_t(texte)}", corps)]], colWidths=["100%"])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(FOND)), ("LINEBEFORE", (0, 0), (0, -1), 3, C(couleur)),
                               ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        return t

    def cartes(items: list[tuple[str, str, str]], largeur: float) -> Table:
        """Chiffres clés : grand nombre vert, libellé, précision ; filet vert en tête de carte (comme le modèle)."""
        cells = [[P(f'<font name="Poppins-Bold" size="17" color="{ACCENT}">{_t(v)}</font>', style("v", leading=21)),
                  P(_t(lib), style("l", fontName="Inter-SemiBold", fontSize=8.5, leading=11, textColor=C(ENCRE))),
                  P(_t(sous), petit)] for v, lib, sous in items]
        w = (largeur - 4 * (len(items) - 1)) / len(items)
        t = Table([cells], colWidths=[w] * len(items))
        st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), C(FOND_GRIS)),
              ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
              ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]
        for i in range(len(items)):
            st.append(("LINEABOVE", (i, 0), (i, 0), 2.2, C(ACCENT)))
        t.setStyle(TableStyle(st))
        return t

    numero_figure = [0]

    def figure(dessin, titre: str, legende: list[tuple[str, str]], lire: str, source: str, commentaire: str) -> list:
        numero_figure[0] += 1
        leg = Drawing(dessin.width, 12)
        x = 0
        for nom, coul in legende:
            leg.add(Rect(x, 2.5, 7, 7, fillColor=C(coul), strokeWidth=0, rx=1.5, ry=1.5))
            leg.add(String(x + 11, 3, nom, fontName="Inter-Regular", fontSize=7.5, fillColor=C(GRIS)))
            x += 11 + len(nom) * 3.9 + 18
        return [KeepTogether([P(_t(titre), h2), leg, dessin,
                              P(f"<b>Figure {numero_figure[0]}</b> · {_t(titre)}. Source : {_t(source)}.", petit),
                              Spacer(1, 3), P(f"<b>Comment lire.</b> {_t(lire)}", petit)]),
                Spacer(1, 4), P(_t(commentaire), corps_j)]

    def _pas(m: float) -> float:
        import math

        p = 10 ** math.floor(math.log10(m)) if m > 0 else 1
        return next(k * p for k in (1, 2, 2.5, 5, 10) if m / (k * p) <= 4)

    def _court(v: float) -> str:
        a_ = abs(v)
        return f"{v / 1e6:.0f} M".replace(".", ",") if a_ >= 1e6 else f"{v / 1e3:.0f} k" if a_ >= 1e4 else f"{v:.0f}"

    def colonnes(mois: list[str], series: list[tuple[str, str, list[float]]], mode: str, largeur: float,
                 hauteur: float = 62 * mm) -> Drawing:
        """Colonnes empilées (mode « empile ») ou de part et d'autre de la ligne de base (« miroir »)."""
        d = Drawing(largeur, hauteur)
        g, b, h = 34, 16, 6
        zone_l, zone_h = largeur - g - 4, hauteur - b - h
        n = max(1, len(mois))
        bande = zone_l / n
        ep = min(16, bande * 0.55)
        haut = [sum(max(0, s[2][i]) for s in (series if mode == "empile" else series[:1])) for i in range(n)]
        bas = [max(0, series[1][2][i]) if mode == "miroir" else 0 for i in range(n)]
        tick = _pas(max(max(haut + [1]), max(bas + [0])))
        y_haut = -(-max(haut + [1]) // tick) * tick
        y_bas = (-(-max(bas + [0]) // tick) * tick) if mode == "miroir" else 0
        base = b + zone_h * (y_bas / (y_haut + y_bas))
        y = lambda v: base + v / (y_haut + y_bas) * zone_h  # noqa: E731
        v = -y_bas
        while v <= y_haut + 1e-9:
            d.add(Line(g, y(v), largeur - 4, y(v), strokeColor=C(FILET), strokeWidth=0.6 if v else 0.9))
            d.add(String(g - 4, y(v) - 2.5, _court(abs(v)), fontName="Inter-Regular", fontSize=6.5,
                         fillColor=C(GRIS), textAnchor="end"))
            v += tick
        for i, m in enumerate(mois):
            x = g + i * bande + (bande - ep) / 2
            cumul = 0.0
            for _nom, coul, vals in (series if mode == "empile" else series[:1]):
                val = max(0, vals[i])
                if val:
                    y0, y1 = y(cumul) + (1 if cumul else 0), y(cumul + val)
                    d.add(Rect(x, y0, ep, max(0.4, y1 - y0), fillColor=C(coul), strokeWidth=0))
                    cumul += val
            if mode == "miroir" and bas[i]:
                d.add(Rect(x, y(-bas[i]), ep, base - y(-bas[i]), fillColor=C(series[1][1]), strokeWidth=0))
            if n <= 14 or i % 2 == 0:
                d.add(String(g + i * bande + bande / 2, 4, _mois(m, court=True), fontName="Inter-Regular",
                             fontSize=6.5, fillColor=C(GRIS), textAnchor="middle"))
        return d

    def courbes(mois: list[str], series: list[tuple[str, str, list[float]]], largeur: float,
                hauteur: float = 62 * mm) -> Drawing:
        d = Drawing(largeur, hauteur)
        g, b, h = 34, 16, 6
        zone_l, zone_h = largeur - g - 10, hauteur - b - h
        vals = [v for s in series for v in s[2] if v is not None]
        lo, hi = min(vals + [0]), max(vals + [1])
        tick = _pas(hi - lo)
        lo, hi = (lo // tick) * tick, -(-hi // tick) * tick
        y = lambda v: b + (v - lo) / ((hi - lo) or 1) * zone_h  # noqa: E731
        x = lambda i: g + (i + 0.5) * zone_l / max(1, len(mois))  # noqa: E731
        v = lo
        while v <= hi + 1e-9:
            d.add(Line(g, y(v), largeur - 10, y(v), strokeColor=C(FILET), strokeWidth=0.6))
            d.add(String(g - 4, y(v) - 2.5, _court(v), fontName="Inter-Regular", fontSize=6.5, fillColor=C(GRIS),
                         textAnchor="end"))
            v += tick
        # Dernière série dessinée en premier, plus épaisse : deux courbes confondues restent toutes deux visibles.
        for k, (_nom, coul, valeurs) in reversed(list(enumerate(series))):
            pts = [(x(i), y(v_)) for i, v_ in enumerate(valeurs) if v_ is not None]
            epais = 1.4 + 2.2 * k
            if len(pts) > 1:
                d.add(PolyLine([c for p in pts for c in p], strokeColor=C(coul), strokeWidth=epais))
            for px, py in pts:
                d.add(Circle(px, py, 1.6 + 1.6 * k, fillColor=C(coul), strokeColor=colors.white, strokeWidth=0.8))
        for i, m in enumerate(mois):
            if len(mois) <= 14 or i % 2 == 0:
                d.add(String(x(i), 4, _mois(m, court=True), fontName="Inter-Regular", fontSize=6.5,
                             fillColor=C(GRIS), textAnchor="middle"))
        return d

    # ── Mise en page : couverture, portrait, paysage ──
    portrait, paysage = A4, landscape(A4)
    marges = 18 * mm
    rubrique_courante = ["Synthèse"]
    perimetre_comptes = ", ".join(sorted({x["compte"] for x in a["periodes"]})) or "Aucun compte"
    debut = du.isoformat() if du else (min(x["debut"] for x in a["periodes"]) if a["periodes"] else "")
    fin = au.isoformat() if au else (max(x["fin"] for x in a["periodes"]) if a["periodes"] else "")
    periode = f"du {_date(debut)} au {_date(fin)}" if debut and fin else ""
    contacts = coordonnees(ent)

    def en_tete_pied(c, doc):
        w, h = c._pagesize
        c.saveState()
        icone = ressources / "icone-facil.png"
        if icone.exists():
            c.drawImage(str(icone), marges, h - 15 * mm, width=6.5 * mm, height=6.5 * mm, mask="auto")
        c.setFont("Inter-Bold", 8)
        c.setFillColor(C(ENCRE))
        c.drawString(marges + 9 * mm, h - 12.2 * mm, "Dossier de rapprochement")
        c.setFont("Inter-Regular", 8)
        c.setFillColor(C(GRIS))
        c.drawString(marges + 9 * mm + c.stringWidth("Dossier de rapprochement", "Inter-Bold", 8) + 4,
                     h - 12.2 * mm, "|  Document confidentiel")
        c.setFont("Inter-SemiBold", 6.5)
        c.drawRightString(w - marges, h - 12.2 * mm, espace(_t(rubrique_courante[0])).replace("&amp;", "&"))
        c.setStrokeColor(C(FILET))
        c.setLineWidth(0.6)
        c.line(marges, h - 17 * mm, w - marges, h - 17 * mm)
        c.line(marges, 14 * mm, w - marges, 14 * mm)
        c.setFont("Inter-Regular", 6.8)
        bas = " | ".join(x for x in (ent.get("nom") if contacts else "", contacts) if x)
        if bas:  # coordonnées de l'entreprise utilisatrice seulement si elle en a saisi
            c.drawString(marges, 9.5 * mm, bas.replace(" ", " ")[:160])
        c.restoreState()

    class Canevas(rl_canvas.Canvas):
        """Pagination « n / N » : le total n'est connu qu'à la fin."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for etat in self._pages:
                self.__dict__.update(etat)
                if self._pageNumber > 1:
                    w = self._pagesize[0]
                    self.setFont("Inter-Bold", 8)
                    self.setFillColor(C(ACCENT_TEXTE))
                    self.drawRightString(w - marges, 9.5 * mm, f"{self._pageNumber} / {total}")
                super().showPage()
            super().save()

    def couverture(c, doc):
        w, h = portrait
        c.saveState()
        filigrane = ressources / "icone-facil.png"
        if filigrane.exists():
            c.saveState()
            c.setFillAlpha(0.05)
            c.drawImage(str(filigrane), w - 120 * mm, 70 * mm, width=150 * mm, height=150 * mm, mask="auto")
            c.restoreState()
        logo = ressources / "logo-facil.png"
        if logo.exists():  # signature du logiciel
            c.drawImage(str(logo), w - marges - 48 * mm, h - 38 * mm, width=48 * mm, height=20 * mm,
                        preserveAspectRatio=True, mask="auto")
        y = h - 108 * mm
        c.setFont("Inter-SemiBold", 7)
        c.setFillColor(C(ACCENT_TEXTE))
        c.drawString(marges, y, espace("Dossier de rapprochement bancaire · " + ("provisoire" if ind["nb_brouillons"]
                                                                                 else "définitif")))
        c.setFont("Poppins-Bold", 26)
        c.setFillColor(C(ENCRE))
        c.drawString(marges, y - 13 * mm, (ent.get("nom") or "Rapprochements bancaires")[:34])
        c.setFillColor(C(ACCENT))
        c.drawString(marges, y - 24 * mm, "Banque et comptabilité")
        c.setFont("Inter-Regular", 10.5)
        c.setFillColor(C(GRIS))
        sous = f"Rapprochements, flux, charges bancaires et suspens {periode}."
        c.drawString(marges, y - 33 * mm, sous.replace(" ", " "))
        c.drawString(marges, y - 38.5 * mm, "Constats et recommandations d'un contrôle de trésorerie.")
        c.setStrokeColor(C(ACCENT))
        c.setLineWidth(2)
        c.line(marges, y - 47 * mm, marges + 22 * mm, y - 47 * mm)
        # Blocs entreprise | périmètre
        yb = y - 66 * mm
        c.setFont("Inter-SemiBold", 6)
        c.setFillColor(C(GRIS))
        c.drawString(marges, yb, espace("Entreprise"))
        c.setFont("Poppins-SemiBold", 11)
        c.setFillColor(C(ENCRE))
        c.drawString(marges, yb - 6 * mm, (ent.get("nom") or "Entreprise")[:40])
        c.setFont("Inter-Regular", 7.5)
        c.setFillColor(C(TEXTE))
        ligne = yb - 11 * mm
        for txt in (x for x in (", ".join(x for x in (ent.get("adresse"), ent.get("ville"), ent.get("pays")) if x),
                                " | ".join(x for x in (ent.get("telephone"), ent.get("email")) if x),
                                f"RCCM / NIF {ent['identifiant']}" if ent.get("identifiant") else "") if x):
            c.drawString(marges, ligne, txt[:70])
            ligne -= 4.2 * mm
        c.setFont("Inter-Bold", 7.5)
        c.setFillColor(C(ACCENT_TEXTE))
        c.drawString(marges, ligne - 1.5 * mm, datetime.now().strftime("%d/%m/%Y"))
        xm = w / 2 + 4 * mm
        c.setStrokeColor(C(FILET))
        c.setLineWidth(0.6)
        c.line(xm - 6 * mm, yb + 3 * mm, xm - 6 * mm, yb - 32 * mm)
        logo_client = ent.get("logo")
        if logo_client and Path(logo_client).exists():
            try:
                c.drawImage(str(logo_client), xm, yb + 1 * mm, width=36 * mm, height=11 * mm,
                            preserveAspectRatio=True, anchor="sw", mask="auto")
                yb -= 14 * mm
            except Exception:  # logo illisible : la couverture est produite sans
                pass
        c.setFont("Inter-SemiBold", 6)
        c.setFillColor(C(GRIS))
        c.drawString(xm, yb, espace("Périmètre"))
        c.setFont("Inter-Bold", 9)
        c.setFillColor(C(ENCRE))
        c.drawString(xm, yb - 6 * mm, perimetre_comptes[:48])
        c.setFont("Inter-Regular", 7.5)
        c.setFillColor(C(TEXTE))
        c.drawString(xm, yb - 11 * mm, periode.replace(" ", " "))
        c.drawString(xm, yb - 15.2 * mm, f"{ind['nb_periodes']} rapprochement(s)"
                     + (f", dont {ind['nb_brouillons']} non validé(s)" if ind["nb_brouillons"] else ", tous validés"))
        c.drawString(xm, yb - 19.4 * mm, "Document confidentiel")
        # Bandeau en dégradé vert nuit
        c.saveState()
        bandeau = c.beginPath()
        bandeau.rect(0, 0, w, 62 * mm)
        c.clipPath(bandeau, stroke=0, fill=0)
        c.linearGradient(0, 0, w, 62 * mm, (C(DEGRADE[0]), C(DEGRADE[1])), extend=True)
        c.restoreState()
        c.setFont("Inter-Regular", 7)
        c.setFillColor(colors.white)
        c.drawString(marges, 12 * mm, f"Établi avec {PRODUIT_COMPLET} {__version__}")
        blanc = ressources / "logo-facil-blanc.png"
        if blanc.exists():
            c.drawImage(str(blanc), w - marges - 30 * mm, 8 * mm, width=30 * mm, height=12 * mm,
                        preserveAspectRatio=True, mask="auto")
        c.restoreState()

    def rubrique(nom):
        """Fixe la rubrique affichée en en-tête des pages qui suivent."""

        class _R(Spacer):
            def __init__(self):
                super().__init__(0, 0)

            def draw(self):
                rubrique_courante[0] = nom

        return _R()

    doc = BaseDocTemplate(str(chemin), pagesize=portrait, title="Dossier de rapprochement bancaire",
                          author=ent.get("nom") or "", creator=f"{PRODUIT_COMPLET} {__version__}")
    cadre_p = Frame(marges, 20 * mm, portrait[0] - 2 * marges, portrait[1] - 42 * mm, id="p")
    cadre_l = Frame(marges, 20 * mm, paysage[0] - 2 * marges, paysage[1] - 42 * mm, id="l")
    doc.addPageTemplates([
        PageTemplate("couverture", [Frame(0, 0, *portrait, id="c")], onPage=couverture, pagesize=portrait),
        PageTemplate("portrait", [cadre_p], onPageEnd=en_tete_pied, pagesize=portrait),
        PageTemplate("paysage", [cadre_l], onPageEnd=en_tete_pied, pagesize=paysage),
    ])
    LP, LL = portrait[0] - 2 * marges, paysage[0] - 2 * marges
    el: list = [NextPageTemplate("portrait"), PageBreak()]
    orientation = ["portrait"]

    def section(sens: str, nom: str) -> list:
        """Nouvelle section : changement d'orientation (et donc de page) seulement si nécessaire."""
        out = [rubrique(nom)]
        if sens != orientation[0]:
            out = [NextPageTemplate(sens), PageBreak(), rubrique(nom)]
            orientation[0] = sens
        else:
            out = [CondPageBreak(90 * mm), rubrique(nom), Spacer(1, 6)]
        return out

    def largeur() -> float:
        return LL if orientation[0] == "paysage" else LP

    # Orientation décidée par le contenu : beaucoup de mois → graphiques et concordance en paysage.
    sens_series = "paysage" if nb_mois > 6 else "portrait"

    # ── Synthèse ──
    el += [rubrique("Synthèse")] + titre_section("", "Synthèse", "L'essentiel de la période,", "en un coup d'œil")
    statut = (f"{ind['nb_brouillons']} rapprochement(s) ne sont pas encore validés : les chiffres sont provisoires."
              if ind["nb_brouillons"] else "Tous les rapprochements sont validés.")
    el.append(P(_t(f"{perimetre_comptes} — {periode}. {ind['nb_periodes']} rapprochement(s) analysé(s). {statut}"),
                chapeau))
    decal = sum((abs(Decimal(str(c["montant"]))) for m in a["concordance"] for c in m["causes"]
                 if c["cle"] == "decalage"), Decimal(0)) / 2
    el.append(cartes([
        (_montant(ind["charges_bancaires"]), "Charges bancaires", f"frais {_montant(ind['frais'])} · agios "
                                                                  f"{_montant(ind['agios'])}"),
        (_montant(ind["ecart_max"], 2), "Écart final le plus élevé", "par rapprochement"),
        (str(ind["suspens_nb"]), "Suspens ouverts", f"{_montant(ind['suspens_montant'])} en fin de période"),
        (_montant(decal), "Décalages de période", "opérations comptabilisées un autre mois"),
    ], LP))
    el += [Spacer(1, 8), P("Constats et recommandations", h2)]
    niveaux = {"alerte": ("À traiter", ALERTE), "info": ("À suivre", ACCENT_TEXTE), "ok": ("Conforme", ACCENT_TEXTE)}
    rangs = []
    for c_ in a["constats"]:
        lib, coul = niveaux.get(c_["niveau"], ("", GRIS))
        rangs.append([P(f'<font color="{coul}"><b>{_t(lib)}</b></font><br/>{_t(c_["theme"])}', cell),
                      P(_t(c_["constat"]), cell), P(_t(c_["recommandation"]) or "—", cell)])
    el.append(tableau(["Point", "Constat", "Recommandation"], rangs, [32 * mm, 80 * mm, LP - 112 * mm]))
    el += [Spacer(1, 8), encadre("Périmètre.", "Ce dossier porte sur les comptes de banque tels que rapprochés dans "
                                 "Easy Rappro ; il ne remplace pas une analyse financière de l'entreprise (chiffre "
                                 "d'affaires, charges par nature, rentabilité). Méthode et glossaire en annexe.")]

    # ── I. Rapprochements ──
    el += section("portrait", "I · Rapprochements")
    el += titre_section("I", "Rapprochements", "Chaque période,", "rapprochée et justifiée")
    el.append(P(_t("Pour chaque rapprochement : soldes de clôture de la banque et de la comptabilité, écart final "
                   "après régularisations, taux de pointage (part des opérations rapprochées) et suspens restants."),
                corps_j))
    el.append(Spacer(1, 6))
    el.append(tableau(["Compte", "Période", "Statut", "Solde banque", "Solde comptable", "Écart", "Pointage", "Suspens"],
                      [[x["compte"], f"{_date(x['debut'])} au {_date(x['fin'])}", x["statut"],
                        _montant(x["solde_banque"]), _montant(x["solde_compta"], 2), _montant(x["ecart"], 2),
                        f"{Decimal(str(x['taux_pointage'])):.1f} %".replace(".", ","), str(x["nb_suspens"])]
                       for x in a["periodes"]],
                      [34 * mm, 32 * mm, 16 * mm, 21 * mm, 24 * mm, 14 * mm, 17 * mm, 16 * mm], droite={3, 4, 5, 6, 7}))
    ecart_txt = ("Tous les écarts finaux sont des arrondis (centimes tenus en comptabilité dans une devise sans "
                 "décimales)." if Decimal(str(ind["ecart_max"])) < 1 else
                 f"L'écart le plus élevé atteint {_montant(ind['ecart_max'], 2)} : il doit être justifié avant validation.")
    el += [Spacer(1, 6), P(_t(ecart_txt), corps_j)]

    # ── II. Suspens ──
    el += section("portrait", "II · Suspens")
    el += titre_section("II", "Suspens", "Ce qui reste ouvert", "en fin de période")
    if a["suspens"]:
        el.append(tableau(["Ancienneté", "Nombre", "Montant"],
                          [[t["tranche"], str(t["nombre"]), _montant(t["montant"])] for t in a["anciennete"]],
                          [60 * mm, 30 * mm, 40 * mm], droite={1, 2}))
        el += [Spacer(1, 6), tableau(["Compte", "Côté", "Date", "Libellé", "Montant", "Ancienneté"],
                                     [[x["compte"], x["cote"], _date(x["date"]), x["libelle"], _montant(x["montant"]),
                                       f"{x['anciennete']} j" if x["anciennete"] is not None else ""]
                                      for x in a["suspens"]],
                                     [32 * mm, 22 * mm, 18 * mm, LP - 122 * mm, 28 * mm, 22 * mm], droite={4, 5})]
    else:
        el.append(encadre("Aucun suspens.", "Chaque opération de la période est rapprochée ou comptabilisée : rien "
                                            "n'est reporté sur la période suivante."))

    # ── III. Flux ──
    el += section(sens_series, "III · Flux")
    el += titre_section("III", "Flux", "Banque et comptabilité :", "les mouvements se répondent-ils ?")
    el.append(P(_t("Un rapprochement juste en fin de période peut cacher des décalages en cours de période. Cette "
                   "section confronte, mois par mois, les mouvements du relevé bancaire à ceux du compte de banque "
                   "en comptabilité, et explique chaque écart par sa cause."), corps_j))
    W = largeur()
    mois = [x["mois"] for x in a["flux_mois"]]
    if mois:
        el += figure(
            colonnes(mois, [("Encaissements", SERIE_1, [float(x["entrees"]) for x in a["flux_mois"]]),
                            ("Décaissements", SERIE_2, [float(x["sorties"]) for x in a["flux_mois"]])], "miroir", W),
            "Encaissements et décaissements bancaires par mois",
            [("Encaissements", SERIE_1), ("Décaissements", SERIE_2)],
            "chaque colonne est un mois ; les encaissements montent au-dessus de la ligne de base, les décaissements "
            "descendent en dessous. Les frais retenus à l'intérieur d'un virement ne sont pas comptés une seconde fois.",
            "relevés bancaires rapprochés",
            f"Sur la période : {_montant(ind['entrees'])} encaissés et {_montant(ind['sorties'])} décaissés en banque.")
    if a["soldes_mois"]:
        sm = a["soldes_mois"]
        el += figure(
            courbes([x["mois"] for x in sm], [
                ("Solde bancaire", SERIE_1, [float(x["banque"]) if x["banque"] is not None else None for x in sm]),
                ("Solde comptable", SERIE_2, [float(x["compta"]) if x["compta"] is not None else None for x in sm])], W),
            "Soldes de fin de mois : banque et comptabilité",
            [("Solde bancaire", SERIE_1), ("Solde comptable", SERIE_2)],
            "les deux courbes devraient se superposer ; l'espace qui les sépare, un mois donné, correspond aux "
            "opérations pas encore passées d'un côté ou de l'autre (suspens, décalages, frais non comptabilisés).",
            "relevés bancaires et extraits du compte de banque",
            "Quand les courbes se rejoignent en fin de période, le rapprochement est équilibré ; un écart persistant "
            "pendant plusieurs mois révèle une comptabilisation tardive.")
    conc = a["concordance"]
    if conc:
        el += [CondPageBreak(60 * mm), P("Concordance mensuelle des mouvements", h2)]
        largeurs = ([24 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm, 24 * mm] if orientation[0] == "portrait"
                    else [28 * mm, 32 * mm, 32 * mm, 32 * mm, 32 * mm, 28 * mm])
        largeurs.append(W - sum(largeurs))
        rangs = []
        for m in conc:
            principale = m["causes"][0]["libelle"].split(" (")[0] if m["causes"] else "—"
            rangs.append([_mois(m["mois"]), _montant(m["banque_entrees"]), _montant(m["compta_entrees"]),
                          _montant(m["banque_sorties"]), _montant(m["compta_sorties"]), _montant(m["ecart"], 2),
                          principale if abs(Decimal(str(m["ecart"]))) >= 1 else "—"])
        el.append(tableau(["Mois", "Entrées banque", "Entrées compta", "Sorties banque", "Sorties compta",
                           "Écart net", "Cause principale"], rangs, largeurs, droite={1, 2, 3, 4, 5}))
        el.append(P(_t("Écart net = (entrées − sorties en banque) − (entrées − sorties en comptabilité), pour le mois. "
                       "Un écart d'un mois compensé le mois suivant est un décalage de période."), petit))
        details = [[_mois(m["mois"]), c["libelle"], _montant(c["montant"], 2), " ; ".join(c["exemples"])]
                   for m in conc for c in m["causes"] if abs(Decimal(str(c["montant"]))) >= 1]
        if details:
            el += [Spacer(1, 6), P("D'où viennent les écarts du mois", h2),
                   P(_t("Décomposition exacte : la somme des causes d'un mois est égale à son écart net. Les exemples "
                        "citent le code de lettrage de l'ensemble concerné."), petit), Spacer(1, 3),
                   tableau(["Mois", "Cause", "Montant", "Exemples"], details,
                           [24 * mm, 62 * mm, 24 * mm, W - 110 * mm], droite={2})]

    # ── IV. Charges bancaires ──
    el += section(sens_series, "IV · Charges bancaires")
    el += titre_section("IV", "Charges bancaires", "Ce que coûte la banque,", "mois par mois")
    W = largeur()
    if a["frais_mois"]:
        el += figure(
            colonnes([x["mois"] for x in a["frais_mois"]], [
                ("Frais bancaires", SERIE_1, [float(x["Frais bancaires"]) for x in a["frais_mois"]]),
                ("Agios et intérêts débiteurs", SERIE_2,
                 [float(x["Agios et intérêts débiteurs"]) for x in a["frais_mois"]])], "empile", W),
            "Frais et agios bancaires par mois",
            [("Frais bancaires", SERIE_1), ("Agios et intérêts débiteurs", SERIE_2)],
            "chaque colonne est le coût bancaire du mois : frais et commissions en bas, agios et intérêts débiteurs "
            "au-dessus. Les frais retenus à l'intérieur d'un virement sont inclus au mois du virement.",
            "relevés bancaires rapprochés",
            next((c["constat"] for c in a["constats"] if c["theme"] == "Charges bancaires"), ""))
        rangs = [[_mois(x["mois"]), _montant(x["Frais bancaires"]), _montant(x["Agios et intérêts débiteurs"]),
                  _montant(x["Frais bancaires"] + x["Agios et intérêts débiteurs"])] for x in a["frais_mois"]]
        rangs.append(["Total", _montant(ind["frais"]), _montant(ind["agios"]), _montant(ind["charges_bancaires"])])
        el += [Spacer(1, 6), tableau(["Mois", "Frais bancaires", "Agios et intérêts", "Total"], rangs,
                                     [40 * mm, 40 * mm, 40 * mm, 40 * mm], droite={1, 2, 3}, total=True)]
        reco = next((c for c in a["constats"] if c["theme"] == "Comptabilisation des frais"), None)
        if reco:
            el += [Spacer(1, 8), encadre("Point de vigilance.", reco["constat"] + " " + reco["recommandation"], ALERTE)]
    else:
        el.append(P("Aucun frais bancaire sur la période.", corps))

    # ── V. Délais et opérations significatives ──
    el += section("portrait", "V · Délais et opérations")
    el += titre_section("V", "Délais et opérations", "Le temps de la banque", "et les montants qui comptent")
    W = largeur()
    if a["delais"]:
        el.append(P("Délais de dénouement", h2))
        el.append(P(_t("Nombre de jours entre l'écriture comptable et son passage en banque, pour les opérations "
                       "rapprochées une à une. Négatif : la banque a précédé la comptabilité."), corps_j))
        el.append(tableau(["Sens", "Opérations", "Délai moyen (j)", "Délai médian (j)", "Écart extrême (j)"],
                          [[k, str(v["n"]), str(v["moyenne"]).replace(".", ","), str(v["mediane"]), str(v["max"])]
                           for k, v in a["delais"].items()], [36 * mm, 30 * mm, 36 * mm, 36 * mm, W - 138 * mm],
                          droite={1, 2, 3, 4}))
        if a["delais_anormaux"]:
            el += [Spacer(1, 4), P("Opérations au délai supérieur à 10 jours", h2),
                   tableau(["Lettrage", "Libellé", "Comptabilisé", "En banque", "Jours", "Montant"],
                           [[x["lettrage"], x["libelle"], _date(x["date_compta"]), _date(x["date_banque"]),
                             str(x["jours"]), _montant(x["montant"])] for x in a["delais_anormaux"]],
                           [16 * mm, W - 102 * mm, 22 * mm, 22 * mm, 14 * mm, 28 * mm], droite={4, 5})]
    if a["operations_significatives"]:
        el += [P("Les dix opérations bancaires les plus importantes", h2),
               P(_t("À contrôler en priorité : leur pièce justificative et leur imputation."), corps_j), Spacer(1, 3),
               tableau(["Date", "Libellé", "Sens", "Traitement", "Lettrage", "Montant"],
                       [[_date(x["date"]), x["libelle"], x["sens"], x["traitement"], x["lettrage"] or "—",
                         _montant(x["montant"])] for x in a["operations_significatives"]],
                       [20 * mm, W - 108 * mm, 16 * mm, 26 * mm, 18 * mm, 28 * mm], droite={5}, gras_col0=False)]
    if a["natures"]:
        el += [P("Répartition par nature", h2),
               P(_t("Nature déduite du libellé bancaire (virement, chèque, prélèvement…) : indicative, les libellés "
                    "étant souvent abrégés."), petit), Spacer(1, 3),
               tableau(["Nature", "Opérations", "Encaissements", "Décaissements"],
                       [[x["nature"], str(x["nombre"]), _montant(x["entrees"]), _montant(x["sorties"])]
                        for x in a["natures"]], [50 * mm, 30 * mm, 45 * mm, 45 * mm], droite={1, 2, 3})]
        if Decimal(str(ind.get("frais_inclus") or 0)):
            el.append(P(_t(f"Les lignes « Frais et agios » du relevé totalisent moins que les charges bancaires de la "
                           f"section IV : les {_montant(ind['frais_inclus'])} de frais retenus à l'intérieur de "
                           "virements font partie du montant de ces virements."), petit))

    # ── Annexe ──
    el += section("portrait", "Annexe · Méthode")
    el += titre_section("", "Annexe", "Méthode,", "périmètre et glossaire")
    for titre, texte in (
        ("Source des données.", "Relevés bancaires et extraits du compte de banque (classe 52) déposés dans Easy "
         "Rappro, lus puis contrôlés par la continuité des soldes ; pointages, classements et écritures validés par "
         "l'utilisateur."),
        ("Convention de signe.", "Encaissement : entrée d'argent sur le compte bancaire (crédit du relevé, débit du "
         "compte 52) ; décaissement : sortie."),
        ("Périodes en double.", "Deux rapprochements qui couvrent les mêmes mois d'un même compte ne sont comptés "
         "qu'une fois : le validé, sinon le plus récent."),
        ("Frais retenus dans un virement.", "Quand la banque débite un virement d'un montant supérieur à l'écriture "
         "comptable, la différence est une charge bancaire : elle est comptée dans les frais, pas une seconde fois "
         "dans les décaissements."),
        ("Limites.", "Pas d'analyse par tiers (les libellés bancaires sont tronqués), ni de rentabilité ou de "
         "charges par nature (il faudrait la comptabilité complète). Une période n'est complète que si tous ses mois "
         "ont été rapprochés."),
    ):
        el += [P(f"<b>{_t(titre)}</b> {_t(texte)}", corps_j), Spacer(1, 4)]
    el += [P("Glossaire", h2), tableau(["Terme", "Définition"], [
        ["Rapprochement bancaire", "Comparaison du relevé de la banque et du compte de banque de la comptabilité, "
                                   "pour expliquer chaque différence à une date donnée."],
        ["Suspens", "Opération présente d'un seul côté à la date de clôture (chèque émis non encaissé, frais non "
                    "encore comptabilisés) ; elle doit se dénouer sur la période suivante."],
        ["Lettrage", "Code (AA, AB…) commun aux opérations bancaires et comptables rapprochées ensemble."],
        ["Décalage de période", "Opération comptabilisée un autre mois que son passage en banque : le total est juste, "
                                "mais les situations intermédiaires sont faussées."],
        ["Délai de dénouement", "Nombre de jours entre l'écriture comptable et le passage en banque."],
        ["Agios", "Intérêts et commissions facturés par la banque quand le compte est débiteur."],
        ["Écart d'arrondi", "Différence de centimes due à une comptabilité tenue avec des décimales dans une devise "
                            "qui n'en a pas (XAF)."],
    ], [45 * mm, LP - 45 * mm])]

    doc.build(el, canvasmaker=Canevas)
    return chemin
