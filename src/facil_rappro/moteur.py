"""Moteur de rapprochement : pointage, classement des écarts, état, contrôles, écritures et explications.

Tout est déterministe et local. Aucune donnée ne sort du poste.
"""

from __future__ import annotations

import itertools
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from rapidfuzz import fuzz

from . import __version__
from .modeles import ZERO, Ligne, Releve, en_json
from .texte import compact, fmt_date, fmt_montant, lire_date, lire_montant

MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
# Nombre de décimales d'affichage par devise (ISO 4217) ; 2 par défaut.
DECIMALES = {
    "XAF": 0, "XOF": 0, "XPF": 0, "GNF": 0, "KMF": 0, "RWF": 0, "BIF": 0, "DJF": 0, "UGX": 0, "JPY": 0,
    "KRW": 0, "VND": 0, "CLP": 0, "ISK": 0, "PYG": 0,
    "TND": 3, "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3, "LYD": 3, "IQD": 3,
}


# ── Paramètres ──────────────────────────────────────────────────────────────
@dataclass
class Regle:
    motif: str
    categorie: str
    compte: str
    libelle: str
    sens: str = "tous"  # tous | entree | sortie
    action: str = "a_comptabiliser"

    def s_applique(self, ligne: Ligne) -> bool:
        if self.sens == "entree" and ligne.flux <= 0 or self.sens == "sortie" and ligne.flux >= 0:
            return False
        return re.search(self.motif, compact(ligne.libelle + " " + ligne.reference)) is not None


REGLES_DEFAUT: list[Regle] = [
    Regle(r"agio|interetsdeb|interetdeb|intdeb|interetsdebiteurs", "Agios et intérêts débiteurs", "6745", "Agios",
          "sortie"),
    Regle(r"frais|comm(?!erc)|commission|extraitdecompte|tenuedecompte|cotisation|abonnement|taxe|tva|timbre|"
          r"penalit|chequier|carte", "Frais et commissions bancaires", "6318", "Frais bancaires", "sortie"),
    Regle(r"interet|remuneration", "Intérêts créditeurs", "7712", "Intérêts reçus", "entree"),
    Regle(r".", "Encaissement à identifier", "4711", "Encaissement à identifier", "entree"),
    Regle(r".", "Décaissement à identifier", "4711", "Décaissement à identifier", "sortie"),
]


CATEGORIE_FRAIS = "Frais et commissions bancaires"


def regle_frais(p: Parametres) -> Regle:
    """Règle des frais bancaires (celle de l'utilisateur si elle existe)."""
    return next((r for r in p.regles if r.categorie == CATEGORIE_FRAIS), REGLES_DEFAUT[1])


def arrondi(v: Decimal, decimales: int) -> Decimal:
    return v.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)


@dataclass
class Parametres:
    fenetre_jours: int = 20
    tolerance_arrondi: Decimal = Decimal("1")
    taille_max_combinaison: int = 4
    jours_suspens_ancien: int = 60
    regles: list[Regle] = field(default_factory=lambda: list(REGLES_DEFAUT))


@dataclass
class Compte:
    """Référentiel : un compte bancaire et son compte comptable."""

    id: str = ""
    intitule: str = ""
    banque: str = ""
    numero_bancaire: str = ""
    compte_comptable: str = ""
    journal: str = ""
    devise: str = "XAF"


# ── Pointage ────────────────────────────────────────────────────────────────
@dataclass
class Pointage:
    id: str
    banque: list[str]
    compta: list[str]
    mode: str  # exact | combinaison | approche | manuel
    score: float = 100.0
    ecart: Decimal = ZERO
    motif: str = ""
    code: str = ""  # code de lettrage, stable : AA, AB… (un par ensemble d'écritures rapprochées)
    couvre: list[str] = field(default_factory=list)  # frais_global : pointages « frais » dont la différence est incluse


def _jetons_ref(ligne: Ligne) -> set[str]:
    brut = (ligne.libelle + " " + ligne.reference + " " + ligne.piece).upper()
    return {t for t in re.findall(r"[A-Z0-9]{6,}", brut) if re.search(r"\d", t) and re.search(r"[A-Z]", t)}


def _sim_ref(a: Ligne, b: Ligne) -> float:
    ja, jb = _jetons_ref(a), _jetons_ref(b)
    for x in ja:
        for y in jb:
            if x == y or (len(x) >= 8 and (x in y or y in x)) or (len(x) >= 8 and len(y) >= 8 and x[:9] == y[:9]):
                return 1.0
    return 0.0


def _ecart_jours(a: Ligne, b: Ligne) -> int:
    dates_a = [d for d in (a.date, a.date_valeur) if d]
    dates_b = [d for d in (b.date, b.date_valeur) if d]
    if not dates_a or not dates_b:
        return 0
    return min(abs((x - y).days) for x in dates_a for y in dates_b)


def _score(b: Ligne, c: Ligne) -> float:
    jours = _ecart_jours(b, c)
    sim = fuzz.token_set_ratio(compact(b.libelle), compact(c.libelle + c.reference)) / 100
    return round(100 - 1.5 * jours + 25 * _sim_ref(b, c) + 10 * sim, 1)


def _fenetre(a: Ligne, b: Ligne, p: Parametres) -> int:
    """Un suspens reporté de la période précédente peut se dénouer à n'importe quelle date de la période."""
    return 10**6 if a.id.startswith("R") or b.id.startswith("R") else p.fenetre_jours


def pointer(banque: list[Ligne], compta: list[Ligne], p: Parametres,
            deja: list[Pointage] | None = None) -> list[Pointage]:
    """Pointage automatique. Les pointages manuels existants (`deja`) sont conservés."""
    pointages = list(deja or [])
    pris_b = {i for pt in pointages for i in pt.banque}
    pris_c = {i for pt in pointages for i in pt.compta}
    lb = [b for b in banque if b.id not in pris_b and b.montant > 0]
    lc = [c for c in compta if c.id not in pris_c and c.montant > 0]

    # 1) Un pour un, montant exact, dans la fenêtre de dates ; meilleur score d'abord.
    par_flux: dict[Decimal, list[Ligne]] = {}
    for c in lc:
        par_flux.setdefault(c.flux, []).append(c)
    cand = []
    for b in lb:
        for c in par_flux.get(b.flux, []):
            if _ecart_jours(b, c) <= _fenetre(b, c, p):
                cand.append((_score(b, c), b.id, c.id))
    cand.sort(key=lambda t: (-t[0], t[1], t[2]))
    for score, bid, cid in cand:
        if bid in pris_b or cid in pris_c:
            continue
        pris_b.add(bid)
        pris_c.add(cid)
        pointages.append(Pointage(_id(), [bid], [cid], "exact", score, ZERO, "Même montant, dates proches"))

    # 2) Un pour plusieurs (et l'inverse) : sommes de 2 à N lignes dans la fenêtre.
    for (seul, autres, seul_banque) in ((banque, compta, True), (compta, banque, False)):
        pris_seul, pris_autres = (pris_b, pris_c) if seul_banque else (pris_c, pris_b)
        for s in seul:
            if s.id in pris_seul or s.montant == 0:
                continue
            pool = [a for a in autres if a.id not in pris_autres and a.montant > 0
                    and (a.flux > 0) == (s.flux > 0) and a.montant < s.montant
                    and _ecart_jours(s, a) <= _fenetre(s, a, p)]
            pool.sort(key=lambda a: _ecart_jours(s, a))
            pool = pool[:16]
            trouve = None
            for k in range(2, p.taille_max_combinaison + 1):
                for combo in itertools.combinations(pool, k):
                    if sum((a.flux for a in combo), ZERO) == s.flux:
                        trouve = combo
                        break
                if trouve:
                    break
            if trouve:
                ids = [a.id for a in trouve]
                pris_seul.add(s.id)
                pris_autres.update(ids)
                pointages.append(Pointage(
                    _id(), [s.id] if seul_banque else ids, ids if seul_banque else [s.id], "combinaison", 90.0,
                    ZERO, f"Une ligne pour {len(ids)} lignes de même total"))

    # 3) Montants approchés (écart d'arrondi) : un pour un, dates proches.
    for b in banque:
        if b.id in pris_b or b.montant == 0:
            continue
        meilleurs = [(abs(b.flux - c.flux), _ecart_jours(b, c), c) for c in compta
                     if c.id not in pris_c and c.montant > 0 and (c.flux > 0) == (b.flux > 0)
                     and abs(b.flux - c.flux) <= p.tolerance_arrondi and _ecart_jours(b, c) <= _fenetre(b, c, p)]
        if meilleurs:
            ecart, _, c = min(meilleurs, key=lambda t: (t[0], t[1]))
            pris_b.add(b.id)
            pris_c.add(c.id)
            pointages.append(Pointage(_id(), [b.id], [c.id], "approche", 70.0, b.flux - c.flux,
                                      f"Écart d'arrondi de {ecart}"))

    # 4) Montant augmenté de frais bancaires : la banque prélève « paiement + commission » en une seule ligne
    # (ou crédite un encaissement net de frais). L'écart doit être un montant de frais déjà vu sur le relevé.
    rf = regle_frais(p)
    montants_frais = {b.montant for b in banque if b.flux < 0 and b.montant > 0 and rf.s_applique(b)}
    for b in banque:
        if b.id in pris_b or b.montant == 0 or not montants_frais:
            continue
        cands = []
        for c in compta:
            if c.id in pris_c or c.montant == 0 or (c.flux > 0) != (b.flux > 0):
                continue
            frais = c.flux - b.flux  # ce que la banque a retenu en plus
            if frais in montants_frais and 0 < frais <= Decimal("0.05") * c.montant \
                    and _ecart_jours(b, c) <= _fenetre(b, c, p):
                cands.append((_ecart_jours(b, c), frais, c))
        if cands:
            _, frais, c = min(cands, key=lambda t: (t[0], t[1], t[2].id))
            pris_b.add(b.id)
            pris_c.add(c.id)
            pointages.append(Pointage(_id(), [b.id], [c.id], "frais", 80.0, b.flux - c.flux,
                                      f"Montant comptabilisé hors frais bancaires de {frais}"))
    return pointages


