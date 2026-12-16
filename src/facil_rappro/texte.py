"""Normalisation de texte, lecture des montants et des dates (formats FR, OCR tolérant)."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str) -> str:
    """Minuscules, sans accents, espaces simplifiés."""
    return re.sub(r"\s+", " ", sans_accents(s or "").lower()).strip()


def compact(s: str) -> str:
    """Forme compacte pour comparer des libellés OCR (espaces souvent perdus)."""
    return re.sub(r"[^a-z0-9]", "", norm(s))


# ── Montants ────────────────────────────────────────────────────────────────
_MONTANT = re.compile(r"^[-−(]?\d[\d .,  ']*\d?[)]?$|^\d$")


def ressemble_montant(s: str) -> bool:
    t = s.strip().replace(" ", " ").replace(" ", " ")
    if not t or not _MONTANT.match(t):
        return False
    chiffres = re.sub(r"\D", "", t)
    # Une date (12/10/2026) ou un n° de compte long ne sont pas des montants.
    return 0 < len(chiffres) <= 15


def lire_montant(s: str | None) -> Decimal | None:
    """Lit « 3.418.275 », « 3 418 274,61 », « 57.318204 » (point perdu à l'OCR), « (1 200) »…"""
    if s is None:
        return None
    if isinstance(s, (int, float, Decimal)):
        return Decimal(str(s))
    t = str(s).strip().replace(" ", " ").replace(" ", " ").replace("−", "-")
    if not t or t in {"-", "—"}:
        return None
    negatif = t.startswith("-") or (t.startswith("(") and t.endswith(")")) or t.endswith("-")
    t = re.sub(r"[^\d.,]", "", t)
    if not t:
        return None
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        mil = "." if dec == "," else ","
        t = t.replace(mil, "").replace(dec, ".")
    elif "," in t or "." in t:
        sep = "," if "," in t else "."
        parties = t.split(sep)
        fin = parties[-1]
        if len(parties) == 2 and len(fin) in (1, 2):
            t = parties[0] + "." + fin  # séparateur décimal
        elif len(fin) == 2 and sep == "," and len(parties) > 2:
            t = "".join(parties[:-1]) + "." + fin
        else:
            t = "".join(parties)  # séparateurs de milliers (y compris groupes fusionnés par l'OCR)
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None
    return -v if negatif else v


# ── Dates ───────────────────────────────────────────────────────────────────
_DATE = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")
_DATE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_MOIS = {
    "janv": 1, "jan": 1, "fevr": 2, "fev": 2, "feb": 2, "mars": 3, "mar": 3, "avr": 4, "apr": 4, "mai": 5,
    "may": 5, "juin": 6, "jun": 6, "juil": 7, "jul": 7, "aout": 8, "aug": 8, "sept": 9, "sep": 9,
    "oct": 10, "nov": 11, "dec": 12,
}


def _annee(a: str) -> int:
    n = int(a)
    return n + 2000 if n < 100 else n


_DATE_OCR = (re.compile(r"^(\d{2})[1lI|](\d{2})[/.\-](\d{4})$"), re.compile(r"^(\d{2})[/.\-](\d{2})[1lI|](\d{4})$"),
             # « 00703/2026 » ou « 0703/2026 » : première barre oblique perdue (lue « 0 » ou absente).
             re.compile(r"^0?(\d{2})(\d{2})[/.\-](\d{4})$"))


def reparer_date_ocr(s: str) -> str:
    """« 07109/2026 » → « 07/09/2026 » : barre oblique lue « 1 » par l'OCR. Inchangé si ce n'est pas le cas."""
    t = s.strip()
    if lire_date(t):
        return s
    for motif in _DATE_OCR:
        m = motif.match(t)
        if m:
            candidat = f"{m[1]}/{m[2]}/{m[3]}"
            if lire_date(candidat):
                return candidat
    return s


def lire_date(s: str | date | None) -> date | None:
    if s is None:
        return None
    if isinstance(s, date):
        return s
    t = str(s).strip()
    m = _DATE_ISO.search(t)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    m = _DATE.search(t)
    if m:
        try:
            return date(_annee(m[3]), int(m[2]), int(m[1]))
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})[ -]([a-zA-Zéû]{3,5})\.?[ -](\d{2,4})", t)
    if m:
        mois = _MOIS.get(norm(m[2])[:4]) or _MOIS.get(norm(m[2])[:3])
        if mois:
            try:
                return date(_annee(m[3]), mois, int(m[1]))
            except ValueError:
                return None
    return None


def dates_dans(s: str) -> list[date]:
    out = []
    for m in _DATE.finditer(s or ""):
        try:
            out.append(date(_annee(m[3]), int(m[2]), int(m[1])))
        except ValueError:
            continue  # date impossible (ex. 31/02) : ignorée
    return out


def commence_par_date(s: str) -> tuple[date | None, str]:
    """« 12/09/26BQ BQ-26-09-004 » → (date, « BQ BQ-26-09-004 »)."""
    m = re.match(r"^\s*(\d{1,2}[/.\-]\d{1,2}[/.\-](?:\d{4}|\d{2}))(?!\d)\s*(.*)$", s or "")
    if not m:
        return None, s
    return lire_date(m[1]), m[2]


def fmt_montant(v: Decimal | float | int | None, decimales: int = 0) -> str:
    if v is None:
        return ""
    v = Decimal(str(v))
    if decimales == 0 and v != v.to_integral_value():
        decimales = 2  # ne jamais masquer des centimes présents dans les données
    q = v.quantize(Decimal(1).scaleb(-decimales))  # 0, 2 ou 3 décimales selon la devise
    signe = "-" if q < 0 else ""
    ent, _, dec = f"{abs(q):f}".partition(".")
    groupes = []
    while ent:
        groupes.insert(0, ent[-3:])
        ent = ent[:-3]
    out = signe + "\u00a0".join(groupes or ["0"])
    return out + ("," + dec if decimales and dec else "")


def fmt_date(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else ""
