"""Lecture des PDF : texte natif si présent, sinon OCR local (RapidOCR). Pages pivotées et inclinées gérées."""

from __future__ import annotations

import logging
import math
import os
import re
import sys
import time
from collections.abc import Callable
from functools import lru_cache
from statistics import median

from rapidfuzz import fuzz

from .. import journal as J
from ..modeles import Cote, Releve, en_json
from ..texte import compact
from .disposition import (
    EnTete,
    Mot,
    detecter_entete,
    extraire_lignes,
    metadonnees,
    nature_page,
    rangees,
    redresser,
    reparer_par_solde,
)

DPI_OCR = 200
DPI_RELECTURE = 300  # seconde lecture d'une page dont le solde courant ne suit pas
DPI_ORIENTATION = 100  # détection seule, pour savoir si la page est couchée : 4 fois moins de pixels
JOURNAL = logging.getLogger("facil_rappro.lecture")
PAGES_IGNOREES = ("etatderapprochement", "impressiondespieces", "criteresdetri")


def page_ignoree(texte: str) -> bool:
    """État déjà établi, impression de pièce, critères d'édition : pas des sources. Tolère les confusions d'OCR
    (« RAPPR0CHEMENT » avec un zéro)."""
    t = compact(texte)
    return any(k in t or fuzz.partial_ratio(k, t) >= 90 for k in PAGES_IGNOREES)


class OcrIndisponible(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _moteur_ocr():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as e:  # pragma: no cover - dépend de l'installation
        raise OcrIndisponible("Le module OCR (rapidocr-onnxruntime) n'est pas installé.") from e
    n = fils_ocr()
    JOURNAL.info("Moteur OCR : %s", f"{n} fils de calcul" if n else "réglage par défaut")
    if n is None:
        return RapidOCR()
    try:
        return RapidOCR(intra_op_num_threads=n)
    except Exception:  # version du moteur sans ce réglage : réglage par défaut
        return RapidOCR()


def fils_ocr(logiques: int | None = None, systeme: str = sys.platform) -> int | None:
    """Fils de calcul du moteur OCR. Par défaut, ONNX Runtime prend tous les cœurs logiques ; sur un processeur
    hybride (cœurs performants + efficaces), les cœurs lents retardent tous les autres. Mesuré sous Windows sur
    un Core Ultra 7 155H (22 fils logiques), 4 pages scannées : 46 à 60 s avec tous les fils, 27 à 31 s avec 8.
    Sous Linux, l'ordonnanceur répartit bien : brider ralentit (17,9 s → 23,8 s). None = réglage du moteur."""
    if systeme != "win32":
        return None
    logiques = logiques or os.cpu_count() or 4
    return max(1, min(8, logiques // 2))


def _ocr_image(pix) -> list[Mot]:
    import numpy as np

    return _ocr_image_brute(np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3])


def _ocr_image_brute(img) -> list[Mot]:
    res, _ = _moteur_ocr()(img)
    mots = []
    for boite, texte, conf in res or []:
        xs = [p[0] for p in boite]
        ys = [p[1] for p in boite]
        m = Mot(str(texte), min(xs), min(ys), max(xs), max(ys), float(conf))
        m.angle = math.atan2(boite[1][1] - boite[0][1], boite[1][0] - boite[0][0])  # type: ignore[attr-defined]
        mots.append(m)
    return mots


def _image(page, dpi: int, rotation: int = 0):
    import numpy as np
    import pymupdf

    m = pymupdf.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=m.prerotate(rotation) if rotation else m)
    return np.ascontiguousarray(np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3])


def _page_couchee(page) -> bool | None:
    """Page scannée de côté ? Détection de texte seule (sans reconnaissance), à basse résolution : ~5 fois moins
    coûteux qu'un OCR complet. None si le moteur n'expose pas sa détection (on retombe sur l'ancienne méthode)."""
    moteur = _moteur_ocr()
    detecteur = getattr(moteur, "text_det", None) or getattr(moteur, "text_detector", None)
    if detecteur is None:
        return None
    try:
        boites, _ = detecteur(_image(page, DPI_ORIENTATION))
    except Exception:  # API interne du moteur : jamais bloquant
        return None
    longues = []
    for b in boites if boites is not None else []:
        xs, ys = [p[0] for p in b], [p[1] for p in b]
        larg, haut = max(xs) - min(xs), max(ys) - min(ys)
        if max(larg, haut) > 30:
            longues.append(haut > 1.5 * larg)
    return bool(longues) and sum(longues) / len(longues) > 0.4