def _id() -> str:
    return uuid.uuid4().hex[:10]


# ── Session de rapprochement ────────────────────────────────────────────────
@dataclass
class Session:
    id: str
    compte: Compte
    banque: Releve
    compta: Releve
    debut: date | None
    fin: date | None
    precedent: dict | None = None  # {fin, solde_banque, solde_compta, suspens_banque[], suspens_compta[]}
    pointages: list[Pointage] = field(default_factory=list)
    classements: dict[str, dict] = field(default_factory=dict)  # id ligne → {categorie, compte, libelle, action}
    journal: list[dict] = field(default_factory=list)
    statut: str = "brouillon"
    cree_le: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    valide_le: str = ""
    valide_par: str = ""
    note: str = ""
    version: str = ""  # version d'Easy Rappro qui a lu les pièces et créé le rapprochement
    lettrage_suivant: int = 0  # prochain code de lettrage : un code dépointé n'est jamais réattribué

    # Lignes reportées de la période précédente (suspens non soldés) : ajoutées aux listes, marquées.
    def lignes_banque(self) -> list[Ligne]:
        return self.banque.lignes

    def lignes_compta(self) -> list[Ligne]:
        return self.compta.lignes

    def index(self) -> dict[str, Ligne]:
        return {ligne.id: ligne for ligne in self.banque.lignes + self.compta.lignes}

    def trace(self, evenement: str, **details) -> None:
        details = {("traitement" if k == "action" else k): v for k, v in details.items()}
        self.journal.append({"quand": datetime.now().isoformat(timespec="seconds"), "action": evenement, **details})


def nouvelle_session(compte: Compte, banque: Releve, compta: Releve, p: Parametres,
                     precedent: dict | None = None) -> Session:
    debut = banque.debut or compta.debut
    fin = banque.fin or compta.fin
    s = Session(_id(), compte, banque, compta, debut, fin, precedent, version=__version__)
    _inserer_reports(s)
    report_ouverture(s, p)
    s.pointages = pointer(banque.lignes, compta.lignes, p)
    classer(s, p)
    regrouper_frais(s, p)
    lettrer(s)
    classer(s, p)
    s.trace("rapprochement automatique", pointages=len(s.pointages))
    return s


def code_lettrage(n: int) -> str:
    """0 → AA, 1 → AB, … 675 → ZZ, 676 → AAA."""
    lettres, largeur = "ABCDEFGHIJKLMNOPQRSTUVWXYZ", 2
    while n >= 26 ** largeur:
        n -= 26 ** largeur
        largeur += 1
    code = ""
    for _ in range(largeur):
        n, r = divmod(n, 26)
        code = lettres[r] + code
    return code


def lettrer(s: Session, anciens: list | None = None) -> None:
    """Donne un code de lettrage aux pointages qui n'en ont pas. Un pointage automatique recréé à l'identique
    (mêmes lignes) retrouve son ancien code : relancer le pointage ne renumérote pas tout."""
    repris = {(tuple(sorted(pt.banque)), tuple(sorted(pt.compta))): pt.code for pt in anciens or [] if pt.code}
    pris = {pt.code for pt in s.pointages if pt.code}
    for pt in s.pointages:
        if pt.code:
            continue
        ancien = repris.get((tuple(sorted(pt.banque)), tuple(sorted(pt.compta))))
        if ancien and ancien not in pris:
            pt.code = ancien
        else:
            while code_lettrage(s.lettrage_suivant) in pris:
                s.lettrage_suivant += 1
            pt.code = code_lettrage(s.lettrage_suivant)
            s.lettrage_suivant += 1
        pris.add(pt.code)


def _inserer_reports(s: Session) -> None:
    """Suspens du rapprochement précédent, repris en tête des deux documents (identifiants RB1…, RC1…)."""
    for cote, cle in (("banque", "suspens_banque"), ("compta", "suspens_compta")):
        cible = s.banque if cote == "banque" else s.compta
        for i, brut in enumerate((s.precedent or {}).get(cle, []), start=1):
            ligne = ligne_depuis_json(brut)
            ligne.id = f"R{'B' if cote == 'banque' else 'C'}{i}"
            ligne.alertes = [*ligne.alertes, "reporté de la période précédente"]
            cible.lignes.insert(i - 1, ligne)


def rattacher_precedent(s: Session, precedent: dict, p: Parametres) -> None:
    """La période précédente vient d'être validée alors que ce brouillon existait déjà : il reprend ses soldes et
    ses suspens, comme s'il avait été créé après. Sans cela, le résultat dépendrait de l'ordre de travail."""
    for doc in (s.banque, s.compta):
        doc.lignes = [ligne for ligne in doc.lignes if not ligne.id.startswith("R")]
    ids = set(s.index())
    s.pointages = [pt for pt in s.pointages if set(pt.banque + pt.compta) <= ids]
    s.precedent = precedent
    _inserer_reports(s)
    report_ouverture(s, p)
    relancer(s, p)
    s.trace("rapprochement précédent validé repris", fin=str(precedent.get("fin", "")),
            suspens=len(precedent.get("suspens_banque", [])) + len(precedent.get("suspens_compta", [])))


LIGNE_OUVERTURE = "RC0"


def report_ouverture(s: Session, p: Parametres) -> None:
    """Suspens d'ouverture non détaillé.

    Quand le rapprochement précédent n'a pas été fait dans Easy Rappro (soldes saisis à la main, ou aucun), ses
    suspens sont inconnus. L'écart entre les soldes d'ouverture banque et comptabilité EST leur total : on le
    reporte en une ligne côté comptabilité (paiement non encore débité si la banque est au-dessus), qui se
    pointera sur l'opération bancaire qui le dénoue. Les centimes (écart ≤ tolérance) restent un arrondi.
    """
    s.compta.lignes = [ligne for ligne in s.compta.lignes if ligne.id != LIGNE_OUVERTURE]
    prec = s.precedent or {}
    if "suspens_banque" in prec or "suspens_compta" in prec:
        return  # suspens détaillés par un rapprochement validé
    if prec.get("solde_banque") not in (None, "") and prec.get("solde_compta") not in (None, ""):
        ecart = Decimal(str(prec["solde_banque"])) - Decimal(str(prec["solde_compta"]))
    elif s.banque.solde_ouverture is not None and s.compta.solde_ouverture is not None:
        ecart = s.banque.solde_ouverture - s.compta.solde_ouverture
    else:
        return
    ecart = arrondi(ecart, DECIMALES.get(s.compte.devise or s.banque.devise, 2))
    if abs(ecart) <= p.tolerance_arrondi:
        return
    jour = lire_date(prec.get("fin")) or (s.debut - timedelta(days=1) if s.debut else None)
    s.compta.lignes.insert(0, Ligne(
        id=LIGNE_OUVERTURE, cote="compta", date=jour,
        libelle="Suspens du rapprochement précédent (écart entre soldes d'ouverture)",
        debit=-ecart if ecart < 0 else ZERO, credit=ecart if ecart > 0 else ZERO,
        alertes=["reporté de la période précédente",
                 "total des suspens précédents : à détailler si l'opération bancaire qui le dénoue n'est pas trouvée"]))


