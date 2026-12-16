"""Facil_Rappro v2 — serveur MCP pour Claude (extension .mcpb).

Principe de confidentialité : le modèle **supervise sans jamais lire les données**. Chaque outil exécute le traitement
en local et ne renvoie que des **statuts et indicateurs agrégés** : nombres de lignes, codes de contrôle, état
d'équilibre. Aucun libellé, montant, nom de tiers ni numéro de compte n'est transmis au modèle.
La revue détaillée et la validation se font dans l'interface locale, par l'utilisateur.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import __version__
from .espace import Espace

_espace: Espace | None = None


def espace() -> Espace:
    global _espace
    if _espace is None:
        _espace = Espace(Path(os.environ["FACIL_RAPPRO_ESPACE"]) if os.environ.get("FACIL_RAPPRO_ESPACE") else None)
    return _espace


# ── Fonctions métier (testables sans MCP) ───────────────────────────────────
def initialiser() -> dict:
    e = espace()
    return {"espace_cree": True, "dossiers": ["1_A_TRAITER/RELEVES_BANQUE", "1_A_TRAITER/EXTRAITS_COMPTABLES",
                                               "2_TRAITES", "3_PARAMETRES"],
            "racine": str(e.racine), "version": __version__,
            "consigne": "Demandez à l'utilisateur de déposer le relevé bancaire et l'extrait comptable dans ces dossiers."}


def statut() -> dict:
    e = espace()
    fichiers = e.fichiers_a_traiter()
    return {"fichiers_releves_banque": sum(1 for _, c in fichiers if c == "banque"),
            "fichiers_extraits_comptables": sum(1 for _, c in fichiers if c == "compta"),
            "rapprochements_en_cours": len(e.stockage.sessions("brouillon")),
            "rapprochements_valides": len(e.stockage.sessions("valide"))}


def _resume(sid: str) -> dict:
    """Indicateurs agrégés d'une session — volontairement sans aucune donnée métier."""
    from .moteur import controles, etat, session_depuis_json

    e = espace()
    s = session_depuis_json(e.stockage.session(sid))
    p = e.stockage.parametres()
    et = etat(s, p)
    ctr = controles(s, p)
    return {
        "session": sid, "statut_session": s.statut,
        "equilibre": et["statut"],  # equilibre | arrondi | ecart
        "lignes_banque": et["nb_lignes_banque"], "lignes_compta": et["nb_lignes_compta"],
        "correspondances": et["nb_pointages"], "taux_pointage_pct": et["taux_pointage"],
        "non_rapprochees": et["nb_non_pointees_banque"] + et["nb_non_pointees_compta"],
        "ecritures_proposees": len({(c.get("compte"), c.get("categorie")) for c in s.classements.values()
                                    if c.get("action") == "a_comptabiliser"}),
        "controles": {c["code"]: c["statut"] for c in ctr},
        "anomalies": [c["code"] for c in ctr if c["statut"] == "erreur"],
        "a_verifier": [c["code"] for c in ctr if c["statut"] == "alerte"],
    }


def lancer() -> dict:
    """Lit les fichiers déposés, rapproche, et renvoie un résumé agrégé par rapprochement."""
    from .moteur import Compte, nouvelle_session, session_en_json

    e = espace()
    fichiers = e.analyser()
    paires = e.apparier(fichiers)
    p = e.stockage.parametres()
    ids = []
    existants = {}
    for x in e.stockage.sessions("brouillon"):
        d = e.stockage.session(x["id"]) or {}
        existants[(d["banque"]["empreinte"], d["compta"]["empreinte"], (d["banque"]["pages"] or [None])[0])] = x["id"]
    for b, c in paires:
        cle = (b.empreinte, c.empreinte, (b.pages or [None])[0])
        if cle in existants:  # déjà analysé : on ne recrée pas la session
            ids.append(existants[cle])
            continue
        compte = e.stockage.trouver_compte(b.numero_compte, c.numero_compte) or e.stockage.enregistrer_compte(
            Compte(intitule=f"Compte n° {b.numero_compte}", numero_bancaire=b.numero_compte,
                   compte_comptable=c.numero_compte, devise=b.devise or c.devise or "XAF"))
        s = nouvelle_session(compte, b, c, p, e.stockage.precedent(compte.id, b.debut.isoformat() if b.debut else None))
        e.stockage.enregistrer_session(session_en_json(s))
        ids.append(s.id)
    return {"fichiers_lus": len(fichiers), "fichiers_en_erreur": sum(1 for f in fichiers if f.erreur),
            "documents_sans_contrepartie": sum(len(f.releves) for f in fichiers) - 2 * len(paires),
            "rapprochements": [_resume(i) for i in ids]}