def _orientation_sure(mots: list[Mot]) -> bool:
    """L'en-tête du tableau se lit à l'endroit : colonne Date à gauche des montants."""
    if _verticaux(mots) > 0.4:
        return False
    entete = detecter_entete(rangees(mots))
    if entete is None:
        return False
    nums = [entete.centre(c) for c in entete.colonnes if c in ("debit", "credit", "solde", "solde_debit", "montant")]
    return bool(nums) and entete.centre("date") < min(nums)


def _a_l_envers(mots: list[Mot]) -> bool:
    """Page scannée tête-bêche : le moteur remet chaque mot à l'endroit, mais leurs positions restent en miroir,
    si bien que l'en-tête se lit de droite à gauche (montants à gauche de la colonne Date)."""
    entete = detecter_entete(rangees(mots))
    if entete is None or "date" not in entete.colonnes:
        return False
    nums = [entete.centre(c) for c in entete.colonnes
            if c in ("debit", "credit", "solde", "solde_debit", "solde_credit", "montant")]
    return bool(nums) and entete.centre("date") > max(nums)


def _verticaux(mots: list[Mot]) -> float:
    longs = [m for m in mots if len(m.texte) >= 4]
    if not longs:
        return 0.0
    return sum(1 for m in longs if (m.y1 - m.y0) > 1.5 * (m.x1 - m.x0)) / len(longs)


def _ocr(page, rotation: int, memo: dict, dpi: int = DPI_OCR) -> list[Mot]:
    memo["passes"] = memo.get("passes", 0) + 1
    mots = _redresse(_ocr_image_brute(_image(page, dpi, rotation)))
    if dpi != DPI_OCR:
        # Coordonnées ramenées à l'échelle habituelle : une page relue en haute résolution transmet ses colonnes
        # à la page suivante (sans en-tête), lue, elle, à DPI_OCR.
        k = DPI_OCR / dpi
        for m in mots:
            m.x0, m.y0, m.x1, m.y1 = m.x0 * k, m.y0 * k, m.x1 * k, m.y1 * k
    return mots


def ruptures(mots: list[Mot]) -> tuple[int, int] | None:
    """(ruptures du solde courant, lignes) d'une page lue, après réparation par le solde : une rupture est une ligne
    dont le montant ne fait toujours pas passer du solde précédent au sien. None si la page n'a pas de tableau ou pas de solde courant."""
    rangs = rangees(mots)
    entete = detecter_entete(rangs)
    if entete is None:
        return None
    texte = "\n".join(" ".join(m.texte for m in r) for r in rangs)
    lignes, info = extraire_lignes(rangs, entete, nature_page(texte, entete) or "banque", 0, "X")
    if not any(ligne.solde is not None for ligne in lignes):
        return None
    # Ruptures que la réparation par le solde courant ne sait pas résoudre : seules celles-là justifient une relecture.
    essai = Releve(cote=nature_page(texte, entete) or "banque", fichier="", lignes=lignes,
                   solde_ouverture=info.get("ouverture"))
    reparer_par_solde(essai)
    # Un montant corrigé et confirmé par la ligne suivante est sûr ; un solde écrasé ou une ligne incertaine ne
    # l'est pas : c'est là que le scan a été mal lu sans que les soldes permettent de trancher.
    # Un solde écrasé que la ligne suivante confirme (elle repart du solde recalculé sans alerte) est sûr aussi.
    douteuse = [any(a.startswith(("solde corrigé", "ligne incertaine")) for a in x.alertes) for x in lignes]
    n = sum(1 for i, d in enumerate(douteuse)
            if d and (i + 1 == len(lignes) or lignes[i + 1].alertes or lignes[i + 1].solde is None))
    return n, len(lignes)


def relire_si_incoherente(page, mots: list[Mot], memo: dict) -> tuple[list[Mot], str]:
    """Page scannée dont le solde courant ne suit pas : relue une fois en plus haute résolution, et l'on garde
    la lecture qui a le moins de ruptures (à égalité, le plus de lignes). Coûte une passe OCR, et seulement
    sur une page fautive."""
    q = ruptures(mots)
    if not q or q[0] == 0:
        return mots, ""
    autre = _ocr(page, memo.get("rotation_page", 0), memo, DPI_RELECTURE)
    q2 = ruptures(autre)
    if q2 and (q2[0], -q2[1]) < (q[0], -q[1]):
        return autre, f"relue à {DPI_RELECTURE} dpi : {q[0]} rupture(s) du solde → {q2[0]}"
    return mots, f"relue à {DPI_RELECTURE} dpi sans amélioration ({q[0]} rupture(s) du solde)"