def _commission_de(ligne: Ligne, banque: list[Ligne]) -> Ligne | None:
    """Commission prélevée à côté d'une opération : même libellé, même jour, montant très inférieur
    (ex. « MAD MEME AGENCE 41 » 4 250 000 puis « MAD MEME AGENCE 41 » 9 800)."""
    cle = compact(ligne.libelle)
    if ligne.flux >= 0 or not cle or not ligne.date:
        return None
    for o in banque:
        if o is ligne or o.flux >= 0 or o.montant < 20 * ligne.montant or not o.date:
            continue
        if abs((o.date - ligne.date).days) <= 1 and fuzz.ratio(cle, compact(o.libelle)) >= 90:
            return o
    return None


def non_pointees(s: Session) -> tuple[list[Ligne], list[Ligne]]:
    pb = {i for pt in s.pointages for i in pt.banque}
    pc = {i for pt in s.pointages for i in pt.compta}
    return [b for b in s.banque.lignes if b.id not in pb], [c for c in s.compta.lignes if c.id not in pc]


def classer(s: Session, p: Parametres) -> None:
    """Propose une catégorie, un compte et une action pour chaque ligne non pointée (sans écraser l'utilisateur)."""
    nb, nc = non_pointees(s)
    actifs = {ligne.id for ligne in nb + nc}
    for lid in list(s.classements):
        if lid not in actifs:
            del s.classements[lid]
    flux_compta = {}
    for c in nc:
        flux_compta.setdefault(c.flux, []).append(c)
    for ligne in nb:
        if ligne.id in s.classements and s.classements[ligne.id].get("manuel"):
            continue
        jumelles = flux_compta.get(ligne.flux, [])
        if jumelles:
            # Même montant non pointé en comptabilité : ne surtout pas proposer de la comptabiliser (doublon).
            s.classements[ligne.id] = {"categorie": "Correspondance probable à vérifier", "compte": "", "libelle": "",
                                       "action": "suspens", "jumelle": [j.id for j in jumelles]}
            continue
        regle = next((r for r in p.regles if r.s_applique(ligne)), None)
        principale = _commission_de(ligne, s.banque.lignes) if regle and regle.compte == "4711" else None
        if principale is not None:
            rf = regle_frais(p)
            s.classements[ligne.id] = {"categorie": rf.categorie, "compte": rf.compte, "libelle": rf.libelle,
                                       "action": rf.action, "motif": f"Commission sur « {principale.libelle} »"}
            continue
        if regle:
            s.classements[ligne.id] = {"categorie": regle.categorie, "compte": regle.compte,
                                       "libelle": regle.libelle, "action": regle.action}
    for ligne in nc:
        if ligne.id in s.classements and s.classements[ligne.id].get("manuel"):
            continue
        ancien = bool(s.fin and ligne.date and (s.fin - ligne.date).days > p.jours_suspens_ancien)
        categorie = ("Encaissement non encore crédité par la banque" if ligne.flux > 0
                     else "Paiement non encore débité par la banque")
        s.classements[ligne.id] = {"categorie": categorie, "compte": "", "libelle": "", "action": "suspens",
                                   "ancien": ancien}


# ── État de rapprochement ───────────────────────────────────────────────────
def etat(s: Session, p: Parametres) -> dict:
    nb, nc = non_pointees(s)
    dec = DECIMALES.get(s.compte.devise or s.banque.devise, 2)
    b_cloture = s.banque.solde_cloture if s.banque.solde_cloture is not None else ZERO
    c_cloture = s.compta.solde_cloture if s.compta.solde_cloture is not None else ZERO

    a_passer = [ligne for ligne in nb if s.classements.get(ligne.id, {}).get("action") == "a_comptabiliser"]
    autres_b = [ligne for ligne in nb if ligne not in a_passer]
    frais_inclus = ecarts_frais(s, p)
    cote_compta = {
        "solde": c_cloture,
        "ajustements": [_ajust(ligne, s) for ligne in a_passer] + frais_inclus,
        "a_justifier": [_ajust(ligne, s) for ligne in autres_b],
    }
    cote_compta["solde_rapproche"] = (c_cloture + sum((ligne.flux for ligne in nb), ZERO)
                                      + sum((a["flux"] for a in frais_inclus), ZERO))
    cote_banque = {
        "solde": b_cloture,
        "ajustements": [_ajust(ligne, s) for ligne in nc],
    }
    cote_banque["solde_rapproche"] = b_cloture + sum((ligne.flux for ligne in nc), ZERO)
    ecart = cote_compta["solde_rapproche"] - cote_banque["solde_rapproche"]
    ouverture = None
    if s.banque.solde_ouverture is not None and s.compta.solde_ouverture is not None:
        reportes_c = sum((ligne.flux for ligne in s.compta.lignes if ligne.id.startswith("R")), ZERO)
        reportes_b = sum((ligne.flux for ligne in s.banque.lignes if ligne.id.startswith("R")), ZERO)
        ouverture = (s.compta.solde_ouverture + reportes_b) - (s.banque.solde_ouverture + reportes_c)
    if ecart == 0:
        statut = "equilibre"
    elif abs(ecart) <= p.tolerance_arrondi:
        statut = "arrondi"
    else:
        statut = "ecart"
    return {
        "compta": cote_compta, "banque": cote_banque, "ecart": ecart, "statut": statut,
        "ecart_ouverture": ouverture, "decimales": dec,
        "nb_pointages": len(s.pointages), "nb_lignes_banque": len(s.banque.lignes),
        "nb_lignes_compta": len(s.compta.lignes), "nb_non_pointees_banque": len(nb),
        "nb_non_pointees_compta": len(nc),
        "taux_pointage": round(100 * (1 - (len(nb) + len(nc)) / max(1, len(s.banque.lignes) + len(s.compta.lignes))), 1),
    }


def ecarts_frais(s: Session, p: Parametres) -> list[dict]:
    """Frais retenus par la banque dans une opération pointée en mode « frais » : à comptabiliser."""
    idx = s.index()
    rf = regle_frais(p)
    out = []
    couverts = {i for pt in s.pointages if pt.mode == "frais_global" for i in pt.couvre}
    for pt in s.pointages:
        if pt.mode != "frais" or not pt.ecart or not pt.banque or pt.banque[0] not in idx or pt.id in couverts:
            continue
        b = idx[pt.banque[0]]
        out.append({"id": f"{b.id}~frais", "date": b.date, "libelle": f"Frais inclus dans « {b.libelle} »",
                    "flux": pt.ecart, "categorie": rf.categorie, "compte": rf.compte, "action": "a_comptabiliser",
                    "pointage": pt.id, "libelle_compte": rf.libelle})
    return out


def _ajust(ligne: Ligne, s: Session) -> dict:
    c = s.classements.get(ligne.id, {})
    return {"id": ligne.id, "date": ligne.date, "libelle": ligne.libelle, "flux": ligne.flux,
            "categorie": c.get("categorie", ""), "compte": c.get("compte", ""), "action": c.get("action", "")}


# ── Écriture globale de frais ───────────────────────────────────────────────
MOTIF_FRAIS_GLOBAL = re.compile(r"agio|frais|comm(?!erc)|interet", re.I)


def _comptes_frais(p: Parametres) -> set[str]:
    return {r.compte for r in p.regles if re.search(r"frais|agio", r.categorie, re.I)} | {"6318", "6745"}


