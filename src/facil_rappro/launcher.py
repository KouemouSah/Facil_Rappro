"""Lanceur : démarre le serveur local, ouvre l'interface en fenêtre d'application, s'arrête quand on la ferme."""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__

PORT_PREFERE = 8765
TAILLE_MAX_JOURNAL = 5 * 1024 * 1024  # au-delà, l'ancien journal est conservé en .1 et un nouveau commence


def configurer_journal() -> None:
    """Journal horodaté (durées de lecture par page, par fichier, rapprochement) sur la sortie d'erreur, qui est le
    fichier facil_rappro.log dans l'exécutable fenêtré. Aucune donnée comptable n'y est écrite : noms de fichiers,
    nombres de lignes et durées seulement."""
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, force=True,
                        format="%(asctime)s %(levelname)s %(name)s — %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
# Arrêt du serveur. Windows et Edge endorment une fenêtre inactive (réduite, veille, onglet en sommeil) : ses
# minuteries ne tournent plus et le « signe de vie » cesse. S'arrêter après 90 s de silence laissait donc une
# fenêtre ouverte, mais sans serveur : pages blanches. Désormais, la fenêtre annonce sa fermeture (« au revoir ») ;
# le serveur s'arrête FERMETURE_GRACE secondes après, sauf si une requête arrive entre-temps (rechargement, autre
# fenêtre). Le silence seul n'arrête le serveur qu'au bout d'INACTIVITE_MAX (fenêtre disparue sans prévenir).
INACTIVITE_MAX = 12 * 3600
FERMETURE_GRACE = 20


def doit_s_arreter(etat: dict, maintenant: float) -> bool:
    if etat["adieu"] is not None and maintenant - etat["adieu"] >= FERMETURE_GRACE:
        return True
    return etat["vu"] and maintenant - etat["t"] > INACTIVITE_MAX


def _port_libre(prefere: int) -> int:
    for port in (prefere, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("Aucun port local disponible")


def _deja_lance(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=1) as r:  # noqa: S310
            return "version" in json.load(r)
    except Exception:
        return False


def ouvrir_fenetre(url: str) -> None:
    """Fenêtre d'application sans barre d'adresse (Edge ou Chrome), sinon navigateur par défaut."""
    if os.environ.get("FACIL_RAPPRO_SANS_FENETRE"):
        return
    candidats = []
    if sys.platform == "win32":
        for base in (os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("PROGRAMFILES", ""),
                     os.environ.get("LOCALAPPDATA", "")):
            candidats += [Path(base) / "Microsoft/Edge/Application/msedge.exe",
                          Path(base) / "Google/Chrome/Application/chrome.exe"]
    else:
        candidats += [Path(p) for p in (shutil.which("google-chrome") or "", shutil.which("chromium") or "",
                                        shutil.which("microsoft-edge") or "") if p]
    for exe in candidats:
        if exe and exe.exists():
            subprocess.Popen([str(exe), f"--app={url}", "--window-size=1440,900"], close_fds=True)
            return
    webbrowser.open(url)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="facil-rappro", description="Easy Rappro by Facil — rapprochement bancaire local")
    ap.add_argument("--port", type=int, default=int(os.environ.get("FACIL_RAPPRO_PORT", PORT_PREFERE)))
    ap.add_argument("--espace", help="Dossier de l'espace de travail (défaut : Documents/Facil_Rappro)")
    ap.add_argument("--sans-fenetre", action="store_true", help="Ne pas ouvrir l'interface (serveur seul)")
    ap.add_argument("--permanent", action="store_true", help="Ne pas s'arrêter quand l'interface est fermée")
    ap.add_argument("--version", action="version", version=f"Easy Rappro by Facil {__version__}")
    args = ap.parse_args(argv)
    if sys.stdout is None or sys.stderr is None:
        # Exécutable fenêtré (sans console) : les sorties vont dans un journal local.
        from .journal import chemin_journal

        journal = chemin_journal()
        journal.parent.mkdir(parents=True, exist_ok=True)
        try:
            if journal.exists() and journal.stat().st_size > TAILLE_MAX_JOURNAL:
                journal.replace(journal.with_suffix(".log.1"))
        except OSError:  # journal verrouillé : on continue d'écrire dans l'actuel
            pass
        flux = open(journal, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stdout or flux
        sys.stderr = sys.stderr or flux

    configurer_journal()
    if sys.platform == "win32":
        from .systeme import desactiver_bridage_energetique

        logging.getLogger("facil_rappro").info("Bridage énergétique Windows désactivé : %s",
                                               "oui" if desactiver_bridage_energetique() else "non (API indisponible)")

    if _deja_lance(args.port):
        if not args.sans_fenetre:
            ouvrir_fenetre(f"http://127.0.0.1:{args.port}/")
        return

    import uvicorn

    from .api import creer_app
    from .espace import Espace

    espace = Espace(Path(args.espace) if args.espace else None)
    app = creer_app(espace)
    dernier_signe = {"t": time.time(), "vu": False, "adieu": None}

    @app.middleware("http")
    async def signe_de_vie(request, call_next):
        reponse = await call_next(request)
        if reponse.status_code == 403:  # requête refusée (page étrangère) : ni signe de vie, ni adieu
            return reponse
        if request.url.path == "/api/au-revoir":
            dernier_signe["adieu"] = time.time()
        else:
            dernier_signe["t"] = time.time()
            dernier_signe["vu"] = True
            dernier_signe["adieu"] = None  # rechargement ou nouvelle fenêtre : on reste
        return reponse

    port = _port_libre(args.port)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    serveur = uvicorn.Server(config)

    def surveiller():
        while not serveur.should_exit:
            time.sleep(2)
            if doit_s_arreter(dernier_signe, time.time()):
                logging.getLogger("facil_rappro").info(
                    "Arrêt : %s", "fenêtre fermée" if dernier_signe["adieu"] else "aucune activité depuis 12 h")
                serveur.should_exit = True

    if not args.permanent and not args.sans_fenetre:
        threading.Thread(target=surveiller, daemon=True).start()
    if not args.sans_fenetre:
        threading.Timer(1.0, ouvrir_fenetre, args=(f"http://127.0.0.1:{port}/",)).start()
    print(f"Easy Rappro {__version__} — http://127.0.0.1:{port}/  (espace : {espace.racine})", flush=True)
    serveur.run()


if __name__ == "__main__":
    main()