def _quarts_de_tour(page, memo: dict) -> list[Mot] | None:
    """Page couchée : on lit d'abord dans le sens qui a réussi à la page précédente, et l'on s'arrête dès que
    l'en-tête se lit à l'endroit. Sinon, on garde le meilleur des deux quarts de tour."""
    prefere = memo.get("rotation") if memo.get("rotation") in (90, 270) else 90
    candidats = []
    for rot in (prefere, 360 - prefere):
        essai = _ocr(page, rot, memo)
        if _orientation_sure(essai) or page_ignoree(" ".join(m.texte for m in essai)):
            memo["rotation"] = rot
            return essai
        candidats.append((_score_orientation(essai), rot, essai))
    score, rot, mots = max(candidats, key=lambda c: c[0])
    if score > 0:
        memo["rotation"] = rot
        return mots
    return None


def mots_page(page, ocr: bool, memo: dict | None = None) -> tuple[list[Mot], str]:
    """Mots positionnés d'une page, redressés. Retourne (mots, méthode).

    `memo` est partagé entre les pages d'un même document : sens de rotation retenu, nombre de passes OCR.
    """
    memo = {} if memo is None else memo
    memo["passes"], memo["rotation_page"] = 0, 0
    natifs = [Mot(w[4], w[0], w[1], w[2], w[3]) for w in page.get_text("words")]
    if len(natifs) >= 15:
        # Page en mode paysage pivotée : PyMuPDF donne déjà les coordonnées dans le sens de lecture.
        return natifs, "pdf-texte"
    if not ocr:
        return [], "vide"
    if _page_couchee(page):
        mots = _quarts_de_tour(page, memo)
        if mots is not None:
            memo["rotation_page"] = memo["rotation"]
            return mots, "pdf-ocr"
    mots = _ocr(page, 0, memo)
    if _verticaux(mots) > 0.4:
        # Détection préalable indisponible ou trompée : même traitement, après coup.
        tournes = _quarts_de_tour(page, memo)
        if tournes is not None:
            memo["rotation_page"] = memo["rotation"]
            mots = tournes
    elif _a_l_envers(mots):
        retourne = _ocr(page, 180, memo)
        if _score_orientation(retourne) > _score_orientation(mots):
            memo["rotation_page"] = 180
            mots = retourne
    return mots, "pdf-ocr"


def _redresse(mots: list[Mot]) -> list[Mot]:
    angles = [getattr(m, "angle", 0.0) for m in mots if (m.x1 - m.x0) > 80]
    angle = median(angles) if angles else 0.0
    return redresser(mots, angle) if abs(angle) < 0.15 else mots


def _score_orientation(mots: list[Mot]) -> float:
    if _verticaux(mots) > 0.4:
        return 0.0
    entete = detecter_entete(rangees(mots))
    score = sum(m.conf for m in mots) / 100
    if entete:
        score += len(entete.colonnes)
        nums = [entete.centre(c) for c in entete.colonnes if c in ("debit", "credit", "solde", "solde_debit")]
        if nums and entete.centre("date") < min(nums):
            score += 10
    return score



def _signature(lignes: list, n: int = 3) -> tuple:
    return tuple((ligne.date, ligne.flux) for ligne in lignes[:n])


