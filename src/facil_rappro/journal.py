"""Niveau de détail du journal facil_rappro.log.

Par défaut, le journal décrit le **processus** : pages lues ou ignorées et pourquoi, colonnes reconnues, nombres de
lignes, cohérence conforme ou non, correspondances par mode, statut de l'écart, contrôles en anomalie. Il peut être
envoyé à l'éditeur pour un diagnostic sans exposer la comptabilité du client.

Le **diagnostic détaillé** (Paramètres) ajoute les montants : soldes, totaux, écart, opérations à identifier,
numéros de compte complets, début du texte des pages ignorées. À n'activer que le temps d'analyser un cas.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

_etat = {"detaille": False}
_NOMBRE = re.compile(r"(?<![\w/])[-−]?\d[\d \u00a0\u202f.,']{2,}\d(?![\w/])|(?<![\w/])\d{4,}(?![\w/])")


def chemin_journal() -> Path:
    """facil_rappro.log de l'exécutable fenêtré (en développement, la console tient lieu de journal)."""
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Facil_Rappro" / "facil_rappro.log"


def detaille() -> bool:
    return _etat["detaille"]


def regler(actif: bool) -> None:
    if actif == _etat["detaille"]:
        return
    _etat["detaille"] = bool(actif)
    logging.getLogger("facil_rappro").warning(
        "Diagnostic détaillé %s : le journal %s les montants (soldes, totaux, écarts, opérations).",
        "ACTIVÉ" if actif else "désactivé", "contient désormais" if actif else "ne contient plus")


def montant(v) -> str:
    """Un montant en diagnostic détaillé ; rien sinon (à utiliser dans une clause facultative)."""
    return f" {v}" if _etat["detaille"] else ""


def texte(s: str) -> str:
    """Texte libre (alerte, message de contrôle) : montants masqués hors diagnostic détaillé. Les dates restent."""
    return s if _etat["detaille"] else _NOMBRE.sub("•••", s)


def compte(numero: str | None) -> str:
    """Numéro de compte : complet en diagnostic détaillé, sinon ses 4 derniers chiffres."""
    if not numero:
        return "(compte non lu)"
    return numero if _etat["detaille"] or len(numero) <= 4 else "…" + numero[-4:]
