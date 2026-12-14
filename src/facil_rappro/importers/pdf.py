"""Lecture des PDF : texte natif si présent, sinon OCR local (RapidOCR). Pages pivotées et inclinées gérées."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from functools import lru_cache
from statistics import median

from ..modeles import Cote, Releve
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
)

DPI_OCR = 200
PAGES_IGNOREES = ("etatderapprochement", "impressiondespieces", "criteresdetri")


class OcrIndisponible(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _moteur_ocr():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as e:  # pragma: no cover - dépend de l'installation
        raise OcrIndisponible("Le module OCR (rapidocr-onnxruntime) n'est pas installé.") from e
    return RapidOCR()


def _ocr_image(pix) -> list[Mot]:
    import numpy as np

    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
    res, _ = _moteur_ocr()(img)
    mots = []
    for boite, texte, conf in res or []:
        xs = [p[0] for p in boite]
        ys = [p[1] for p in boite]
        m = Mot(str(texte), min(xs), min(ys), max(xs), max(ys), float(conf))
        m.angle = math.atan2(boite[1][1] - boite[0][1], boite[1][0] - boite[0][0])  # type: ignore[attr-defined]
        mots.append(m)
    return mots


def _verticaux(mots: list[Mot]) -> float:
    longs = [m for m in mots if len(m.texte) >= 4]
    if not longs:
        return 0.0
    return sum(1 for m in longs if (m.y1 - m.y0) > 1.5 * (m.x1 - m.x0)) / len(longs)


def mots_page(page, ocr: bool) -> tuple[list[Mot], str]:
    """Mots positionnés d'une page, redressés. Retourne (mots, méthode)."""
    import pymupdf

    natifs = [Mot(w[4], w[0], w[1], w[2], w[3]) for w in page.get_text("words")]
    if len(natifs) >= 15:
        # Page en mode paysage pivotée : PyMuPDF donne déjà les coordonnées dans le sens de lecture.
        return natifs, "pdf-texte"
    if not ocr:
        return [], "vide"
    zoom = DPI_OCR / 72
    mots = _redresse(_ocr_image(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))))
    if _verticaux(mots) > 0.4:
        # Page scannée de côté (ex. grand livre en paysage) : on essaie les deux quarts de tour et on garde
        # celui dont l'en-tête se lit dans le bon sens (colonne Date à gauche des montants).
        candidats = []
        for rot in (90, 270):
            essai = _redresse(_ocr_image(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom).prerotate(rot))))
            candidats.append((_score_orientation(essai), essai))
        candidats.sort(key=lambda c: c[0], reverse=True)
        if candidats[0][0] > 0:
            mots = candidats[0][1]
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



def lire_pdf(chemin: str, indice: Cote | None = None, ocr: bool = True,
             progression: Callable[[int, int], None] | None = None) -> list[Releve]:
    """Un PDF peut contenir plusieurs documents (ex. relevé + grand livre) : on regroupe les pages par nature."""
    import pymupdf

    doc = pymupdf.open(chemin)
    releves: list[Releve] = []
    courant: Releve | None = None
    entete_prec: EnTete | None = None
    for num, page in enumerate(doc, start=1):
        if progression:
            progression(num, len(doc))
        mots, methode = mots_page(page, ocr)
        if not mots:
            continue
        rangs = rangees(mots)
        texte = "\n".join(" ".join(m.texte for m in r) for r in rangs)
        if any(k in compact(texte) for k in PAGES_IGNOREES):
            continue  # état de rapprochement déjà établi, impression de pièce : pas des sources
        entete = detecter_entete(rangs)
        nature = nature_page(texte, entete)
        if entete is None:
            # Page de garde, critères d'édition, ou suite sans en-tête répété.
            if courant is not None and entete_prec is not None and nature in (None, courant.cote):
                # L'ordonnée de l'en-tête de la page précédente ne vaut rien ici : la première opération de
                # la page peut se trouver plus haut. On part du report de solde s'il existe, sinon du haut.
                report = next((r for r in rangs if re.search(r"report|soldeau|anciensolde", compact(
                    " ".join(m.texte for m in r)))), None)
                y_depart = (min(m.y0 for m in report) - 1) if report else float("-inf")
                entete = EnTete(y=y_depart, colonnes=dict(entete_prec.colonnes))
            else:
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
    return [r for r in releves if r.lignes]