def regrouper_frais(s: Session, p: Parametres) -> None:
    """Le comptable passe souvent UNE écriture pour tous les frais de la période (« AGIOS+FRAIS »). Les frais
    bancaires seraient alors comptabilisés deux fois : par cette écriture, et par les écritures proposées.

    Si une écriture comptable non pointée de frais/agios vaut EXACTEMENT (au centime) le total des frais de la
    période — lignes de frais et d'agios à comptabiliser, plus les frais retenus dans des virements (pointages
    « frais ») et, si nécessaire, les quasi-correspondances (même opération avec frais) — elle est pointée avec
    eux (mode « frais_global ») : plus rien n'est proposé en double. Une égalité exacte est une preuve aussi forte
    qu'un pointage au montant exact ; sinon, rien n'est fait automatiquement (voir `verifications`)."""
    comptes = _comptes_frais(p)
    nb, nc = non_pointees(s)
    globales = [c for c in nc if c.flux < 0 and MOTIF_FRAIS_GLOBAL.search(compact(c.libelle))]
    if not globales:
        return
    lignes = [b for b in nb if b.flux < 0 and s.classements.get(b.id, {}).get("action") == "a_comptabiliser"
              and s.classements.get(b.id, {}).get("compte") in comptes]
    inclus = [pt for pt in s.pointages if pt.mode == "frais" and pt.ecart < 0]
    quasi = _quasi_frais(nb, nc, exclus={c.id for c in globales})
    par_compte: dict[str, list[Ligne]] = {}
    for b in lignes:
        par_compte.setdefault(s.classements[b.id]["compte"], []).append(b)
    # Candidats : tous les frais, ou une seule nature (frais seuls, agios seuls).
    familles = [lignes] + ([v for v in par_compte.values()] if len(par_compte) > 1 else [])
    for c in globales:
        cible = -c.flux
        trouve = None
        for fam in familles:
            base = -sum((b.flux for b in fam), ZERO) - sum((pt.ecart for pt in inclus), ZERO)
            for k in range(len(quasi) + 1 if len(quasi) <= 4 else 1):
                for combo in itertools.combinations(quasi, k):
                    if base + sum((d for _, _, d in combo), ZERO) == cible:
                        trouve = (fam, combo)
                        break
                if trouve:
                    break
            if trouve:
                break
        if not trouve:
            continue
        fam, combo = trouve
        couvre = [pt.id for pt in inclus]
        for b, cq, d in combo:
            pt = Pointage(_id(), [b.id], [cq.id], "frais", 100.0, b.flux - cq.flux,
                          f"Même opération avec frais retenus ({d}), inclus dans l'écriture « {c.libelle} »")
            s.pointages.append(pt)
            couvre.append(pt.id)
        total_b = sum((b.flux for b in fam), ZERO)
        s.pointages.append(Pointage(
            _id(), [b.id for b in fam], [c.id], "frais_global", 100.0, total_b - c.flux,
            f"Écriture globale de frais : « {c.libelle} » = {len(fam)} frais bancaires + {len(couvre)} frais retenus "
            "dans des virements (égalité exacte) — déjà comptabilisés, rien n'est proposé en double", couvre=couvre))
        for b in fam:
            s.classements.pop(b.id, None)
        return  # une seule écriture globale par période


def _quasi_frais(nb: list[Ligne], nc: list[Ligne], exclus: set[str]) -> list[tuple[Ligne, Ligne, Decimal]]:
    """Paires (banque, compta, frais) : même sortie, la banque a débité un peu plus (≤ 3 %), à 7 jours au plus."""
    out, pris = [], set(exclus)
    for b in nb:
        if b.flux >= 0 or not b.date:
            continue
        for c in nc:
            if c.id in pris or c.flux >= 0 or not c.date:
                continue
            d = abs(b.flux) - abs(c.flux)
            if 0 < d <= Decimal("0.03") * abs(c.flux) and abs((b.date - c.date).days) <= 7:
                out.append((b, c, d))
                pris.add(c.id)
                break
    return out


# ── Analyse de l'écart (pour l'utilisateur) ─────────────────────────────────
def incoherence(rel: Releve) -> Decimal | None:
    """Clôture lue − (ouverture lue + mouvements lus) : 0 si le document lu se tient. None si un solde manque."""
    if rel.solde_ouverture is None or rel.solde_cloture is None:
        return None
    propres = sum((ligne.flux for ligne in rel.lignes if not ligne.id.startswith("R")), ZERO)
    return rel.solde_cloture - (rel.solde_ouverture + propres)


def analyse_ecart(s: Session, p: Parametres) -> dict:
    """D'où vient l'écart, en clair. Une fois les deux documents bien lus, pointer deux lignes ne change jamais
    l'écart (elles y figuraient déjà, de part et d'autre) : il se décompose exactement en
    écart d'ouverture + différences acceptées sur des pointages + incohérences de lecture des deux documents.
    S'y ajoutent des « points à vérifier » qui ne changent pas l'écart mais les écritures proposées."""
    e = etat(s, p)
    dec = e["decimales"]
    f = lambda v: fmt_montant(v, dec)  # noqa: E731
    parts: list[dict] = []
    ouv = e["ecart_ouverture"]
    if ouv:
        parts.append({"cle": "ouverture", "montant": ouv, "titre": "Écart déjà présent à l'ouverture",
                      "explication": "Au début de la période, le solde comptable et le solde bancaire n'étaient déjà pas "
                      "égaux : ce sont les suspens du rapprochement précédent. Saisissez le rapprochement précédent "
                      "(Synthèse) : l'écart d'ouverture sera reporté en ligne et pointé sur l'opération qui le dénoue.",
                      "onglet": "synthese"})
    ecart_pt = {pt.id: pt.ecart for pt in s.pointages}
    def net(pt):  # noqa: E306 — un frais_global compense les frais inclus qu'il couvre
        return pt.ecart + sum((ecart_pt.get(i, ZERO) for i in pt.couvre), ZERO) if pt.mode == "frais_global" else pt.ecart
    avec_ecart = [pt for pt in s.pointages if pt.mode != "frais" and net(pt)]
    if avec_ecart:
        parts.append({"cle": "pointages", "montant": -sum((net(pt) for pt in avec_ecart), ZERO),
                      "titre": f"{len(avec_ecart)} ensemble(s) rapproché(s) avec une différence",
                      "explication": "Ces ensembles rapprochent des montants qui ne sont pas égaux ; la différence reste "
                      "dans l'écart. Dépointez-les, ou pointez « avec frais » si la banque a retenu des frais.",
                      "codes": [pt.code for pt in avec_ecart], "onglet": "pointage"})
    for cle, nom, rel, signe in (("lecture_banque", "relevé bancaire", s.banque, -1),
                                 ("lecture_compta", "extrait comptable", s.compta, 1)):
        ic = incoherence(rel)
        if ic is None:
            parts.append({"cle": cle, "montant": None, "titre": f"Solde introuvable sur le {nom}",
                          "explication": "Sans solde d'ouverture et de clôture, la lecture ne peut pas être vérifiée. "
                          "Saisissez-les dans « Données lues » (Corriger les soldes).", "onglet": "sources"})
        elif abs(ic) > Decimal("0.01"):
            indices = _indices_lecture(rel, ic, f)
            parts.append({"cle": cle, "montant": signe * ic, "titre": f"Le {nom} lu ne boucle pas",
                          "explication": f"Ouverture + opérations lues ≠ clôture lue : il manque {f(abs(ic))} "
                          f"{'d’entrées' if ic > 0 else 'de sorties'} (ou une ligne est mal lue). Comparez les lignes "
                          "avec la page dans « Données lues ».", "indices": indices, "onglet": "sources"})
    connu = sum((x["montant"] for x in parts if x["montant"] is not None), ZERO)
    reste = e["ecart"] - connu
    if abs(reste) > Decimal("0.01") and all(x["montant"] is not None for x in parts):
        parts.append({"cle": "autre", "montant": reste, "titre": "Part non expliquée",
                      "explication": "Vérifiez les lignes reportées de la période précédente et les soldes saisis.",
                      "onglet": "ecarts"})
    return {"ecart": e["ecart"], "statut": e["statut"], "parts": parts, "verifications": verifications(s, p, f)}


def _indices_lecture(rel: Releve, ic: Decimal, f) -> list[str]:
    """Contrôles classiques du comptable sur un écart de lecture."""
    out = []
    v = abs(ic)
    egales = [ligne.id for ligne in rel.lignes if ligne.montant == v]
    moities = [ligne.id for ligne in rel.lignes if ligne.montant * 2 == v]
    if egales:
        out.append(f"L'écart vaut le montant de {', '.join(egales[:4])}{' …' if len(egales) > 4 else ''} : une ligne "
                   "de ce montant manque ou est lue deux fois ?")
    if moities:
        out.append(f"L'écart vaut deux fois {f(v / 2)} ({', '.join(moities[:4])}{' …' if len(moities) > 4 else ''}) : "
                   "deux lignes de ce montant manquent, ou une ligne a son débit et son crédit inversés ?")
    if v == v.to_integral_value() and v % 9 == 0 and v >= 9:
        out.append("L'écart est divisible par 9 : deux chiffres inversés dans un montant (ex. 54 lu 45) ?")
    return out[:5]


