"""Hooks MkDocs du site Facil_Rappro (repris de l'outillage doc-projet, sans étape de construction séparée).

1. `:lucide-nom:` devient l'icône SVG elle-même, y compris dans les blocs HTML (l'extension emoji ne les traite pas).
   Une icône absente fait échouer la construction.
2. Chaque diagramme Mermaid devient agrandissable (assets/extra.js lit la source conservée à côté du rendu).
3. Le module « offline » de Material charge un petit script depuis unpkg : il est servi depuis assets/.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from mkdocs.exceptions import PluginError

ICONES = Path(__file__).parent / ".icons" / "lucide"
_ICONE = re.compile(r":lucide-([a-z0-9-]+):")
_DIAGRAMME = re.compile(r'<pre class="mermaid"><code>(.*?)</code></pre>', re.DOTALL)
SHIM_DISTANT = "https://unpkg.com/iframe-worker/shim"


def on_page_markdown(markdown, page, config, files):
    if ":lucide-" not in markdown:
        return markdown

    def svg(m: re.Match) -> str:
        fichier = ICONES / f"{m.group(1)}.svg"
        if not fichier.exists():
            raise PluginError(f"{page.file.src_path} : icône Lucide absente « {m.group(1)} »")
        contenu = fichier.read_text(encoding="utf-8").replace("<svg ", '<svg aria-hidden="true" ', 1)
        return f'<span class="twemoji">{contenu.strip()}</span>'

    return _ICONE.sub(svg, markdown)


def on_post_page(output, page, config):
    def envelopper(m: re.Match) -> str:
        source = html.unescape(m.group(1))
        if "</script" in source.lower():
            raise PluginError(f"{page.file.src_path} : un diagramme contient « </script »")
        return (f'<figure class="diagramme">{m.group(0)}'
                f'<script type="text/plain" class="diagramme__source">{source}</script>'
                '<figcaption class="diagramme__legende">'
                '<button type="button" class="diagramme__agrandir">Agrandir le diagramme</button>'
                '</figcaption></figure>')

    output = _DIAGRAMME.sub(envelopper, output)
    if SHIM_DISTANT in output:
        profondeur = page.file.dest_uri.count("/")
        output = output.replace(SHIM_DISTANT, "../" * profondeur + "assets/iframe-worker-shim.js")
    return output


def on_post_template(output_content, template_name, config):
    """Pages hors Markdown (404.html) : même localisation du script hors ligne (à la racine du site)."""
    return output_content.replace(SHIM_DISTANT, "assets/iframe-worker-shim.js")
