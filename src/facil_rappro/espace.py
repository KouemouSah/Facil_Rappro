"""Espace de travail : création automatique des dossiers, découverte des fichiers, appariement et archivage."""

from __future__ import annotations

import logging
import os
import re
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .importers import EXTENSIONS, empreinte, lire_fichier
from .modeles import Releve
from .stockage import Stockage

JOURNAL = logging.getLogger("facil_rappro.analyse")

A_TRAITER = "1_A_TRAITER"
BANQUE = "RELEVES_BANQUE"
COMPTA = "EXTRAITS_COMPTABLES"
TRAITES = "2_TRAITES"
PARAMETRES = "3_PARAMETRES"

LISEZ_MOI = """Easy Rappro by Facil
====================

Déposez vos fichiers ici, puis ouvrez Easy Rappro : tout le reste est automatique.

  1_A_TRAITER\\RELEVES_BANQUE        relevés de la banque (PDF, PDF scanné, CSV, Excel, OFX)
  1_A_TRAITER\\EXTRAITS_COMPTABLES   grand livre / extrait du compte banque (PDF, CSV, Excel)
  2_TRAITES                        rapprochements validés, rangés par compte et par période
  3_PARAMETRES                     logo de votre entreprise, base locale, sauvegardes

Un même PDF contenant le relevé ET le grand livre est accepté : chaque page est reconnue.
Vos données ne quittent jamais cet ordinateur.
"""


def dossier_documents() -> Path:
    if sys.platform == "win32":
        try:
            import ctypes.wintypes

            buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
            ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)  # CSIDL_PERSONAL
            if buf.value:
                return Path(buf.value)
        except Exception:  # pragma: no cover
            pass
    return Path.home() / "Documents"


def racine_par_defaut() -> Path:
    env = os.environ.get("FACIL_RAPPRO_ESPACE")
    return Path(env) if env else dossier_documents() / "Facil_Rappro"


class AnalyseAnnulee(Exception):
    """Levée par le suivi de progression quand l'utilisateur annule : l'analyse s'arrête entre deux pages."""


@dataclass
class Fichier:
    chemin: str
    nom: str
    dossier: str  # banque | compta
    taille: int
    empreinte: str
    releves: list[Releve] = field(default_factory=list)
    erreur: str = ""