def verifications(s: Session, p: Parametres, f=None) -> list[dict]:
    """Ce qui ne change pas l'écart mais fausserait les écritures proposées."""
    f = f or (lambda v: fmt_montant(v, 2))
    nb, nc = non_pointees(s)
    out: list[dict] = []
    # Même opération avec des frais retenus par la banque (ex. virement de 2 000 000 débité 2 012 500).
    pris = set()
    for b in nb:
        for c in nc:
            if c.id in pris or (b.flux > 0) != (c.flux > 0) or not b.date or not c.date:
                continue
            d = abs(b.flux) - abs(c.flux)
            if d and abs(d) <= Decimal("0.03") * abs(c.flux) and abs((b.date - c.date).days) <= 7:
                frais = b.flux < 0 and d > 0
                out.append({"type": "quasi", "banque": [b.id], "compta": [c.id], "frais": frais,
                            "titre": f"Même opération ? {b.id} {f(b.flux)} ↔ {c.id} {f(c.flux)}",
                            "explication": f"Montants voisins à {abs((b.date - c.date).days)} jour(s) d'intervalle, "
                            f"différence {f(abs(d))}" + (" : sans doute des frais retenus par la banque. « Pointer avec "
                            "frais » rapproche les deux lignes et propose d'enregistrer la différence en frais bancaires."
                            if frais else ". Pointez-les si c'est la même opération.")})
                pris.add(c.id)
                break
    # Écriture globale de frais déjà passée en comptabilité, alors que les frais bancaires sont proposés en écritures.
    rf = regle_frais(p)
    motif = re.compile(r"agio|frais|comm|interet", re.I)
    a_passer = [b for b in nb if s.classements.get(b.id, {}).get("action") == "a_comptabiliser"
                and s.classements.get(b.id, {}).get("compte") in (rf.compte, "6745")]
    total = sum((b.flux for b in a_passer), ZERO)
    # Une écriture qui regroupe les frais de la période a un montant du même ordre que leur total.
    globales = [c for c in nc if motif.search(compact(c.libelle)) and c.flux < 0 and total
                and abs(total) / 2 <= abs(c.flux) <= abs(total) * 2]
    if a_passer and globales:
        for c in globales:
            out.append({"type": "double", "banque": [b.id for b in a_passer], "compta": [c.id],
                        "titre": f"Frais déjà comptabilisés ? {c.id} « {c.libelle} » {f(c.flux)}",
                        "explication": f"La comptabilité contient déjà une écriture de frais ({f(c.flux)}), et "
                        f"{len(a_passer)} frais bancaires ({f(total)}) sont proposés en écritures à passer : ils "
                        "seraient comptés deux fois. Si cette écriture les regroupe, pointez-la avec ces lignes "
                        "(Pointage, sélection multiple)."})
    for pt in s.pointages:
        if pt.mode == "frais_global":
            out.insert(0, {"type": "info", "banque": list(pt.banque), "compta": list(pt.compta), "code": pt.code,
                           "titre": f"Écriture globale de frais reconnue ({pt.code})",
                           "explication": pt.motif + ". Dépointez l'ensemble si ce n'est pas le cas."})
    # Opérations non identifiées.
    attente = [b for b in nb if s.classements.get(b.id, {}).get("compte") == "4711"]
    if attente:
        out.append({"type": "attente", "banque": [b.id for b in attente], "compta": [],
                    "titre": f"{len(attente)} opération(s) bancaire(s) non identifiée(s)",
                    "explication": "Elles iraient au compte d'attente 4711 : précisez le vrai compte, ou pointez-les "
                    "si l'écriture existe déjà en comptabilité sous un autre montant ou une autre date."})
    return out


# ── Écritures à passer ──────────────────────────────────────────────────────
def libelle_periode(debut: date | None, fin: date | None) -> str:
    if not debut or not fin:
        return ""
    if (debut.year, debut.month) == (fin.year, fin.month):
        return f"{MOIS_COURTS[fin.month - 1]} {fin:%y}"
    return f"{MOIS_COURTS[debut.month - 1]}-{MOIS_COURTS[fin.month - 1]} {fin:%y}"


def ecritures(s: Session, p: Parametres | None = None) -> list[dict]:
    """Regroupe les lignes « à comptabiliser » par compte : une écriture équilibrée par catégorie."""
    nb, _ = non_pointees(s)
    groupes: dict[tuple[str, str, str], list[Ligne]] = {}
    for ligne in nb:
        c = s.classements.get(ligne.id, {})
        if c.get("action") != "a_comptabiliser":
            continue
        cle = (c.get("compte") or "471", c.get("libelle") or c.get("categorie", ""), c.get("categorie", ""))
        groupes.setdefault(cle, []).append(ligne)
    for a in ecarts_frais(s, p or Parametres()):
        groupes.setdefault((a["compte"], a["libelle_compte"], a["categorie"]), []).append(
            Ligne(id=a["id"], cote="banque", date=a["date"], libelle=a["libelle"], debit=-a["flux"]))
    out = []
    banque = s.compte.compte_comptable or s.compta.numero_compte or "521"
    periode = libelle_periode(s.debut, s.fin).upper()
    for (compte, libelle, categorie), lignes in sorted(groupes.items()):
        total = sum((ligne.flux for ligne in lignes), ZERO)
        lib = f"{libelle} {periode}".strip().upper()
        if total < 0:
            mouvements = [{"compte": compte, "libelle": lib, "debit": -total, "credit": ZERO},
                          {"compte": banque, "libelle": lib, "debit": ZERO, "credit": -total}]
        else:
            mouvements = [{"compte": banque, "libelle": lib, "debit": total, "credit": ZERO},
                          {"compte": compte, "libelle": lib, "debit": ZERO, "credit": total}]
        out.append({"date": s.fin, "journal": s.compte.journal, "categorie": categorie, "libelle": lib,
                    "montant": abs(total), "lignes": [ligne.id for ligne in lignes], "mouvements": mouvements,
                    "detail": [{"id": ligne.id, "date": ligne.date, "libelle": ligne.libelle, "montant": abs(ligne.flux)}
                               for ligne in lignes]})
    return out


