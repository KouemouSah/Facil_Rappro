"""Met la version à jour partout où elle est écrite (une seule commande avant une release).

    python scripts/changer_version.py 1.2.0

Fichiers : __init__.py (source de vérité), installateur Inno Setup, manifeste .mcpb, sites MkDocs (documentation et
aide), bandeaux des pages d'accueil, liens de téléchargement du README.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
REMPLACEMENTS = [
    ("src/facil_rappro/__init__.py", r'__version__ = "[^"]+"', '__version__ = "{v}"'),
    ("packaging/installateur.iss", r'#define Version "[^"]+"', '#define Version "{v}"'),
    ("packaging/mcpb/manifest.json", r'"version": "[^"]+"', '"version": "{v}"'),
    ("mkdocs.yml", r'version_doc: "[^"]+"', 'version_doc: "{v}"'),
    ("mkdocs-aide.yml", r'version_doc: "[^"]+"', 'version_doc: "{v}"'),
    ("docs/index.md", r"version \d+\.\d+\.\d+</span>", "version {v}</span>"),
    ("docs/aide.md", r"version \d+\.\d+\.\d+</span>", "version {v}</span>"),
    ("README.md", r"Version \*\*\d+\.\d+\.\d+\*\*", "Version **{v}**"),
    ("README.md", r"download/v\d+\.\d+\.\d+/", "download/v{v}/"),
    ("README.md", r"Setup_\d+\.\d+\.\d+\.exe", "Setup_{v}.exe"),
    ("README.md", r"facil-rappro-\d+\.\d+\.\d+\.mcpb", "facil-rappro-{v}.mcpb"),
]


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        print(__doc__)
        return 2
    v = sys.argv[1]
    for fichier, motif, gabarit in REMPLACEMENTS:
        p = R / fichier
        texte, n = re.subn(motif, gabarit.format(v=v), p.read_text(encoding="utf-8"))
        if not n:
            print(f"!! motif absent dans {fichier} : {motif}")
            return 1
        p.write_text(texte, encoding="utf-8")
        print(f"{fichier} : {n} remplacement(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