class Espace:
    def __init__(self, racine: Path | None = None):
        self.racine = Path(racine or racine_par_defaut())
        self.creer()
        self.stockage = Stockage(self.racine / PARAMETRES / "facil_rappro.db")

    @property
    def dossier_banque(self) -> Path:
        return self.racine / A_TRAITER / BANQUE

    @property
    def dossier_compta(self) -> Path:
        return self.racine / A_TRAITER / COMPTA

    def creer(self) -> None:
        for d in (self.racine / A_TRAITER / BANQUE, self.racine / A_TRAITER / COMPTA, self.racine / TRAITES,
                  self.racine / PARAMETRES):
            d.mkdir(parents=True, exist_ok=True)
        lisez = self.racine / "LISEZ-MOI.txt"
        if not lisez.exists():
            lisez.write_text(LISEZ_MOI, encoding="utf-8")

    def fichiers_a_traiter(self) -> list[tuple[Path, str]]:
        out = []
        for dossier, cote in ((self.dossier_banque, "banque"), (self.dossier_compta, "compta")):
            for f in sorted(dossier.iterdir()):
                if f.is_file() and f.suffix.lower() in EXTENSIONS and not f.name.startswith(("~$", ".")):
                    out.append((f, cote))
        return out

    def analyser(self, progression=None) -> list[Fichier]:
        """Lit chaque fichier à traiter (cache par empreinte SHA-256 : un fichier n'est lu qu'une fois)."""
        res = []
        liste = self.fichiers_a_traiter()
        for i, (f, cote) in enumerate(liste):
            if not f.exists():  # retiré pendant l'analyse
                JOURNAL.info("%s : retiré pendant l'analyse, ignoré", f.name)
                continue
            h = empreinte(f)
            fichier = Fichier(str(f), f.name, cote, f.stat().st_size, h)
            releves = self.stockage.cache_lire(h)
            if releves is not None:
                JOURNAL.info("%s : déjà lu (cache)", f.name)
            if releves is None:
                t0 = time.perf_counter()
                if progression:
                    progression(f"Lecture de {f.name}", i, len(liste))
                try:
                    releves = lire_fichier(f, cote, progression=(lambda n, t, nom=f.name, i=i: progression(
                        f"Lecture de {nom} — page {n}/{t}", i, len(liste))) if progression else None)
                    self.stockage.cache_ecrire(h, f.name, releves)
                    JOURNAL.info("%s : lu en %.1f s", f.name, time.perf_counter() - t0)
                except AnalyseAnnulee:
                    JOURNAL.info("%s : lecture interrompue après %.1f s (annulation)", f.name, time.perf_counter() - t0)
                    raise
                except Exception as e:  # un fichier illisible ne bloque pas les autres
                    JOURNAL.exception("%s : illisible après %.1f s", f.name, time.perf_counter() - t0)
                    fichier.erreur = str(e)
                    releves = []
            for r in releves:
                r.fichier = str(f)
            fichier.releves = releves
            res.append(fichier)
        return res

    @staticmethod
    def apparier(fichiers: list[Fichier]) -> list[tuple[Releve, Releve]]:
        """Associe chaque relevé bancaire à l'extrait comptable du même compte et de la même période."""
        banques = [r for f in fichiers for r in f.releves if r.cote == "banque"]
        comptas = [r for f in fichiers for r in f.releves if r.cote == "compta"]
        paires = []
        libres = list(comptas)

        def chiffres(s):
            return re.sub(r"\D", "", s or "")

        def score(b: Releve, c: Releve) -> int:
            sc = 0
            nb = chiffres(b.numero_compte)
            if nb and (nb in chiffres(c.intitule) or nb in chiffres(c.numero_compte)):
                sc += 10
            if b.fin and c.fin and b.fin == c.fin:
                sc += 5
            if b.debut and c.debut and b.debut == c.debut:
                sc += 3
            if b.fichier == c.fichier:
                sc += 4
            if b.debut and b.fin and c.debut and c.fin and (b.debut <= c.fin and c.debut <= b.fin):
                sc += 2
            return sc

        for b in banques:
            if not libres:
                break
            meilleur = max(libres, key=lambda c: score(b, c))
            if score(b, meilleur) > 0 or (len(banques) == 1 and len(libres) == 1):
                paires.append((b, meilleur))
                libres.remove(meilleur)
        return paires

    def dossier_traite(self, compte_libelle: str, debut, fin) -> Path:
        propre = re.sub(r"[^\w\-]+", "_", compte_libelle).strip("_") or "Compte"
        periode = f"{debut:%Y-%m-%d}_{fin:%Y-%m-%d}" if debut and fin else "periode"
        base = os.path.realpath(self.racine / TRAITES)
        d = Path(os.path.realpath(os.path.join(base, propre, periode)))
        if not str(d).startswith(base + os.sep):  # défense en profondeur (anti-traversée)
            raise ValueError("Dossier de rapprochement hors de l'espace de travail")
        (d / "sources").mkdir(parents=True, exist_ok=True)
        return d

    def archiver_sources(self, fichiers: list[str], cible: Path) -> list[str]:
        """Déplace les pièces traitées : les dossiers « à traiter » ne gardent que ce qui reste à faire."""
        deplaces = []
        for f in dict.fromkeys(fichiers):
            src = Path(f)
            if not src.exists():
                continue
            dst = cible / "sources" / src.name
            if dst.exists():
                dst = dst.with_name(f"{dst.stem}_{empreinte(src)[:8]}{dst.suffix}")
            shutil.move(str(src), dst)
            deplaces.append(str(dst))
        return deplaces