# ── Contrôles ───────────────────────────────────────────────────────────────
def controles(s: Session, p: Parametres) -> list[dict]:
    res: list[dict] = []

    def ajoute(code, titre, statut, message):
        res.append({"code": code, "titre": titre, "statut": statut, "message": message})

    dec = DECIMALES.get(s.compte.devise or s.banque.devise, 2)
    f = lambda v: fmt_montant(v, dec)  # noqa: E731

    # C1/C2 : continuité avec l'état précédent validé.
    if s.precedent:
        for code, cote, rel, cle in (("C1", "banque", s.banque, "solde_banque"), ("C2", "comptabilité", s.compta, "solde_compta")):
            attendu = Decimal(str(s.precedent.get(cle))) if s.precedent.get(cle) is not None else None
            if attendu is None or rel.solde_ouverture is None:
                ajoute(code, f"Continuité du solde d'ouverture ({cote})", "info", "Solde d'ouverture non comparable.")
            elif abs(rel.solde_ouverture - attendu) <= Decimal("0.01"):
                ajoute(code, f"Continuité du solde d'ouverture ({cote})", "ok",
                       f"Le solde d'ouverture {f(rel.solde_ouverture)} est égal au solde du rapprochement précédent "
                       f"({fmt_date(lire_date(s.precedent.get('fin')))}).")
            elif arrondi(rel.solde_ouverture, dec) == arrondi(attendu, dec):
                ajoute(code, f"Continuité du solde d'ouverture ({cote})", "ok",
                       f"Le solde d'ouverture {fmt_montant(rel.solde_ouverture, 2)} est égal, à l'arrondi près, au "
                       f"solde du rapprochement précédent {f(attendu)} (décimales tenues en comptabilité).")
            else:
                ajoute(code, f"Continuité du solde d'ouverture ({cote})", "erreur",
                       f"Solde d'ouverture {f(rel.solde_ouverture)} ≠ solde du rapprochement précédent {f(attendu)}.")
    else:
        ajoute("C1", "Continuité avec le rapprochement précédent", "info",
               "Premier rapprochement de ce compte dans Easy Rappro : saisissez les soldes du dernier état validé "
               "dans « Rapprochement précédent » pour activer ce contrôle.")

    # C3/C4 : cohérence interne des documents.
    for code, nom, rel in (("C3", "relevé bancaire", s.banque), ("C4", "extrait comptable", s.compta)):
        propres = [ligne for ligne in rel.lignes if not ligne.id.startswith("R")]
        flux = sum((ligne.flux for ligne in propres), ZERO)
        if rel.solde_ouverture is None or rel.solde_cloture is None:
            ajoute(code, f"Cohérence du {nom}", "alerte", "Solde d'ouverture ou de clôture introuvable.")
        elif abs(rel.solde_ouverture + flux - rel.solde_cloture) <= Decimal("0.01"):
            ajoute(code, f"Cohérence du {nom}", "ok",
                   f"Ouverture {f(rel.solde_ouverture)} + mouvements {f(flux)} = clôture {f(rel.solde_cloture)}.")
        else:
            ajoute(code, f"Cohérence du {nom}", "erreur",
                   f"Ouverture {f(rel.solde_ouverture)} + mouvements {f(flux)} ≠ clôture {f(rel.solde_cloture)} : "
                   "une ligne est manquante ou mal lue.")
        td = sum((ligne.debit for ligne in propres), ZERO)
        tc = sum((ligne.credit for ligne in propres), ZERO)
        if rel.total_debit_annonce is not None and rel.total_credit_annonce is not None:
            ok = abs(td - rel.total_debit_annonce) <= Decimal("0.01") and abs(tc - rel.total_credit_annonce) <= Decimal("0.01")
            ajoute(code + "b", f"Totaux du {nom}", "ok" if ok else "erreur",
                   f"Débits {f(td)} / crédits {f(tc)} " + ("conformes aux totaux imprimés." if ok else
                   f"différents des totaux imprimés ({f(rel.total_debit_annonce)} / {f(rel.total_credit_annonce)})."))
        corrigees = [ligne for ligne in propres if ligne.a_verifier]
        if corrigees:
            ajoute(code + "c", f"Qualité de lecture du {nom}", "alerte",
                   f"{len(corrigees)} ligne(s) corrigée(s) ou incertaine(s) : à vérifier (repérées en orange).")
        elif rel.methode == "pdf-ocr":
            deduites = sum(1 for ligne in propres if ligne.date_deduite)
            ajoute(code + "c", f"Qualité de lecture du {nom}", "ok",
                   "Document scanné lu par OCR ; chaque ligne est confirmée par le solde courant."
                   + (f" {deduites} date(s) d'opération rognée(s) au scan ont été déduites (montants confirmés)."
                      if deduites else ""))

    # C5 : même compte des deux côtés.
    nb_b = re.sub(r"\D", "", s.banque.numero_compte or "")
    lien = re.sub(r"\D", "", s.compta.intitule or "")
    if nb_b and lien and (nb_b in lien or lien in nb_b):
        ajoute("C5", "Correspondance des comptes", "ok",
               f"L'extrait comptable {s.compta.numero_compte} se rapporte bien au compte bancaire {s.banque.numero_compte}.")
    elif s.compte.numero_bancaire or s.compte.compte_comptable:
        ajoute("C5", "Correspondance des comptes", "ok" if nb_b in (s.compte.numero_bancaire or nb_b) else "alerte",
               f"{s.compte.intitule or ('Compte ' + s.compte.numero_bancaire)} ↔ {s.compte.compte_comptable}.")

    # C6 : périodes.
    if s.banque.debut and s.compta.debut and s.banque.fin and s.compta.fin and \
            (s.banque.debut != s.compta.debut or s.banque.fin != s.compta.fin):
        ajoute("C6", "Périodes couvertes", "alerte",
               f"Relevé du {fmt_date(s.banque.debut)} au {fmt_date(s.banque.fin)}, extrait du "
               f"{fmt_date(s.compta.debut)} au {fmt_date(s.compta.fin)}.")
    else:
        ajoute("C6", "Périodes couvertes", "ok", f"Période du {fmt_date(s.debut)} au {fmt_date(s.fin)}.")
    hors = [ligne for ligne in s.banque.lignes + s.compta.lignes if not ligne.id.startswith("R") and ligne.date
            and s.debut and s.fin and not (s.debut <= ligne.date <= s.fin)]
    if hors:
        ajoute("C6b", "Opérations hors période", "alerte", f"{len(hors)} opération(s) datée(s) hors de la période.")

    # C7 : doublons probables.
    vus: dict = {}
    doublons = 0
    for ligne in s.banque.lignes + s.compta.lignes:
        cle = (ligne.cote, ligne.date, ligne.flux, compact(ligne.libelle))
        doublons += cle in vus
        vus[cle] = 1
    ajoute("C7", "Doublons", "alerte" if doublons else "ok",
           f"{doublons} doublon(s) probable(s) à vérifier." if doublons else "Aucun doublon détecté.")

    # C8 : équilibre final.
    e = etat(s, p)
    if e["statut"] == "equilibre":
        ajoute("C8", "Équilibre du rapprochement", "ok", "Le solde comptable rapproché est égal au solde bancaire rapproché.")
    elif e["statut"] == "arrondi":
        herite = e["ecart_ouverture"] is not None and abs(e["ecart_ouverture"] - e["ecart"]) <= Decimal("0.01")
        ajoute("C8", "Équilibre du rapprochement", "alerte",
               f"Écart résiduel de {fmt_montant(e['ecart'], 2)} (arrondi). "
               + ("Il existait déjà à l'ouverture : il vient des décimales tenues en comptabilité."
                  if herite else "À solder par une écriture d'arrondi."))
    else:
        ajoute("C8", "Équilibre du rapprochement", "erreur",
               f"Écart non justifié de {f(e['ecart'])} : pointer manuellement ou compléter les écritures.")

    # C9 : suspens anciens.
    anciens = [lid for lid, c in s.classements.items() if c.get("ancien")]
    if anciens:
        ajoute("C9", "Suspens anciens", "alerte",
               f"{len(anciens)} opération(s) en suspens depuis plus de {p.jours_suspens_ancien} jours.")
    probables = [lid for lid, c in s.classements.items() if c.get("jumelle")]
    if probables:
        ajoute("C11", "Correspondances probables non pointées", "erreur",
               f"{len(probables)} opération(s) bancaire(s) ont le même montant qu'une écriture comptable non pointée "
               "(dates éloignées) : vérifiez et pointez-les manuellement pour éviter une double comptabilisation.")
    a_identifier = [lid for lid, c in s.classements.items() if c.get("compte") == "4711" and c.get("action") == "a_comptabiliser"]
    if a_identifier:
        ajoute("C10", "Opérations à identifier", "alerte",
               f"{len(a_identifier)} opération(s) bancaire(s) imputée(s) en compte d'attente 4711 : précisez le compte.")
    return res


# ── Explications ────────────────────────────────────────────────────────────
def explication(s: Session, p: Parametres) -> list[str]:
    e = etat(s, p)
    dec = e["decimales"]
    devise = s.compte.devise or s.banque.devise or ""

    def f(v):
        return f"{fmt_montant(v, dec)} {devise}".strip()

    nb, nc = non_pointees(s)
    ecr = ecritures(s, p)
    txt = [
        f"Rapprochement du compte {s.compte.intitule or s.banque.numero_compte} "
        f"(compte comptable {s.compte.compte_comptable or s.compta.numero_compte}) pour la période du "
        f"{fmt_date(s.debut)} au {fmt_date(s.fin)}.",
        f"Le relevé bancaire présente {len(s.banque.lignes)} opérations et un solde de {f(e['banque']['solde'])} ; "
        f"l'extrait comptable présente {len(s.compta.lignes)} écritures et un solde de {f(e['compta']['solde'])}.",
        f"{len(s.pointages)} correspondances ont été établies automatiquement ou validées, soit un taux de pointage "
        f"de {str(e['taux_pointage']).replace('.', ',')} %.",
    ]
    if nb:
        par_cat: dict[str, list[Ligne]] = {}
        for ligne in nb:
            par_cat.setdefault(s.classements.get(ligne.id, {}).get("categorie", "Non classé"), []).append(ligne)
        details = "; ".join(f"{cat} : {len(ls)} opération(s) pour {f(sum((x.montant for x in ls), ZERO))}"
                            for cat, ls in par_cat.items())
        txt.append(f"{len(nb)} opération(s) figurent à la banque mais pas encore en comptabilité — {details}.")
    inclus = ecarts_frais(s, p)
    if inclus:
        txt.append(f"{len(inclus)} paiement(s) ont été débités par la banque frais compris : les frais retenus "
                   f"({f(sum((-a['flux'] for a in inclus), ZERO))}) sont à comptabiliser.")
    if ecr:
        txt.append("Écritures à passer : " + "; ".join(
            f"{x['libelle']} — débit {x['mouvements'][0]['compte']} / crédit {x['mouvements'][1]['compte']} "
            f"pour {f(x['montant'])}" for x in ecr) + ".")
    if nc:
        txt.append(f"{len(nc)} écriture(s) comptable(s) ne sont pas encore passées à la banque (suspens) pour "
                   f"{f(sum((x.flux for x in nc), ZERO))} ; elles seront reportées sur le rapprochement suivant.")
    if e["statut"] == "equilibre":
        txt.append(f"Après ces régularisations, le solde comptable rapproché ({f(e['compta']['solde_rapproche'])}) est égal "
                   f"au solde bancaire rapproché ({f(e['banque']['solde_rapproche'])}) : le rapprochement est équilibré.")
    elif e["statut"] == "arrondi":
        txt.append(f"Après régularisations, il subsiste un écart d'arrondi de {fmt_montant(e['ecart'], 2)} {devise} "
                   f"(solde comptable {fmt_montant(e['compta']['solde_rapproche'], 2)} ; solde bancaire "
                   f"{fmt_montant(e['banque']['solde_rapproche'], 2)}). Le rapprochement est équilibré à l'unité.")
    else:
        txt.append(f"Un écart de {f(e['ecart'])} reste à justifier avant validation.")
    return txt


