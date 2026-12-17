"""Point d'entrée unique de l'import : tout format → liste de relevés normalisés et contrôlés."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path

from .. import journal as J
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
        elif dates and r.fin is not None and max(dates) > r.fin:
            # « du … au … » lu dans un libellé (« AGIOS DU 01/08 AU 31/08 ») plutôt que dans l'en-tête, rogné ou
            # illisible : la période couvre au moins toutes les opérations lues.
            r.alertes.append("Période lue incomplète : étendue jusqu'à la dernière opération.")
            r.fin = max(dates)
        journaliser_document(chemin.name, r)
    return releves


def journaliser_document(nom: str, r: Releve) -> None:
    """Bilan d'un document lu : ce qui servira au rapprochement, et où la lecture est douteuse.
    Montants seulement en diagnostic détaillé (voir journal.py)."""
    debits = sum(ligne.debit for ligne in r.lignes)
    credits = sum(ligne.credit for ligne in r.lignes)
    flux = sum(ligne.flux for ligne in r.lignes)
    if r.solde_ouverture is None or r.solde_cloture is None:
        coherence = "NON VÉRIFIABLE (solde d'ouverture ou de clôture introuvable)"
    elif abs(r.solde_ouverture + flux - r.solde_cloture) <= 0.01:
        coherence = "conforme"
    else:
        coherence = f"ÉCART{J.montant(r.solde_ouverture + flux - r.solde_cloture)} (ligne manquante ou mal lue)"
    annonces = ""
    if r.total_debit_annonce is not None or r.total_credit_annonce is not None:
        ok = (r.total_debit_annonce in (None, debits)) and (r.total_credit_annonce in (None, credits))
        annonces = (f" ; totaux imprimés{J.montant(r.total_debit_annonce)}{' /' if J.detaille() else ''}"
                    f"{J.montant(r.total_credit_annonce)} : {'conformes' if ok else 'DIFFÉRENTS'}")
    lu = lambda v: f"lu{J.montant(v)}" if v is not None else "INTROUVABLE"  # noqa: E731
    douteuses = [ligne for ligne in r.lignes if ligne.a_verifier]
    deduites = sum(1 for ligne in r.lignes if ligne.date_deduite and not ligne.a_verifier)
    JOURNAL.info("%s → %s %s, du %s au %s, %d lignes (%d à vérifier, %d date(s) déduite(s)) ; solde d'ouverture %s, "
                 "de clôture %s%s ; ouverture + mouvements = clôture : %s%s", nom,
                 "relevé" if r.cote == "banque" else "extrait comptable", J.compte(r.numero_compte),
                 r.debut, r.fin, len(r.lignes), len(douteuses), deduites, lu(r.solde_ouverture), lu(r.solde_cloture),
                 f" ; débits{J.montant(debits)}, crédits{J.montant(credits)}" if J.detaille() else "",
                 coherence, annonces)
    for ligne in douteuses[:30]:
        JOURNAL.info("%s → ligne %s du %s (p.%s) : %s", nom, ligne.id, ligne.date, ligne.page,
                     J.texte("; ".join(ligne.alertes)))
    if len(douteuses) > 30:
        JOURNAL.info("%s → … et %d autre(s) ligne(s) à vérifier", nom, len(douteuses) - 30)
    for alerte in r.alertes:
        JOURNAL.warning("%s → %s", nom, J.texte(alerte))