def verifier(session: str) -> dict:
    return _resume(session)


def ouvrir_interface() -> dict:
    """Ouvre l'interface locale où l'utilisateur revoit, ajuste et valide (le modèle n'y a pas accès)."""
    exe = Path(sys.executable).with_name("Facil_Rappro.exe")
    cmd = [str(exe)] if exe.exists() else [sys.executable, "-m", "facil_rappro.launcher"]
    subprocess.Popen(cmd, close_fds=True)
    return {"interface": "ouverte", "url": "http://127.0.0.1:8765/"}


def aide(document: str = "guide") -> dict:
    """Ouvre le guide utilisateur (« guide ») ou la fiche produit (« fiche ») livrés en PDF."""
    from . import systeme

    chemin = systeme.document_livre(document)
    if not chemin:
        return {"ouvert": False, "message": "Document introuvable : choisissez « guide » ou « fiche »."}
    systeme.ouvrir_fichier(chemin)
    return {"ouvert": True, "document": chemin.name}


REGLES_SUPERVISION = """Rôle : superviseur du processus de rapprochement bancaire Easy Rappro (by Facil).
Règles impératives :
1. Vous ne lisez jamais les données comptables ou bancaires ; les outils ne vous en transmettent pas. N'en demandez pas.
2. Séquence : rappro_initialiser → (l'utilisateur dépose ses fichiers) → rappro_statut → rappro_lancer → rappro_verifier.
3. Pour chaque rapprochement : si `anomalies` n'est pas vide, expliquez le code (C3/C4 lecture incomplète, C8 écart non
   justifié, C11 correspondance probable non pointée, C1/C2 rupture de continuité) et invitez l'utilisateur à ouvrir
   l'interface (rappro_ouvrir_interface) pour corriger. Ne proposez jamais de valider un rapprochement en anomalie.
4. Si `equilibre` vaut « equilibre » ou « arrondi » et qu'il n'y a pas d'anomalie, invitez l'utilisateur à vérifier puis
   valider dans l'interface : la validation (génération PDF/Excel/CSV et archivage) est un acte humain.
6. Pour une question d'utilisation, ouvrez le guide utilisateur (rappro_aide « guide ») plutôt que d'improviser.
5. Contrôles C1 à C11 : ok = conforme, alerte = à vérifier, erreur = bloquant, info = information."""


def main() -> None:  # pragma: no cover - point d'entrée MCP
    from .systeme import desactiver_bridage_energetique

    desactiver_bridage_energetique()  # serveur sans fenêtre : sinon bridé par Windows pendant l'OCR
    try:  # SDK MCP 2.x
        from mcp.server.mcpserver import MCPServer as Serveur
    except ImportError:  # SDK MCP 1.x
        from mcp.server.fastmcp import FastMCP as Serveur

    mcp = Serveur("facil-rappro", instructions=REGLES_SUPERVISION, version=__version__)

    @mcp.tool()
    def rappro_initialiser() -> dict:
        """Crée (si besoin) l'espace de travail local Easy Rappro et renvoie les dossiers où déposer les fichiers."""
        return initialiser()

    @mcp.tool()
    def rappro_statut() -> dict:
        """Nombre de fichiers en attente et de rapprochements en cours / validés (aucune donnée métier)."""
        return statut()

    @mcp.tool()
    def rappro_lancer() -> dict:
        """Lit les fichiers déposés et effectue les rapprochements en local. Renvoie uniquement des indicateurs agrégés."""
        return lancer()

    @mcp.tool()
    def rappro_verifier(session: str) -> dict:
        """Résultat agrégé des contrôles d'un rapprochement (codes C1–C11, équilibre, taux de pointage)."""
        return verifier(session)

    @mcp.tool()
    def rappro_ouvrir_interface() -> dict:
        """Ouvre l'interface locale pour que l'utilisateur revoie, ajuste et valide le rapprochement."""
        return ouvrir_interface()

    @mcp.tool()
    def rappro_aide(document: str = "guide") -> dict:
        """Ouvre sur le poste le guide utilisateur (document="guide") ou la fiche produit (document="fiche") en PDF."""
        return aide(document)

    @mcp.prompt(name="rapprochement", description="Lancer et superviser un rapprochement bancaire Easy Rappro")
    def invite_rapprochement() -> str:
        return REGLES_SUPERVISION + "\n\nCommencez par appeler rappro_initialiser, puis guidez l'utilisateur."

    mcp.run()


if __name__ == "__main__":  # pragma: no cover
    main()
