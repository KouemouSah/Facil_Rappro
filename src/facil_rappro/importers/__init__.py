"""Point d'entrée unique de l'import : tout format → liste de relevés normalisés et contrôlés."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path

from ..modeles import Cote, Releve
from .disposition import reparer_par_solde

# .xls (Excel 97) : réenregistrer en .xlsx. MT940 : .sta/.mt940/.940 (ou .txt au contenu MT940). CAMT.053 : .xml.
JOURNAL = logging.getLogger("facil_rappro.lecture")

EXTENSIONS = {".pdf", ".csv", ".txt", ".xlsx", ".xlsm", ".ofx", ".sta", ".mt940", ".940", ".xml"}


def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _est_mt940(chemin: Path) -> bool:
    from .mt940 import ressemble_mt940

    with open(chemin, "rb") as f:
        return ressemble_mt940(f.read(2048).decode("latin-1"))


def lire_fichier(chemin: str | Path, indice: Cote | None = None,
                 progression: Callable[[int, int], None] | None = None) -> list[Releve]:
    chemin = Path(chemin)
    ext = chemin.suffix.lower()
    if ext == ".pdf":
        from .pdf import lire_pdf

        releves = lire_pdf(str(chemin), indice, progression=progression)
    elif ext == ".xml":
        from .camt import lire_camt, ressemble_camt

        with open(chemin, "rb") as f:
            debut = f.read(4096)
        if not ressemble_camt(debut):
            raise ValueError(f"{chemin.name} : XML non reconnu (seuls les relevés ISO 20022 CAMT.052/053 sont lus).")
        releves = lire_camt(chemin, indice)
    elif ext in (".sta", ".mt940", ".940") or (ext == ".txt" and _est_mt940(chemin)):
        from .mt940 import lire_mt940

        releves = lire_mt940(chemin, indice)
    elif ext in EXTENSIONS:
        from .tableur import lire_tableur

        releves = lire_tableur(chemin, indice)
    else:
        raise ValueError(f"Format non pris en charge : {chemin.name}")
    h = empreinte(chemin)
    for r in releves:
        r.empreinte = h
        r.fichier = str(chemin)
        if indice and r.cote != indice:
            r.alertes.append(
                f"Déposé comme {'relevé bancaire' if indice == 'banque' else 'extrait comptable'}, "
                f"mais le contenu ressemble à un {'relevé bancaire' if r.cote == 'banque' else 'extrait comptable'}.")
        reparer_par_solde(r)
        dates = [ligne.date for ligne in r.lignes if ligne.date]
        if dates and r.debut is None:
            r.debut, r.fin = min(dates), max(dates)
        journaliser_document(chemin.name, r)
    return releves


def journaliser_document(nom: str, r: Releve) -> None:
    """Bilan d'un document lu : ce qui servira au rapprochement, et où la lecture est douteuse."""
    debits = sum(ligne.debit for ligne in r.lignes)
    credits = sum(ligne.credit for ligne in r.lignes)
    flux = sum(ligne.flux for ligne in r.lignes)
    if r.solde_ouverture is None or r.solde_cloture is None:
        coherence = "NON VÉRIFIABLE (solde d'ouverture ou de clôture introuvable)"
    elif abs(r.solde_ouverture + flux - r.solde_cloture) <= 0.01:
        coherence = "conforme"
    else:
        coherence = f"ÉCART de {r.solde_ouverture + flux - r.solde_cloture} (ligne manquante ou mal lue)"
    annonces = ""
    if r.total_debit_annonce is not None or r.total_credit_annonce is not None:
        ok = (r.total_debit_annonce in (None, debits)) and (r.total_credit_annonce in (None, credits))
        annonces = (f" ; totaux imprimés {r.total_debit_annonce} / {r.total_credit_annonce} : "
                    f"{'conformes' if ok else 'DIFFÉRENTS'}")
    JOURNAL.info("%s → %s %s, du %s au %s, %d lignes ; ouverture %s, clôture %s ; débits %s, crédits %s ; "
                 "ouverture + mouvements = clôture : %s%s", nom,
                 "relevé" if r.cote == "banque" else "extrait comptable", r.numero_compte or "(compte non lu)",
                 r.debut, r.fin, len(r.lignes), r.solde_ouverture, r.solde_cloture, debits, credits, coherence,
                 annonces)
    douteuses = [ligne for ligne in r.lignes if ligne.alertes]
    for ligne in douteuses[:30]:
        JOURNAL.info("%s → ligne %s du %s (p.%s) : %s", nom, ligne.id, ligne.date, ligne.page, "; ".join(ligne.alertes))
    if len(douteuses) > 30:
        JOURNAL.info("%s → … et %d autre(s) ligne(s) corrigée(s) ou incertaine(s)", nom, len(douteuses) - 30)
    for alerte in r.alertes:
        JOURNAL.warning("%s → %s", nom, alerte)