def un_seul_exemplaire(r: Releve, infos_pages: dict, notes: list[str], nom: str) -> None:
    """Un même document imprimé plusieurs fois dans le PDF (grand livre avant et après les écritures de
    régularisation, copie jointe à chaque état) : ses écritures seraient comptées deux ou trois fois. Une page qui
    recommence par les mêmes premières écritures que le début du document ouvre un nouvel exemplaire. On garde
    le plus complet (le dernier à égalité), et l'on note les pages écartées."""
    pages = sorted({ligne.page for ligne in r.lignes if ligne.page is not None})
    if len(pages) < 2:
        return
    par_page = {p: [ligne for ligne in r.lignes if ligne.page == p] for p in pages}
    debut = _signature(par_page[pages[0]])
    if len(debut) < 2:
        return
    exemplaires: list[list[int]] = [[pages[0]]]
    for p in pages[1:]:
        if _signature(par_page[p], len(debut)) == debut:
            exemplaires.append([p])
        else:
            exemplaires[-1].append(p)
    if len(exemplaires) < 2:
        return
    taille = [sum(len(par_page[p]) for p in ex) for ex in exemplaires]
    garde = max(range(len(exemplaires)), key=lambda i: (taille[i], i))
    retenu = exemplaires[garde]
    ecartes = [p for i, ex in enumerate(exemplaires) if i != garde for p in ex]
    nature = "relevé bancaire" if r.cote == "banque" else "extrait comptable"
    differents = sorted({taille[i] for i in range(len(exemplaires))})
    note = (f"{len(exemplaires)} exemplaires du même {nature} dans le fichier : p.{', p.'.join(map(str, retenu))} "
            f"retenue(s) ({taille[garde]} lignes), p.{', p.'.join(map(str, ecartes))} écartée(s)"
            + (" — les exemplaires diffèrent : vérifiez que la version retenue est la bonne"
               if len(differents) > 1 else " (copies identiques)"))
    notes.append(note)
    if len(differents) > 1:
        r.alertes.append(note)
    JOURNAL.warning("%s : %s", nom, note)
    prefixe = "B" if r.cote == "banque" else "C"

    def variante(ex: list[int]) -> dict:
        lignes = [ligne for p in ex for ligne in par_page[p]]
        for i, ligne in enumerate(lignes, start=1):
            ligne.id = f"{prefixe}{i}"
        infos = [infos_pages.get((id(r), p), {}) for p in ex]
        v = {"pages": list(ex), "lignes": lignes,
             "ouverture": next((i["ouverture"] for i in infos if "ouverture" in i), r.solde_ouverture),
             "cloture": next((i["cloture"] for i in reversed(infos) if "cloture" in i), None),
             "total_debit": None, "total_credit": None}
        for i in infos:
            for tot in i.get("totaux", []):
                v["total_debit"] = tot.get("debit", v["total_debit"])
                v["total_credit"] = tot.get("credit", v["total_credit"])
        return v

    variantes = [variante(ex) for ex in exemplaires]
    retenue = variantes[garde]
    r.lignes, r.pages = retenue["lignes"], retenue["pages"]
    r.solde_ouverture, r.solde_cloture = retenue["ouverture"], retenue["cloture"]
    r.total_debit_annonce, r.total_credit_annonce = retenue["total_debit"], retenue["total_credit"]
    if len(differents) > 1:
        # Versions différentes (avant / après régularisation) : gardées pour que l'utilisateur puisse choisir.
        r.exemplaires = [{**v, "lignes": [en_json(x) for x in v["lignes"]]} for v in variantes]
        r.exemplaire_retenu = garde


def lire_pdf(chemin: str, indice: Cote | None = None, ocr: bool = True,
             progression: Callable[[int, int], None] | None = None) -> list[Releve]:
    """Un PDF peut contenir plusieurs documents (ex. relevé + grand livre) : on regroupe les pages par nature."""
    import pymupdf

    # Le document est toujours refermé : sous Windows, un PDF resté ouvert ne peut plus être retiré ni déplacé.
    with pymupdf.open(chemin) as doc:
        return _lire_pages(doc, chemin, indice, ocr, progression)


