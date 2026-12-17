"""Reconstruction d'un tableau à partir de mots positionnés (PDF texte ou OCR).

Étapes : redressement → regroupement en rangées → détection de l'en-tête → affectation aux colonnes
→ lignes d'opérations, puis réparation par la continuité du solde courant.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from statistics import median

from rapidfuzz import fuzz

from ..modeles import ZERO, Cote, Ligne, Releve
from ..texte import (
    commence_par_date,
    compact,
    dates_dans,
    lire_date,
    lire_montant,
    norm,
    reparer_date_ocr,
    ressemble_montant,
)


@dataclass
class Mot:
    texte: str
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float = 1.0

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def yc(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def h(self) -> float:
        return self.y1 - self.y0


# Colonnes reconnues : clé → motifs d'en-tête (texte normalisé, compacté).
COLONNES: list[tuple[str, re.Pattern]] = [
    ("solde_debit", re.compile(r"^soldedebit")),
    ("solde_credit", re.compile(r"^soldecredit")),
    ("date_valeur", re.compile(r"^(val|valeur|datevaleur|datedevaleur|dateval|dtvaleur|valuedate|valdate|valuedt)$")),
    ("date", re.compile(r"^(date|dateop|dateoperation|datedoperation|datecompta|datecomptable|dateope|dateecriture|"
                         r"datedecomptabilisation|transactiondate|bookingdate|bookdate|postingdate|postdate|txndate)$")),
    ("piece", re.compile(r"^(type|piece|numero|n[o°]?piece|typenumerodepiece|typenumero|numerodepiece|journal)")),
    ("reference", re.compile(r"^(ref|reference|references|refoperation|referenceoperation|transactionreference|"
                              r"refno|referenceno|chequeno|chequenumber|checkno)$")),
    ("lettrage", re.compile(r"^(lettre|lettrage|let)$")),
    ("libelle", re.compile(r"^(libelle|libelleoperation|libelles|designation|description|operation|operations|intitule|detail|"
                            r"narrative|narration|particulars|transactiondetails|memo|label|wording|motif|objet|"
                            r"naturedeloperation|communication)")),
    ("debit", re.compile(r"^(debit|debits|retrait|retraits|sortie|sorties|montantdebit|debitamount|withdrawal|"
                          r"withdrawals|paidout|moneyout|dr)$")),
    ("credit", re.compile(r"^(credit|credits|versement|versements|entree|entrees|montantcredit|creditamount|deposit|"
                           r"deposits|paidin|moneyin|cr)$")),
    ("solde", re.compile(r"^(solde|soldes|balance|soldeprogressif|soldecourant|runningbalance|ledgerbalance)$")),
    ("montant", re.compile(r"^(montant|amount|montantoperation|transactionamount|amt)$")),
]
NUMERIQUES = {"debit", "credit", "solde", "solde_debit", "solde_credit", "montant"}
TEXTES = {"libelle", "reference", "piece", "lettrage"}
RE_SOLDE = re.compile(r"(solde|report|ancien|nouveau)")
RE_TOTAL = re.compile(r"^(total|totaux|cumul)")
# Pied de page : « Page 1 sur 2 », « 1/2 »… — jamais une suite de libellé.
RE_PIED = re.compile(r"\bpage\s*\d+\s*(sur|/|de|of)\s*\d+|\bsede\s*social|\bsiege\s*social")
# En-têtes abîmés par un cachet ou l'OCR (« Gredit », « Debil ») : rapprochement approché des mots usuels.
_ENTETES_APPROCHES = {"date": "date", "libelle": "libelle", "debit": "debit", "credit": "credit", "solde": "solde",
                      "montant": "montant", "valeur": "date_valeur"}


def colonne_de(texte: str) -> str | None:
    c = compact(texte)
    for cle, motif in COLONNES:
        if motif.match(c):
            return cle
    if 4 <= len(c) <= 9:
        scores = sorted(((fuzz.ratio(c, mot), cle) for mot, cle in _ENTETES_APPROCHES.items()), reverse=True)
        if scores[0][0] >= 80 and scores[0][0] - scores[1][0] >= 10:
            return scores[0][1]
    return None


# ── Géométrie ───────────────────────────────────────────────────────────────
def redresser(mots: list[Mot], angle: float) -> list[Mot]:
    if abs(angle) < 1e-4:
        return mots
    co, si = math.cos(-angle), math.sin(-angle)
    out = []
    for m in mots:
        # Rotation des deux coins autour de l'origine (suffisant pour de petits angles).
        x0, y0 = m.x0 * co - m.y0 * si, m.x0 * si + m.y0 * co
        x1, y1 = m.x1 * co - m.y1 * si, m.x1 * si + m.y1 * co
        out.append(Mot(m.texte, x0, y0, x1, y1, m.conf))
    return out


def rangees(mots: list[Mot]) -> list[list[Mot]]:
    """Regroupe les mots par ligne visuelle (centre vertical proche)."""
    if not mots:
        return []
    hauteur = median([m.h for m in mots if m.h > 0] or [10])
    seuil = 0.5 * hauteur
    tries = sorted(mots, key=lambda m: m.yc)
    groupes: list[list[Mot]] = []
    centres: list[float] = []
    for m in tries:
        if groupes and abs(m.yc - centres[-1]) <= seuil:
            groupes[-1].append(m)
            centres[-1] = sum(x.yc for x in groupes[-1]) / len(groupes[-1])
        else:
            groupes.append([m])
            centres.append(m.yc)
    return [sorted(g, key=lambda m: m.x0) for g in groupes]


def eclater(m: Mot) -> list[Mot]:
    """Sépare une date collée à du texte (« 12/09/26BQ … », « REF8841 12/09/26 ») en deux mots."""
    fin = re.match(r"^(.*?\S)\s*(\d{2}[/.\-]\d{2}[/.\-](?:\d{4}|\d{2}))$", m.texte)
    if fin and not re.fullmatch(r"[\d\s/.\-]+", fin[1]):
        n = max(len(m.texte), 1)
        coupe = m.x0 + (m.x1 - m.x0) * len(fin[1]) / n
        return [Mot(fin[1], m.x0, m.y0, coupe, m.y1, m.conf), Mot(fin[2], coupe, m.y0, m.x1, m.y1, m.conf)]
    d, reste = commence_par_date(m.texte)
    if d is None or not reste.strip():
        return [m]
    n = max(len(m.texte), 1)
    coupe = m.x0 + (m.x1 - m.x0) * (len(m.texte) - len(reste)) / n
    return [Mot(m.texte[: len(m.texte) - len(reste)].strip(), m.x0, m.y0, coupe, m.y1, m.conf),
            Mot(reste.strip(), coupe, m.y0, m.x1, m.y1, m.conf)]


# ── En-tête ─────────────────────────────────────────────────────────────────
@dataclass
class EnTete:
    y: float
    colonnes: dict[str, tuple[float, float]] = field(default_factory=dict)  # clé → (x0, x1)

    def centre(self, cle: str) -> float:
        a, b = self.colonnes[cle]
        return (a + b) / 2


def detecter_entete(lignes: list[list[Mot]]) -> EnTete | None:
    meilleur: tuple[int, EnTete] | None = None
    for i, rangee in enumerate(lignes):
        cols: dict[str, tuple[float, float]] = {}
        mots = rangee
        # On tente aussi les paires de mots (« Solde débiteur », « Libellé Opération »).
        j = 0
        while j < len(mots):
            m = mots[j]
            seul = colonne_de(m.texte)
            cle2 = colonne_de(m.texte + mots[j + 1].texte) if j + 1 < len(mots) and seul in (None, "solde") else None
            if cle2 in ("solde_debit", "solde_credit", "libelle", "date_valeur", "piece") and cle2 not in cols:
                cols[cle2] = (m.x0, mots[j + 1].x1)
                j += 2
                continue
            cle = colonne_de(m.texte)
            if cle and cle not in cols:
                cols[cle] = (m.x0, m.x1)
            j += 1
        # Une seconde ligne d'en-tête (« débiteur » sous « Solde ») est fréquente.
        if "solde" in cols and i + 1 < len(lignes):
            for m in lignes[i + 1]:
                c = compact(m.texte)
                if c.startswith("debit") and "solde_debit" not in cols:
                    cols["solde_debit"] = (m.x0, m.x1)
                elif c.startswith("credit") and "solde_credit" not in cols:
                    cols["solde_credit"] = (m.x0, m.x1)
        score = len(cols)
        a_montant = bool(NUMERIQUES & cols.keys())
        if score >= 3 and a_montant and "date" in cols and (meilleur is None or score > meilleur[0]):
            meilleur = (score, EnTete(y=median([m.yc for m in rangee]), colonnes=cols))
    if meilleur and {"solde_debit", "solde_credit"} & meilleur[1].colonnes.keys():
        meilleur[1].colonnes.pop("solde", None)
    return meilleur[1] if meilleur else None


def nature_page(texte: str, entete: EnTete | None) -> Cote | None:
    """Relevé bancaire ou extrait comptable ?"""
    t = compact(texte)
    score_compta = sum(k in t for k in ("comptesgeneraux", "grandlivre", "lettre", "numerodepiece", "journal",
                                         "soldedebiteur", "soldecrediteur", "ecritures", "sage"))
    score_banque = sum(k in t for k in ("extraitdecompte", "releve", "iban", "bic", "ribclient", "agence",
                                         "titulaire", "domiciliation", "nousdebiterons", "nouscrediterons"))
    if entete:
        if {"solde_debit", "solde_credit", "piece", "lettrage"} & entete.colonnes.keys():
            score_compta += 2
        if "date_valeur" in entete.colonnes and "solde" in entete.colonnes:
            score_banque += 1
    if score_compta == score_banque == 0:
        return None
    return "compta" if score_compta > score_banque else "banque"


# ── Métadonnées ─────────────────────────────────────────────────────────────
RE_COMPTE_BANCAIRE = re.compile(r"(?<![\d.,])(\d{10,12})(?:-(\d{2}))?(?![\d.,])")
RE_COMPTE_GENERAL = re.compile(r"compte\s*:?\s*(\d{6,10})\b", re.I)
RE_PERIODE = re.compile(
    r"(?:du|de|periode|from)\s*:?\s*(\d{1,2}[/.]\d{1,2}[/.]\d{2,4}).{0,40}?(?:au|a|à|to)\s*:?\s*(\d{1,2}[/.]\d{1,2}[/.]\d{2,4})",
    re.I | re.S,
)
DEVISES = {"xaf": "XAF", "cfa": "XAF", "fcfa": "XAF", "xof": "XOF", "eur": "EUR", "euro": "EUR", "euros": "EUR",
           "usd": "USD", "gbp": "GBP", "chf": "CHF", "cad": "CAD", "mad": "MAD", "dirhams": "MAD", "gnf": "GNF",
           "cdf": "CDF", "ngn": "NGN", "naira": "NGN", "ghs": "GHS", "kes": "KES", "zar": "ZAR", "cny": "CNY",
           "jpy": "JPY", "tnd": "TND", "dzd": "DZD", "egp": "EGP", "xpf": "XPF", "kmf": "KMF", "rwf": "RWF",
           "bif": "BIF", "djf": "DJF", "mga": "MGA", "mur": "MUR", "ugx": "UGX", "tzs": "TZS", "kwd": "KWD"}


def metadonnees(texte: str, cote: Cote) -> dict:
    t = norm(texte)
    meta: dict = {}
    m = RE_PERIODE.search(t) or re.search(r"(\d{1,2}/\d{1,2}/\d{4})\s*(?:au|a|-)\s*(\d{1,2}/\d{1,2}/\d{4})", t)
    if m:
        meta["debut"], meta["fin"] = lire_date(m[1]), lire_date(m[2])
    for mot in re.findall(r"[a-z]+", t):
        if mot in DEVISES:
            meta["devise"] = DEVISES[mot]
            break
    if cote == "compta":
        m = RE_COMPTE_GENERAL.search(t)
        if m:
            meta["numero_compte"] = m[1]
    comptes = [a for a, _ in RE_COMPTE_BANCAIRE.findall(t)]
    if comptes:
        meta["compte_bancaire"] = max(set(comptes), key=comptes.count)
    return meta


# ── Extraction des lignes ───────────────────────────────────────────────────
def _plus_proche(x: float, entete: EnTete, cles: set[str]) -> str | None:
    cand = [(abs(x - entete.centre(c)), c) for c in entete.colonnes if c in cles]
    return min(cand)[1] if cand else None


def _colonne_texte(m: Mot, entete: EnTete) -> str:
    """Colonne textuelle dont l'étendue d'en-tête recouvre le mot, sinon la plus proche."""
    cles = [c for c in entete.colonnes if c in TEXTES]
    for c in cles:
        a, b = entete.colonnes[c]
        if a - 5 <= m.x0 <= b + 5:
            return c
    return _plus_proche(m.xc, entete, set(cles)) or "libelle"


# Date d'opération rognée par le bord du scan : « /10/2026 », « V10/2026 », « 6/08/2026 » (pour 26/08), « 705/ »,
# « /06/0 », « 3/20 », « V017. », « D2/2026 » : un fragment court avec un chiffre et un séparateur, sans date entière.
RE_DATE_TRONQUEE = re.compile(r"(?=.*\d)(?=.*[/.\-])\S{2,10}")
RE_DATE_ENTIERE = re.compile(r"\d{2}[/.\-]\d{2}[/.\-]\d{2,4}")


def reconstituer_date(fragment: str, d_val):
    """« 6/08/2026 » avec une date de valeur au 25/08 : le scan a gardé le chiffre des unités du jour ; parmi le 6,
    le 16 et le 26 août, le 26 est le plus proche de la date de valeur. Sans chiffre du jour lisible, ou si aucun
    candidat n'est à moins de 10 jours, la date de valeur est retenue."""
    m = re.search(r"(?<!\d)(\d)[/.\-](\d{2})[/.\-](\d{4})$", fragment.strip())
    if not m or d_val is None:
        return d_val
    unite, mois, annee = int(m[1]), int(m[2]), int(m[3])
    candidats = []
    for jour in (unite, 10 + unite, 20 + unite, 30 + unite):
        try:
            candidats.append(date(annee, mois, jour))
        except ValueError:
            continue
    if not candidats:
        return d_val
    meilleur = min(candidats, key=lambda d: (abs((d - d_val).days), d))
    return meilleur if abs((meilleur - d_val).days) <= 10 else d_val


