"""Hooks propres à l'aide intégrée (mkdocs-aide.yml).

1. Les liens vers les documents projet, absents de l'aide, deviennent des liens vers le site public
   (l'application les ouvre dans le navigateur par défaut) ; « index.md » devient l'accueil de l'aide.
2. Un index.html redirige vers aide.html (le logo de l'en-tête pointe vers la racine).
"""

from __future__ import annotations

import re
from pathlib import Path

PUBLIC = "https://kouemousah.github.io/Facil_Rappro/documentation/"
_LIEN = re.compile(r"\]\(((?:0[0-8]|1[12])-[a-z0-9-]+)\.md(#[^)]*)?\)")


def on_page_markdown(markdown, page, config, files):
    markdown = _LIEN.sub(lambda m: f"]({PUBLIC}{m.group(1)}.html{m.group(2) or ''})", markdown)
    return re.sub(r"\]\(index\.md(#[^)]*)?\)", lambda m: f"](aide.md{m.group(1) or ''})", markdown)


def on_post_build(config):
    Path(config["site_dir"], "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=aide.html">'
        '<title>Aide</title><a href="aide.html">Aide</a>', encoding="utf-8")