def _lire_pages(doc, chemin: str, indice: Cote | None, ocr: bool,
                progression: Callable[[int, int], None] | None) -> list[Releve]:
    nom = str(chemin).replace("\\", "/").rsplit("/", 1)[-1]
    releves: list[Releve] = []
    courant: Releve | None = None
    entete_prec: EnTete | None = None
    memo: dict = {}
    notes: list[str] = []
    rotations: dict[str, int] = {}
    infos_pages: dict[tuple[int, int], dict] = {}
    debut_doc = time.perf_counter()
    for num, page in enumerate(doc, start=1):
        if progression:
            progression(num, len(doc))
        t0 = time.perf_counter()
        mots, methode = mots_page(page, ocr, memo)
        relecture = ""
        if methode == "pdf-ocr" and mots:
            mots, relecture = relire_si_incoherente(page, mots, memo)
        rotations[str(num)] = memo.get("rotation_page", 0)
        JOURNAL.info("%s p.%d/%d : %s, %d mots, rotation %d°, %d passe(s) OCR, %.1f s", nom, num, len(doc), methode,
                     len(mots), memo.get("rotation_page", 0), memo.get("passes", 0), time.perf_counter() - t0)
        if relecture:
            JOURNAL.info("%s p.%d : %s", nom, num, relecture)
            notes.append(f"p.{num} {relecture}")
        if not mots:
            notes.append(f"p.{num} vide (aucun texte)")
            continue
        rangs = rangees(mots)
        texte = "\n".join(" ".join(m.texte for m in r) for r in rangs)
        debut_txt = " ".join(m.texte for m in rangs[0])[:60] if rangs else ""
        if page_ignoree(texte):
            JOURNAL.info("%s p.%d : ignorée — état déjà établi, impression de pièce ou critères d'édition%s",
                         nom, num, f" (« {debut_txt} »)" if J.detaille() else "")
            notes.append(f"p.{num} ignorée : état déjà établi, impression de pièce ou critères d'édition")
            continue  # état de rapprochement déjà établi, impression de pièce : pas des sources
        entete = detecter_entete(rangs)
        nature = nature_page(texte, entete)
        suite = ""
        if entete is None:
            # Page de garde, critères d'édition, ou suite sans en-tête répété.
            if courant is not None and entete_prec is not None and nature in (None, courant.cote):
                # L'ordonnée de l'en-tête de la page précédente ne vaut rien ici : la première opération de
                # la page peut se trouver plus haut. On part du report de solde s'il existe, sinon du haut.
                report = next((r for r in rangs if re.search(r"report|soldeau|anciensolde", compact(
                    " ".join(m.texte for m in r)))), None)
                y_depart = (min(m.y0 for m in report) - 1) if report else float("-inf")
                entete = EnTete(y=y_depart, colonnes=dict(entete_prec.colonnes))
                suite = " (sans en-tête : colonnes de la page précédente, lecture depuis " + (
                    "le report de solde)" if report else "le haut de la page)")
            else:
                JOURNAL.info("%s p.%d : ignorée — aucun en-tête de tableau reconnu%s", nom, num,
                             f" (« {debut_txt} »)" if J.detaille() else "")
                notes.append(f"p.{num} ignorée : aucun tableau d'opérations reconnu")
                continue
        cote: Cote = nature or indice or "banque"
        if courant is None or courant.cote != cote:
            courant = Releve(cote=cote, fichier=chemin, methode=methode)
            releves.append(courant)
            meta = metadonnees(texte, cote)
            courant.debut, courant.fin = meta.get("debut"), meta.get("fin")
            courant.devise = meta.get("devise", "")
            courant.numero_compte = meta.get("numero_compte") or meta.get("compte_bancaire", "")
            if cote == "compta" and meta.get("compte_bancaire"):
                courant.intitule = f"Banque n° {meta['compte_bancaire']}"
        prefixe = "B" if cote == "banque" else "C"
        lignes, info = extraire_lignes(rangs, entete, cote, num, prefixe, depart=len(courant.lignes))
        infos_pages[(id(courant), num)] = info
        for ligne in lignes:
            ligne.source = chemin
        courant.lignes.extend(lignes)
        courant.pages.append(num)
        if "ouverture" in info and courant.solde_ouverture is None and len(courant.lignes) == len(lignes):
            courant.solde_ouverture = info["ouverture"]
        if "cloture" in info:
            courant.solde_cloture = info["cloture"]
        for tot in info.get("totaux", []):
            if "debit" in tot:
                courant.total_debit_annonce = tot["debit"]
            if "credit" in tot:
                courant.total_credit_annonce = tot["credit"]
        entete_prec = entete
        nature_txt = "relevé bancaire" if cote == "banque" else "extrait comptable"
        if not lignes:
            notes.append(f"p.{num} : tableau de {nature_txt} reconnu, mais aucune opération lue")
        for brut in info.get("non_lues", []):
            courant.alertes.append(f"p.{num} : rangée chiffrée non interprétée, à vérifier : « {brut[:90]} »")
            JOURNAL.warning("%s p.%d : rangée chiffrée non interprétée — « %s »", nom, num, J.texte(brut[:90]))
        JOURNAL.info("%s p.%d : %s%s — colonnes %s — %d ligne(s)%s%s%s", nom, num,
                     "relevé bancaire" if cote == "banque" else "extrait comptable", suite,
                     ", ".join(entete.colonnes), len(lignes),
                     f", solde d'ouverture lu{J.montant(info['ouverture'])}" if "ouverture" in info else "",
                     f", solde de clôture lu{J.montant(info['cloture'])}" if "cloture" in info else "",
                     (", totaux imprimés lus" + (" : " + " ; ".join(", ".join(f"{k} {v}" for k, v in t.items())
                                                                  for t in info["totaux"]) if J.detaille() else ""))
                     if info.get("totaux") else "")
    out = [r for r in releves if r.lignes]
    for r in out:
        un_seul_exemplaire(r, infos_pages, notes, nom)
    for r in out:
        r.notes, r.rotations = list(notes), dict(rotations)
    JOURNAL.info("%s : %d page(s) lue(s) en %.1f s — %s", nom, len(doc), time.perf_counter() - debut_doc,
                 ", ".join(f"{r.cote} {len(r.lignes)} lignes" for r in out) or "aucun tableau reconnu")
    return out