def _date_tronquee(mots: list[Mot], entete: EnTete) -> Mot | None:
    """Mot de la colonne Date qui ressemble à une date amputée (bord du scan). N'a de sens que si le tableau a une
    colonne Date de valeur, qui fournit alors la date de remplacement. Le mot doit être dans la colonne Date
    elle-même (plus proche d'elle que du libellé et de la date de valeur)."""
    if "date_valeur" not in entete.colonnes:
        return None
    x_date, x_val = entete.centre("date"), entete.centre("date_valeur")
    x_lib = entete.centre("libelle") if "libelle" in entete.colonnes else None
    for m in mots:
        t = m.texte.strip()
        if abs(m.xc - x_date) < abs(m.xc - x_val) and (x_lib is None or abs(m.xc - x_date) < abs(m.xc - x_lib)) \
                and RE_DATE_TRONQUEE.fullmatch(t) and not RE_DATE_ENTIERE.fullmatch(t):
            return m
    return None


def extraire_lignes(rangs: list[list[Mot]], entete: EnTete, cote: Cote, page: int, prefixe: str,
                    depart: int = 0) -> tuple[list[Ligne], dict]:
    lignes: list[Ligne] = []
    info: dict = {}
    x_date = entete.centre("date")
    largeur_date = max(entete.colonnes["date"][1] - entete.colonnes["date"][0], 40)
    fige = False  # après un total ou un solde final, plus de suite de libellé (pieds de page)
    y_prec: float | None = None  # rangée de la dernière opération lue
    pas: list[float] = []  # interlignes observés entre opérations
    for rangee in rangs:
        y = median([m.yc for m in rangee])
        if y <= entete.y + 2:
            continue
        mots: list[Mot] = [e for m in rangee for e in eclater(m)]
        for m in mots:
            if abs(m.xc - x_date) < 2.5 * largeur_date or "date_valeur" in entete.colonnes and \
                    abs(m.xc - entete.centre("date_valeur")) < 2.5 * largeur_date:
                m.texte = reparer_date_ocr(m.texte)
        texte_rangee = " ".join(m.texte for m in mots)
        dates_col = [m for m in mots if lire_date(m.texte) and abs(m.xc - x_date) < 2.5 * largeur_date
                     and _plus_proche(m.xc, entete, set(entete.colonnes)) in ("date", "date_valeur")
                     and re.fullmatch(r"\s*\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\s*", m.texte)]
        montants: dict[str, Decimal] = {}
        textes: dict[str, list[str]] = {}
        dates: list = []
        conf = []
        candidat = _date_tronquee(mots, entete)
        for m in mots:
            conf.append(m.conf)
            if m is candidat and not lire_date(m.texte):
                continue  # « /10/2026 » : fragment de date, pas du libellé
            if re.fullmatch(r"\s*\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\s*", m.texte) and \
                    _plus_proche(m.xc, entete, set(entete.colonnes)) in ("date", "date_valeur", None):
                dates.append((m.xc, lire_date(m.texte)))
                continue
            proche_num = _plus_proche(m.xc, entete, NUMERIQUES)
            proche_txt = _plus_proche(m.xc, entete, TEXTES)
            est_num = ressemble_montant(m.texte) and proche_num and (
                proche_txt is None or abs(m.xc - entete.centre(proche_num)) < abs(m.xc - entete.centre(proche_txt)))
            if est_num:
                # Montants alignés à droite : leur bord droit atteint la colonne. Un nombre dans un libellé
                # (« REF 77812 ») s'arrête avant : c'est du texte.
                c0, c1 = entete.colonnes[proche_num]
                est_num = m.x1 >= c0 - 0.5 * (c1 - c0)
            if est_num:
                v = lire_montant(m.texte)
                if v is not None and proche_num not in montants:
                    montants[proche_num] = v
                    continue
            textes.setdefault(_colonne_texte(m, entete), []).append(m.texte)
        libelle = " ".join(textes.get("libelle", []))
        n = norm(texte_rangee)
        tronquee = candidat
        if tronquee is not None:
            x_val = entete.centre("date_valeur")
            valeurs = [d for x, d in dates if d and abs(x - x_val) < abs(x - x_date)]
            if not valeurs or not ({"debit", "credit", "montant"} & montants.keys()):
                tronquee = None
        if not dates_col and tronquee is None:
            # Rangée sans date d'opération : solde d'ouverture / clôture, totaux ou suite de libellé.
            if RE_TOTAL.match(compact(n)) or "total" in n:
                # Les totaux sont souvent décalés : on lit les montants de gauche à droite (débit, crédit, solde).
                vals = [lire_montant(m.texte) for m in mots if ressemble_montant(m.texte)]
                ordre = sorted((c for c in entete.colonnes if c in NUMERIQUES), key=entete.centre)
                info.setdefault("totaux", []).append(
                    {c: v for c, v in zip(ordre, vals, strict=False) if v is not None})
                fige = True
            elif RE_SOLDE.search(n) and montants:
                solde = _solde(montants, cote)
                if solde is not None:
                    cle = "ouverture" if not lignes and "ouverture" not in info else "cloture"
                    info[cle] = solde
                    if dates_dans(texte_rangee):
                        info[f"date_{cle}"] = dates_dans(texte_rangee)[-1]
                    fige = fige or cle == "cloture"
            elif RE_PIED.search(n):
                fige = True  # pied de page : la suite de la page n'appartient plus au tableau
            elif lignes and libelle and not montants and not fige and len(libelle) > 3 and \
                    (y_prec is None or y - y_prec <= 2.2 * (median(pas) if pas else 3 * max(m.h for m in rangee))):
                lignes[-1].libelle = (lignes[-1].libelle + " " + libelle).strip()
            elif {"debit", "credit", "montant"} & montants.keys() and not fige:
                # Une rangée chiffrée qu'on ne sait pas interpréter n'est jamais écartée en silence.
                info.setdefault("non_lues", []).append(texte_rangee.strip())
            continue
        dates.sort()
        d_op = dates[0][1] if dates else None
        d_val = dates[1][1] if len(dates) > 1 else None
        alertes = []
        if tronquee is not None:
            d_val = valeurs[0]
            d_op = reconstituer_date(tronquee.texte, d_val)
            alertes.append("date d'opération reconstituée (rognée au scan)" if d_op != d_val
                           else "date d'opération rognée au scan : date de valeur retenue")
        if RE_SOLDE.match(compact(libelle)) and not ({"debit", "credit", "montant"} & montants.keys()):
            solde = _solde(montants, cote)
            if solde is not None:
                info["ouverture" if not lignes and "ouverture" not in info else "cloture"] = solde
                info.setdefault("date_ouverture" if not lignes else "date_cloture", d_op)
            continue
        debit = montants.get("debit", ZERO)
        credit = montants.get("credit", ZERO)
        if "montant" in montants:
            v = montants["montant"]
            if cote == "banque":
                debit, credit = (-v, ZERO) if v < 0 else (ZERO, v)
            else:
                debit, credit = (v, ZERO) if v >= 0 else (ZERO, -v)
        if debit == ZERO and credit == ZERO and _solde(montants, cote) is None:
            continue
        ligne = Ligne(
            id=f"{prefixe}{depart + len(lignes) + 1}", cote=cote, date=d_op, date_valeur=d_val,
            libelle=libelle.strip(), debit=abs(debit), credit=abs(credit),
            reference=" ".join(textes.get("reference", [])), piece=" ".join(textes.get("piece", [])),
            solde=_solde(montants, cote), confiance=round(min(conf) if conf else 1.0, 2), page=page,
            alertes=alertes,
        )
        lignes.append(ligne)
        if y_prec is not None:
            pas.append(y - y_prec)
        y_prec = y
    return lignes, info


