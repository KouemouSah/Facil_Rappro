"""Ouverture de dossiers et de liens dans le système (Explorateur, navigateur par défaut).

L'interface tourne dans une fenêtre Edge « application » : un dossier ouvert depuis le serveur s'affichait
derrière elle (Windows refuse le premier plan à un processus d'arrière-plan). On ramène donc la fenêtre de
l'Explorateur devant ; les liens externes, eux, partent dans le navigateur par défaut, jamais dans la fenêtre
de l'application (GitHub refuse d'y être affiché et la fenêtre n'a pas de bouton « Retour »).
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

SCHEMAS_AUTORISES = {"https", "http", "mailto"}


def desactiver_bridage_energetique() -> bool:
    """Windows 11 bride (« EcoQoS ») les processus sans fenêtre visible : le serveur d'Easy Rappro en est un,
    l'interface étant dans la fenêtre d'Edge. Mesuré sur un Core Ultra 7 : lecture OCR de 4 pages en 183 s bridé,
    38 s non bridé. On demande donc à ne pas être bridé (SetProcessInformation, ProcessPowerThrottling).
    Sans effet et sans erreur hors Windows ou sur une version qui ne le gère pas."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        import ctypes.wintypes as wintypes

        class EtatBridage(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.SetProcessInformation.restype = wintypes.BOOL
        # Version 1, ControlMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED, StateMask = 0 (pas de bridage).
        etat = EtatBridage(1, 1, 0)
        return bool(k32.SetProcessInformation(k32.GetCurrentProcess(), 4, ctypes.byref(etat), ctypes.sizeof(etat)))
    except Exception:  # API absente (Windows ancien) : on garde le comportement par défaut
        return False


def _premier_plan_windows(titre: str, delai: float = 4.0) -> None:
    """Cherche la fenêtre de l'Explorateur dont le titre est le nom du dossier et la passe au premier plan."""
    import ctypes
    import ctypes.wintypes as wintypes

    u32 = ctypes.windll.user32  # type: ignore[attr-defined]
    fin = time.monotonic() + delai
    trouve: list[int] = []
    while time.monotonic() < fin:
        trouve.clear()

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def rappel(hwnd, _):
            classe = ctypes.create_unicode_buffer(64)
            u32.GetClassNameW(hwnd, classe, 64)
            if classe.value == "CabinetWClass" and u32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(512)
                u32.GetWindowTextW(hwnd, buf, 512)
                if buf.value == titre or buf.value.endswith(titre):
                    trouve.append(hwnd)
            return True

        u32.EnumWindows(rappel, 0)
        if trouve:
            hwnd = trouve[0]
            # Astuce documentée : une frappe ALT simulée lève le verrou de premier plan.
            u32.keybd_event(0x12, 0, 0, 0)
            u32.keybd_event(0x12, 0, 2, 0)
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            u32.SetForegroundWindow(hwnd)
            return
        time.sleep(0.15)


def ouvrir_dossier(chemin: Path) -> None:
    if sys.platform == "win32":
        os.startfile(chemin)  # type: ignore[attr-defined]  # noqa: S606
        titre = chemin.name if chemin.is_dir() else chemin.parent.name
        threading.Thread(target=_premier_plan_windows, args=(titre,), daemon=True).start()
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(chemin)])  # noqa: S603, S607
    else:
        subprocess.Popen(
            ["xdg-open", str(chemin)],
            stdout=subprocess.DEVNULL,  # noqa: S603, S607
            stderr=subprocess.DEVNULL,
        )


def ouvrir_fichier(chemin: Path) -> None:
    """Ouvre un document (PDF…) avec l'application associée du système."""
    if sys.platform == "win32":
        os.startfile(chemin)  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(chemin)])  # noqa: S603, S607
    else:
        subprocess.Popen(["xdg-open", str(chemin)], stdout=subprocess.DEVNULL,  # noqa: S603, S607
                         stderr=subprocess.DEVNULL)


DOCUMENTS = {"guide": "Easy_Rappro_Guide_utilisateur.pdf", "fiche": "Easy_Rappro_Fiche_commerciale.pdf"}


def document_livre(cle: str) -> Path | None:
    """Emplacement du PDF livré : extension Claude, installation Windows, exécutable ou dépôt source."""
    nom = DOCUMENTS.get(cle)
    if not nom:
        return None
    exe = Path(sys.executable).resolve().parent
    ici = Path(__file__).resolve().parent
    candidats = [exe.parent / "documentation" / nom,  # extension .mcpb : server/… et documentation/…
                 exe / "Documentation" / nom,  # installation Windows : {app}\Documentation
                 Path(getattr(sys, "_MEIPASS", ici)) / "aide" / "assets" / "documents" / nom,
                 ici.parent.parent / "docs" / "assets" / "documents" / nom]  # dépôt source
    return next((c for c in candidats if c.is_file()), None)


def lien_autorise(url: str) -> bool:
    u = urlparse(url)
    if u.scheme not in SCHEMAS_AUTORISES:
        return False
    return u.scheme == "mailto" or bool(u.netloc)


def ouvrir_lien(url: str) -> bool:
    """Ouvre un lien externe dans le navigateur par défaut (https, http, mailto uniquement)."""
    if not lien_autorise(url):
        return False
    return webbrowser.open(url)  # sous Windows : navigateur par défaut (os.startfile en interne)
