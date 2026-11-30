"""Point d'entrée unique de l'import : tout format → liste de relevés normalisés et contrôlés."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from ..modeles import Cote, Releve
from .disposition import reparer_par_solde

EXTENSIONS = {".pdf", ".csv", ".txt", ".xlsx", ".xlsm", ".ofx"}  # .xls (Excel 97) : réenregistrer en .xlsx


def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def lire_fichier(chemin: str | Path, indice: Cote | None = None,
                 progression: Callable[[int, int], None] | None = None) -> list[Releve]:
    chemin = Path(chemin)
    ext = chemin.suffix.lower()
    if ext == ".pdf":
        from .pdf import lire_pdf

        releves = lire_pdf(str(chemin), indice, progression=progression)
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
    return releves