def _solde(montants: dict[str, Decimal], cote: Cote) -> Decimal | None:
    if "solde" in montants:
        return montants["solde"]
    if "solde_debit" in montants or "solde_credit" in montants:
        d, c = montants.get("solde_debit", ZERO), montants.get("solde_credit", ZERO)
        return (d - c) if cote == "compta" else (c - d)
    return None


# ── Réparation par la continuité du solde ──────────────────────────────────
def reparer_par_solde(rel: Releve, tolerance: Decimal = Decimal("0.01")) -> None:
    """Vérifie chaque ligne avec le solde courant ; corrige montants ou soldes mal lus.

    Pour un relevé, le solde suit : solde(i) = solde(i-1) + flux(i). Si le montant lu ne colle pas mais que
    le solde lu est confirmé par la ligne suivante, le montant est corrigé (et inversement).
    """
    if not rel.lignes or not any(ligne.solde is not None for ligne in rel.lignes):
        return
    prec = rel.solde_ouverture
    if prec is None:
        premiere = rel.lignes[0]
        if premiere.solde is not None:
            prec = premiere.solde - premiere.flux
            rel.solde_ouverture = prec
            rel.alertes.append("Solde d'ouverture déduit de la première ligne.")
        else:
            return
    lignes = rel.lignes
    for i, ligne in enumerate(lignes):
        a = ligne.montant
        b = ligne.solde
        suiv = lignes[i + 1] if i + 1 < len(lignes) else None
        if b is not None and abs(abs(b - prec) - a) <= tolerance and a > 0:
            _orienter(ligne, b - prec)
        elif b is not None and suiv is not None and suiv.solde is not None and \
                abs(abs(suiv.solde - b) - suiv.montant) <= tolerance and b != prec:
            ancien = ligne.montant
            _orienter(ligne, b - prec)
            ligne.alertes.append(f"montant corrigé par le solde courant (lu : {ancien})")
        elif a == 0 and b is not None and b != prec:
            # Montant illisible (souvent plusieurs lignes de suite) : le solde courant le donne.
            # Le contrôle de cohérence (ouverture + mouvements = clôture) vérifie l'ensemble.
            _orienter(ligne, b - prec)
            ligne.alertes.append("montant illisible, déduit du solde courant")
        elif a > 0:
            attendu = prec + ligne.flux
            if b is not None and b != attendu:
                ligne.alertes.append(f"solde corrigé (lu : {b})")
            elif b is None:
                ligne.alertes.append("solde absent, recalculé")
            ligne.solde = attendu
        else:
            ligne.alertes.append("ligne incertaine : montant illisible")
        prec = ligne.solde if ligne.solde is not None else prec + ligne.flux
    if rel.solde_cloture is None:
        rel.solde_cloture = prec
    elif abs(rel.solde_cloture - prec) > tolerance:
        rel.alertes.append(
            f"Le solde final calculé ({prec}) diffère du solde de clôture lu ({rel.solde_cloture}).")


def _orienter(ligne: Ligne, flux: Decimal) -> None:
    """Fixe débit/crédit à partir d'un flux signé (convention de modeles.py)."""
    v = abs(flux)
    entree = flux > 0
    if ligne.cote == "banque":
        ligne.debit, ligne.credit = (ZERO, v) if entree else (v, ZERO)
    else:
        ligne.debit, ligne.credit = (v, ZERO) if entree else (ZERO, v)