# ── Ajustements utilisateur ─────────────────────────────────────────────────
def pointer_manuellement(s: Session, banque: list[str], compta: list[str], p: Parametres,
                         frais: bool = False) -> Pointage:
    idx = s.index()
    total_b = sum((idx[i].flux for i in banque), ZERO)
    total_c = sum((idx[i].flux for i in compta), ZERO)
    deja = {i for pt in s.pointages for i in pt.banque + pt.compta}
    if set(banque + compta) & deja:
        raise ValueError("Une des lignes est déjà pointée : dépointez-la d'abord.")
    if not banque or not compta:
        raise ValueError("Sélectionnez au moins une ligne de chaque côté.")
    avec_frais = frais and total_b != total_c
    pt = Pointage(_id(), banque, compta, "frais" if avec_frais else "manuel", 100.0, total_b - total_c,
                  ("Pointage manuel, différence en frais bancaires" if avec_frais else "Pointage manuel")
                  + (f" ({total_b - total_c})" if total_b != total_c else ""))
    s.pointages.append(pt)
    lettrer(s)
    classer(s, p)
    s.trace("pointage manuel", lettrage=pt.code, banque=banque, compta=compta, ecart=str(pt.ecart))
    return pt


def est_manuel(pt: Pointage) -> bool:
    """Pointage fait par l'utilisateur (y compris « avec frais ») : conservé quand on relance l'automatique."""
    return pt.mode == "manuel" or pt.motif.startswith("Pointage manuel")


def depointer(s: Session, pointage_id: str, p: Parametres) -> None:
    """Dépointe un ensemble, désigné par son identifiant ou son code de lettrage."""
    vise = next((pt for pt in s.pointages if pointage_id in (pt.id, pt.code)), None)
    if vise is None:
        raise ValueError(f"Lettrage {pointage_id} introuvable.")
    s.pointages = [pt for pt in s.pointages if pt is not vise]
    classer(s, p)
    s.trace("dépointage", lettrage=vise.code, banque=vise.banque, compta=vise.compta)


def reclasser(s: Session, ligne_id: str, p: Parametres, **champs) -> None:
    c = s.classements.setdefault(ligne_id, {})
    c.update({k: v for k, v in champs.items() if v is not None})
    c["manuel"] = True
    s.trace("reclassement", ligne=ligne_id, **{k: v for k, v in champs.items() if v is not None})


def relancer(s: Session, p: Parametres) -> None:
    anciens = list(s.pointages)
    manuels = [pt for pt in s.pointages if est_manuel(pt)]
    s.pointages = pointer(s.banque.lignes, s.compta.lignes, p, manuels)
    classer(s, p)
    regrouper_frais(s, p)
    lettrer(s, anciens)
    classer(s, p)
    s.trace("relance du pointage automatique")


CHAMPS_LIGNE = ("date", "date_valeur", "libelle", "reference", "piece", "debit", "credit")


def _document(s: Session, cote: str) -> Releve:
    if cote not in ("banque", "compta"):
        raise ValueError("Côté inconnu : banque ou compta.")
    return s.banque if cote == "banque" else s.compta


def _valeurs_ligne(champs: dict) -> dict:
    v: dict = {}
    for k in CHAMPS_LIGNE:
        if k not in champs:
            continue
        brut = champs[k]
        if k in ("date", "date_valeur"):
            d = lire_date(brut) if brut not in (None, "") else None
            if brut not in (None, "") and d is None:
                raise ValueError(f"Date illisible : {brut}")
            v[k] = d
        elif k in ("debit", "credit"):
            m = lire_montant(str(brut)) if brut not in (None, "") else ZERO
            if m is None or m < 0:
                raise ValueError(f"Montant illisible : {brut}")
            v[k] = m
        else:
            v[k] = str(brut or "").strip()
    return v


def _liberer(s: Session, lid: str) -> list[str]:
    """Retire les pointages qui contiennent la ligne (ils reposaient sur l'ancienne valeur)."""
    defaits = [pt for pt in s.pointages if lid in pt.banque + pt.compta]
    s.pointages = [pt for pt in s.pointages if pt not in defaits]
    return [pt.code for pt in defaits]


def modifier_ligne(s: Session, lid: str, champs: dict, p: Parametres) -> Ligne:
    """Correction d'une ligne mal lue. Une ligne confirmée sans changement est seulement marquée vérifiée."""
    ligne = s.index().get(lid)
    if ligne is None:
        raise ValueError(f"Ligne {lid} introuvable.")
    v = _valeurs_ligne(champs)
    if ("debit" in v or "credit" in v) and v.get("debit", ligne.debit) > 0 and v.get("credit", ligne.credit) > 0:
        raise ValueError("Une ligne porte un débit ou un crédit, pas les deux.")
    avant = {k: en_json(getattr(ligne, k)) for k in v if getattr(ligne, k) != v[k]}
    for k in avant:
        setattr(ligne, k, v[k])
    ligne.verifiee = True
    if not avant:
        s.trace("ligne confirmée", ligne=lid)
        return ligne
    ligne.alertes = [a for a in ligne.alertes if a.startswith("reporté")] + [
        "corrigée à la main (avant : " + ", ".join(f"{k} {x}" for k, x in avant.items()) + ")"]
    defaits = _liberer(s, lid) if {"debit", "credit", "date", "date_valeur"} & avant.keys() else []
    s.trace("correction de ligne", ligne=lid, avant=avant,
            apres={k: en_json(getattr(ligne, k)) for k in avant}, lettrages_defaits=defaits)
    if defaits:
        relancer(s, p)
    else:
        classer(s, p)
    return ligne


def changer_exemplaire(s: Session, cote: str, index: int, p: Parametres) -> None:
    """Le PDF contenait plusieurs versions du document (grand livre avant / après régularisation) : l'utilisateur
    choisit celle à rapprocher. Les lignes de ce côté changent : leurs pointages et classements sont refaits."""
    from .importers.disposition import reparer_par_solde

    doc = _document(s, cote)
    if not 0 <= index < len(doc.exemplaires):
        raise ValueError("Exemplaire inconnu.")
    if index == doc.exemplaire_retenu:
        return
    v = doc.exemplaires[index]
    dec = lambda x: Decimal(str(x)) if x is not None else None  # noqa: E731
    reportes = [ligne for ligne in doc.lignes if ligne.id.startswith("R")]
    anciens_ids = {ligne.id for ligne in doc.lignes if not ligne.id.startswith("R")}
    doc.lignes = reportes + [ligne_depuis_json(x) for x in v["lignes"]]
    doc.pages = list(v["pages"])
    doc.solde_ouverture, doc.solde_cloture = dec(v.get("ouverture")), dec(v.get("cloture"))
    doc.total_debit_annonce, doc.total_credit_annonce = dec(v.get("total_debit")), dec(v.get("total_credit"))
    avant = doc.exemplaires[doc.exemplaire_retenu]["pages"]
    doc.exemplaire_retenu = index
    temp = Releve(cote=doc.cote, fichier=doc.fichier, lignes=[x for x in doc.lignes if not x.id.startswith("R")],
                  solde_ouverture=doc.solde_ouverture, solde_cloture=doc.solde_cloture)
    reparer_par_solde(temp)
    # Solde non imprimé (grand livre) : la réparation le recalcule sur la copie de travail ; on le reporte.
    doc.solde_ouverture, doc.solde_cloture = temp.solde_ouverture, temp.solde_cloture
    s.pointages = [pt for pt in s.pointages if not (set(pt.banque + pt.compta) & anciens_ids)]
    for lid in anciens_ids:
        s.classements.pop(lid, None)
    report_ouverture(s, p)
    relancer(s, p)
    s.trace("exemplaire changé", cote=cote, avant=f"p.{', p.'.join(map(str, avant))}",
            apres=f"p.{', p.'.join(map(str, v['pages']))}")


