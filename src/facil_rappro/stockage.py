"""Persistance locale (SQLite) : paramètres, entreprise, comptes, cache des lectures, sessions et historique."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from . import __version__
from .modeles import Releve, en_json
from .moteur import Compte, Parametres, Regle, releve_depuis_json

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametres (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS comptes (id TEXT PRIMARY KEY, donnees TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cache (empreinte TEXT PRIMARY KEY, nom TEXT, releves TEXT NOT NULL, lu_le TEXT);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, compte_id TEXT, debut TEXT, fin TEXT, statut TEXT, donnees TEXT NOT NULL,
    cree_le TEXT, valide_le TEXT, dossier TEXT
);
CREATE INDEX IF NOT EXISTS ix_sessions_compte ON sessions(compte_id, fin);
"""

ENTREPRISE_DEFAUT = {
    "nom": "", "adresse": "", "ville": "", "pays": "", "telephone": "", "email": "", "identifiant": "",
    "logo": "", "couleur": "468C00", "utilisateur": "",
}


class Stockage:
    def __init__(self, chemin: Path):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.chemin = chemin
        self._verrou = threading.RLock()
        self.cx = sqlite3.connect(chemin, check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        self.cx.executescript(SCHEMA)
        # Migration : la lecture mise en cache dépend de la version du lecteur (OCR, règles de mise en page).
        if "version" not in {r["name"] for r in self.cx.execute("PRAGMA table_info(cache)")}:
            self.cx.execute("ALTER TABLE cache ADD COLUMN version TEXT")
        self.cx.commit()

    # ── Paramètres génériques ──
    def lire(self, cle: str, defaut=None):
        with self._verrou:
            r = self.cx.execute("SELECT valeur FROM parametres WHERE cle=?", (cle,)).fetchone()
        return json.loads(r["valeur"]) if r else defaut

    def ecrire(self, cle: str, valeur) -> None:
        with self._verrou:
            self.cx.execute("INSERT OR REPLACE INTO parametres VALUES (?, ?)", (cle, json.dumps(en_json(valeur))))
            self.cx.commit()

    def entreprise(self) -> dict:
        return {**ENTREPRISE_DEFAUT, **(self.lire("entreprise") or {})}

    def parametres(self) -> Parametres:
        brut = self.lire("parametres") or {}
        p = Parametres()
        for cle in ("fenetre_jours", "taille_max_combinaison", "jours_suspens_ancien"):
            if cle in brut:
                setattr(p, cle, int(brut[cle]))
        if "tolerance_arrondi" in brut:
            p.tolerance_arrondi = Decimal(str(brut["tolerance_arrondi"]))
        if brut.get("regles"):
            p.regles = [Regle(**r) for r in brut["regles"]]
        return p

    def ecrire_parametres(self, p: Parametres) -> None:
        self.ecrire("parametres", {**{k: v for k, v in asdict(p).items() if k != "regles"},
                                   "regles": [asdict(r) for r in p.regles]})

    # ── Comptes ──
    def comptes(self) -> list[Compte]:
        with self._verrou:
            rows = self.cx.execute("SELECT donnees FROM comptes ORDER BY id").fetchall()
        return [Compte(**json.loads(r["donnees"])) for r in rows]

    def compte(self, compte_id: str) -> Compte | None:
        return next((c for c in self.comptes() if c.id == compte_id), None)

    def enregistrer_compte(self, c: Compte) -> Compte:
        if not c.id:
            c.id = (c.numero_bancaire or c.compte_comptable or datetime.now().strftime("%Y%m%d%H%M%S")).strip()
        with self._verrou:
            self.cx.execute("INSERT OR REPLACE INTO comptes VALUES (?, ?)", (c.id, json.dumps(asdict(c))))
            self.cx.commit()
        return c

    def supprimer_compte(self, compte_id: str) -> None:
        with self._verrou:
            self.cx.execute("DELETE FROM comptes WHERE id=?", (compte_id,))
            self.cx.commit()

    def trouver_compte(self, numero_bancaire: str = "", compte_comptable: str = "") -> Compte | None:
        nb = "".join(ch for ch in numero_bancaire if ch.isdigit())
        for c in self.comptes():
            cb = "".join(ch for ch in c.numero_bancaire if ch.isdigit())
            if nb and cb and (nb in cb or cb in nb):
                return c
            if compte_comptable and c.compte_comptable == compte_comptable:
                return c
        return None

    # ── Cache des lectures (l'OCR coûte quelques secondes par page) ──
    def cache_lire(self, empreinte: str) -> list[Releve] | None:
        """Lecture déjà faite de ce fichier, par CETTE version : après une mise à jour, le fichier est relu."""
        with self._verrou:
            r = self.cx.execute("SELECT releves, version FROM cache WHERE empreinte=?", (empreinte,)).fetchone()
        if not r or r["version"] != __version__:
            return None
        return [releve_depuis_json(x) for x in json.loads(r["releves"])]

    def cache_ecrire(self, empreinte: str, nom: str, releves: list[Releve]) -> None:
        with self._verrou:
            self.cx.execute("INSERT OR REPLACE INTO cache (empreinte, nom, releves, lu_le, version) VALUES (?, ?, ?, ?, ?)",
                            (empreinte, nom, json.dumps(en_json(releves)), datetime.now().isoformat(timespec="seconds"),
                             __version__))
            self.cx.commit()

    # ── Sessions ──
    def enregistrer_session(self, donnees: dict, dossier: str = "") -> None:
        with self._verrou:
            self.cx.execute(
                "INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (donnees["id"], donnees["compte"]["id"], donnees.get("debut"), donnees.get("fin"), donnees["statut"],
                 json.dumps(donnees), donnees.get("cree_le"), donnees.get("valide_le"), dossier))
            self.cx.commit()

    def session(self, session_id: str) -> dict | None:
        with self._verrou:
            r = self.cx.execute("SELECT donnees, dossier FROM sessions WHERE id=?", (session_id,)).fetchone()
        if not r:
            return None
        d = json.loads(r["donnees"])
        d["_dossier"] = r["dossier"]
        return d

    def sessions(self, statut: str | None = None) -> list[dict]:
        req = "SELECT id, compte_id, debut, fin, statut, cree_le, valide_le, dossier, donnees FROM sessions"
        args: tuple = ()
        if statut:
            req += " WHERE statut=?"
            args = (statut,)
        req += " ORDER BY COALESCE(valide_le, cree_le) DESC"
        with self._verrou:
            rows = self.cx.execute(req, args).fetchall()
        out = []
        for r in rows:
            d = json.loads(r["donnees"])
            out.append({"id": r["id"], "compte_id": r["compte_id"], "debut": r["debut"], "fin": r["fin"],
                        "statut": r["statut"], "cree_le": r["cree_le"], "valide_le": r["valide_le"],
                        "dossier": r["dossier"], "intitule": d["compte"].get("intitule", ""),
                        "fichiers": sorted({d["banque"]["fichier"], d["compta"]["fichier"]})})
        return out

    def supprimer_session(self, session_id: str) -> None:
        with self._verrou:
            self.cx.execute("DELETE FROM sessions WHERE id=? AND statut != 'valide'", (session_id,))
            self.cx.commit()

    def precedent(self, compte_id: str, avant: str | None) -> dict | None:
        """Dernier état validé du compte (soldes et suspens à reporter), ou état saisi manuellement."""
        with self._verrou:
            r = self.cx.execute(
                "SELECT donnees FROM sessions WHERE compte_id=? AND statut='valide' AND (? IS NULL OR fin < ?) "
                "ORDER BY fin DESC LIMIT 1", (compte_id, avant, avant)).fetchone()
        if r:
            return json.loads(r["donnees"]).get("report")
        return self.lire(f"precedent:{compte_id}")
