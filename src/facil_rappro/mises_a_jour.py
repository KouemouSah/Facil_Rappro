"""Mises à jour automatiques depuis les releases GitHub (si la machine est connectée).

Aucune donnée n'est envoyée : seule l'API publique des releases est interrogée, sans identifiant.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from . import EDITEUR, __version__

API = f"https://api.github.com/repos/{EDITEUR['depot']}/releases/latest"


def _tuple(v: str) -> tuple[int, ...]:
    out = []
    for x in v.lstrip("vV").split("-")[0].split("."):
        try:
            out.append(int(x))
        except ValueError:
            out.append(0)
    return tuple(out)


def verifier(timeout: float = 4.0) -> dict:
    if os.environ.get("FACIL_RAPPRO_SANS_MAJ"):
        return {"disponible": False, "version": __version__, "message": "Vérification désactivée."}
    try:
        req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                  "User-Agent": f"Facil_Rappro/{__version__}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - URL fixe en https
            rel = json.load(r)
    except Exception as e:
        return {"disponible": False, "version": __version__, "hors_ligne": True,
                "message": f"Vérification impossible (hors ligne ?) : {type(e).__name__}"}
    derniere = rel.get("tag_name", "")
    installateur = next((a for a in rel.get("assets", []) if a["name"].lower().endswith(".exe")), None)
    sommes = next((a for a in rel.get("assets", []) if a["name"] == "SHA256SUMS.txt"), None)
    dispo = bool(derniere) and _tuple(derniere) > _tuple(__version__)
    return {"disponible": dispo, "version": __version__, "derniere": derniere.lstrip("v"),
            "notes": rel.get("body", "")[:4000], "url": rel.get("html_url", ""),
            "installateur": installateur["browser_download_url"] if installateur else "",
            "nom_installateur": installateur["name"] if installateur else "",
            "sommes": sommes["browser_download_url"] if sommes else "",
            "message": f"Version {derniere.lstrip('v')} disponible." if dispo else "Vous utilisez la dernière version."}


def telecharger_et_installer() -> dict:
    info = verifier(timeout=8)
    if not info.get("disponible") or not info.get("installateur"):
        return {"ok": False, "message": info.get("message", "Aucune mise à jour.")}
    if sys.platform != "win32":
        return {"ok": False, "message": "Installation automatique disponible sous Windows uniquement.", **info}
    cible = Path(tempfile.gettempdir()) / f"Facil_Rappro_Setup_{info['derniere']}.exe"
    req = urllib.request.Request(info["installateur"], headers={"User-Agent": f"Facil_Rappro/{__version__}"})
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310
        contenu = r.read()
    # Intégrité : l'empreinte doit figurer dans SHA256SUMS.txt publié avec la release.
    if not info.get("sommes"):
        return {"ok": False, "message": "Mise à jour refusée : empreintes SHA-256 absentes de la release."}
    req = urllib.request.Request(info["sommes"], headers={"User-Agent": f"Facil_Rappro/{__version__}"})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        attendues = {ligne.split()[-1]: ligne.split()[0].lower() for ligne in r.read().decode().splitlines() if ligne.strip()}
    if attendues.get(info["nom_installateur"]) != hashlib.sha256(contenu).hexdigest():
        return {"ok": False, "message": "Mise à jour refusée : l'empreinte de l'installateur ne correspond pas."}
    cible.write_bytes(contenu)
    # L'installateur ferme l'application, met à jour puis la relance.
    subprocess.Popen([str(cible), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"], close_fds=True)
    return {"ok": True, "message": "Mise à jour en cours : l'application va redémarrer."}