def confirmer_lignes(s: Session, ids: list[str]) -> int:
    """Confirmation en lot : l'utilisateur atteste avoir comparé ces lignes à la pièce. Une seule trace."""
    idx = s.index()
    faites = [lid for lid in ids if lid in idx and not idx[lid].verifiee]
    for lid in faites:
        idx[lid].verifiee = True
    if faites:
        s.trace("lignes confirmées", lignes=faites)
    return len(faites)


def ajouter_ligne(s: Session, cote: str, champs: dict, p: Parametres) -> Ligne:
    """Ligne oubliée par la lecture (illisible, page manquante)."""
    doc = _document(s, cote)
    v = _valeurs_ligne(champs)
    if not v.get("date"):
        raise ValueError("La date est obligatoire.")
    if bool(v.get("debit", ZERO)) == bool(v.get("credit", ZERO)):
        raise ValueError("Indiquez soit un débit, soit un crédit.")
    prefixe = "MB" if cote == "banque" else "MC"
    n = 1 + max((int(x.id[2:]) for x in doc.lignes if x.id.startswith(prefixe) and x.id[2:].isdigit()), default=0)
    ligne = Ligne(id=f"{prefixe}{n}", cote=cote, date=v["date"], libelle=v.get("libelle", ""),  # type: ignore[arg-type]
                  debit=v.get("debit", ZERO), credit=v.get("credit", ZERO), date_valeur=v.get("date_valeur"),
                  reference=v.get("reference", ""), piece=v.get("piece", ""), verifiee=True,
                  alertes=["ajoutée à la main"])
    doc.lignes.append(ligne)
    doc.lignes.sort(key=lambda x: (x.id.startswith("R") is False, x.date or date.min))
    s.trace("ajout de ligne", ligne=ligne.id, cote=cote, **{k: en_json(x) for k, x in v.items()})
    relancer(s, p)
    return ligne


def supprimer_ligne(s: Session, lid: str, p: Parametres) -> None:
    """Ligne fantôme (pied de page, état lu par erreur). La suppression est tracée avec ses valeurs."""
    ligne = s.index().get(lid)
    if ligne is None:
        raise ValueError(f"Ligne {lid} introuvable.")
    doc = _document(s, ligne.cote)
    doc.lignes = [x for x in doc.lignes if x.id != lid]
    defaits = _liberer(s, lid)
    s.classements.pop(lid, None)
    s.trace("suppression de ligne", ligne=lid, valeurs={k: en_json(getattr(ligne, k)) for k in CHAMPS_LIGNE},
            lettrages_defaits=defaits)
    relancer(s, p)


def modifier_soldes(s: Session, cote: str, champs: dict) -> None:
    """Solde d'ouverture ou de clôture mal lu (ou introuvable) sur un document."""
    doc = _document(s, cote)
    avant, apres = {}, {}
    for k in ("solde_ouverture", "solde_cloture"):
        if k in champs:
            v = lire_montant(str(champs[k])) if champs[k] not in (None, "") else None
            if champs[k] not in (None, "") and v is None:
                raise ValueError(f"Montant illisible : {champs[k]}")
            if v != getattr(doc, k):
                avant[k], apres[k] = en_json(getattr(doc, k)), en_json(v)
                setattr(doc, k, v)
    if avant:
        s.trace("correction de solde", cote=cote, avant=avant, apres=apres)


def suspens_pour_suite(s: Session) -> dict:
    """Ce qui est reporté sur la période suivante."""
    nb, nc = non_pointees(s)
    report_b = [ligne for ligne in nb if s.classements.get(ligne.id, {}).get("action") != "ignorer"]
    e_b = s.banque.solde_cloture
    passees = sum((x.flux for x in nb if s.classements.get(x.id, {}).get("action") == "a_comptabiliser"), ZERO)
    # Les écritures passées à la date de fin modifient le solde d'ouverture comptable de la période suivante.
    passees += sum((a["flux"] for a in ecarts_frais(s, Parametres())), ZERO)  # frais inclus, comptabilisés
    e_c = (s.compta.solde_cloture or ZERO) + passees
    return {"fin": s.fin, "solde_banque": e_b, "solde_compta": e_c,
            "suspens_banque": [en_json(x) for x in report_b if s.classements.get(x.id, {}).get("action") != "a_comptabiliser"],
            "suspens_compta": [en_json(x) for x in nc]}


# ── (Dé)sérialisation ───────────────────────────────────────────────────────
def ligne_depuis_json(d: dict) -> Ligne:
    return Ligne(
        id=d["id"], cote=d["cote"], date=lire_date(d.get("date")), libelle=d.get("libelle", ""),
        debit=Decimal(str(d.get("debit") or 0)), credit=Decimal(str(d.get("credit") or 0)),
        date_valeur=lire_date(d.get("date_valeur")), reference=d.get("reference", ""), piece=d.get("piece", ""),
        solde=Decimal(str(d["solde"])) if d.get("solde") is not None else None, confiance=d.get("confiance", 1.0),
        alertes=list(d.get("alertes", [])), page=d.get("page"), source=d.get("source", ""),
        verifiee=bool(d.get("verifiee", False)),
    )


def releve_depuis_json(d: dict) -> Releve:
    dec = lambda v: Decimal(str(v)) if v is not None else None  # noqa: E731
    return Releve(
        cote=d["cote"], fichier=d["fichier"], lignes=[ligne_depuis_json(x) for x in d.get("lignes", [])],
        numero_compte=d.get("numero_compte", ""), intitule=d.get("intitule", ""), devise=d.get("devise", ""),
        debut=lire_date(d.get("debut")), fin=lire_date(d.get("fin")), solde_ouverture=dec(d.get("solde_ouverture")),
        solde_cloture=dec(d.get("solde_cloture")), total_debit_annonce=dec(d.get("total_debit_annonce")),
        total_credit_annonce=dec(d.get("total_credit_annonce")), alertes=list(d.get("alertes", [])),
        empreinte=d.get("empreinte", ""), methode=d.get("methode", ""), pages=list(d.get("pages", [])),
        notes=list(d.get("notes", [])), rotations={str(k): int(v) for k, v in (d.get("rotations") or {}).items()},
        exemplaires=list(d.get("exemplaires", [])), exemplaire_retenu=int(d.get("exemplaire_retenu", 0)),
    )


def session_en_json(s: Session) -> dict:
    return en_json({
        "id": s.id, "compte": asdict(s.compte), "banque": s.banque, "compta": s.compta, "debut": s.debut, "fin": s.fin,
        "precedent": s.precedent, "pointages": [asdict(pt) for pt in s.pointages], "classements": s.classements,
        "journal": s.journal, "statut": s.statut, "cree_le": s.cree_le, "valide_le": s.valide_le,
        "valide_par": s.valide_par, "note": s.note, "version": s.version, "lettrage_suivant": s.lettrage_suivant,
    })


def session_depuis_json(d: dict) -> Session:
    s = Session(
        id=d["id"], compte=Compte(**d["compte"]), banque=releve_depuis_json(d["banque"]),
        compta=releve_depuis_json(d["compta"]), debut=lire_date(d.get("debut")), fin=lire_date(d.get("fin")),
        precedent=d.get("precedent"), classements=d.get("classements", {}), journal=d.get("journal", []),
        statut=d.get("statut", "brouillon"), cree_le=d.get("cree_le", ""), valide_le=d.get("valide_le", ""),
        valide_par=d.get("valide_par", ""), note=d.get("note", ""), version=d.get("version", ""),
    )
    s.pointages = [Pointage(**{**pt, "ecart": Decimal(str(pt.get("ecart", 0)))}) for pt in d.get("pointages", [])]
    s.lettrage_suivant = int(d.get("lettrage_suivant", 0))
    lettrer(s)  # brouillons antérieurs à la 1.2.3 : codes attribués à la lecture
    return s


def vue_complete(s: Session, p: Parametres) -> dict:
    """Tout ce dont l'interface et les rapports ont besoin, en un objet JSON."""
    return {
        "session": session_en_json(s),
        "etat": en_json(etat(s, p)),
        "controles": controles(s, p),
        "ecritures": en_json(ecritures(s, p)),
        "explication": explication(s, p),
        "analyse_ecart": en_json(analyse_ecart(s, p)),
    }
