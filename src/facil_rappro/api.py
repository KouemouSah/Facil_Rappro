"""API web locale (127.0.0.1 uniquement) et service de l'interface."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from . import EDITEUR, PRODUIT_COMPLET, __version__, mises_a_jour, rapports, systeme
from . import journal as J
from .espace import AnalyseAnnulee, Espace
from .modeles import en_json
from .moteur import (
    REGLES_DEFAUT,
    Compte,
    Regle,
    ajouter_ligne,
    changer_exemplaire,
    confirmer_lignes,
    controles,
    depointer,
    etat,
    modifier_ligne,
    modifier_soldes,
    nouvelle_session,
    pointer_manuellement,
    rattacher_precedent,
    reclasser,
    relancer,
    report_ouverture,
    session_depuis_json,
    session_en_json,
    supprimer_ligne,
    suspens_pour_suite,
    vue_complete,
)
from .texte import compact

JOURNAL = logging.getLogger("facil_rappro.analyse")

WEB = Path(__file__).parent / "web"
HOTES_AUTORISES = {"127.0.0.1", "localhost"}


def chemin_ressource(relatif: str) -> Path:
    """Ressource embarquée (fonctionne aussi dans l'exécutable PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent.parent.parent))
    # Exécutable (_MEIPASS), paquet installé ou sources : « facil_rappro/... » est relatif au dossier parent du paquet.
    for cand in (base / relatif, Path(__file__).parent.parent / relatif, Path(__file__).parent / relatif,
                 Path.cwd() / relatif):
        if cand.exists():
            return cand
    return base / relatif


class Tache:
    def __init__(self):
        self.en_cours = False
        self.message = ""
        self.avance = 0
        self.total = 0
        self.erreur = ""
        self.termine_le = ""
        self.resultat: dict = {}
        self.annulee = False


def bilan_sans_rapprochement(fichiers) -> str:
    """Pourquoi l'analyse n'a produit aucun rapprochement, dit à l'utilisateur (sans montants)."""
    nature = {"banque": "relevé bancaire", "compta": "extrait comptable"}
    lus = [f"{f.nom} : " + (", ".join(f"{nature[r.cote]} ({len(r.lignes)} lignes)" for r in f.releves)
                            or ("illisible" if f.erreur else "aucun tableau d'opérations reconnu"))
           for f in fichiers]
    cotes = {r.cote for f in fichiers for r in f.releves}
    if cotes == {"compta"}:
        manque = ("Aucun relevé bancaire n'a pu être lu. S'il se trouve dans ce fichier, sa page est sans doute "
                  "difficile à lire (scan flou, rogné, de travers) : déposez un meilleur scan ou l'export PDF/Excel "
                  "de la banque.")
    elif cotes == {"banque"}:
        manque = "Aucun extrait comptable (grand livre du compte banque) n'a pu être lu : déposez-le."
    elif not cotes:
        manque = "Aucun tableau d'opérations n'a été reconnu."
    else:
        manque = ("Le relevé et l'extrait lus ne concernent pas le même compte ou la même période : vérifiez les "
                  "fichiers déposés.")
    return manque + " Lu : " + " ; ".join(lus) + "."


def creer_app(espace: Espace | None = None) -> FastAPI:
    esp = espace or Espace()
    app = FastAPI(title=PRODUIT_COMPLET, version=__version__, docs_url="/api/docs", redoc_url=None)
    J.regler(bool(esp.stockage.lire("journal_detaille", False)))
    tache = Tache()
    verrou = threading.Lock()
    annulation = threading.Event()  # demandée par l'utilisateur, honorée entre deux pages
    app.state.espace = esp

    @app.middleware("http")
    async def garde_hote(request: Request, call_next):
        # Protection contre le « DNS rebinding » : seul l'hôte local peut appeler l'API.
        hote = (request.headers.get("host") or "").split(":")[0]
        if hote and hote not in HOTES_AUTORISES and hote != "testserver":
            return JSONResponse({"detail": "Hôte non autorisé"}, status_code=403)
        # Protection CSRF : une page d'un autre site ne peut pas déclencher d'écriture sur l'API locale.
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origine = request.headers.get("origin") or request.headers.get("referer") or ""
            if origine:
                from urllib.parse import urlparse

                if (urlparse(origine).hostname or "") not in HOTES_AUTORISES | {"testserver"}:
                    return JSONResponse({"detail": "Origine non autorisée"}, status_code=403)
        return await call_next(request)

    # ── Utilitaires ──
    def charger(session_id: str, modification: bool = False):
        if not re.fullmatch(r"[0-9a-z]{4,32}", session_id):
            raise HTTPException(400, "Identifiant invalide")
        d = esp.stockage.session(session_id)
        if not d:
            raise HTTPException(404, "Rapprochement introuvable")
        if modification and d.get("statut") == "valide":
            raise HTTPException(409, "Ce rapprochement est validé : il n'est plus modifiable.")
        return session_depuis_json(d), d

    def sauver(s, dossier: str = "") -> None:
        donnees = session_en_json(s)
        ancien = esp.stockage.session(s.id)
        if ancien and ancien.get("report"):
            donnees["report"] = ancien["report"]
        esp.stockage.enregistrer_session(donnees, dossier or (ancien or {}).get("_dossier", ""))

    def vue(s) -> dict:
        v = vue_complete(s, esp.stockage.parametres())
        v["entreprise"] = esp.stockage.entreprise()
        return v

    def dans_espace(chemin: str) -> Path:
        """Chemin normalisé, garanti à l'intérieur de l'espace de travail (anti-traversée)."""
        base = os.path.realpath(esp.racine)
        cible = os.path.realpath(os.path.join(base, chemin))
        if cible == base:  # la racine de l'espace elle-même (« Ouvrir le dossier » de l'espace)
            return Path(base)
        if not cible.startswith(base + os.sep):
            raise HTTPException(403, "Chemin hors de l'espace de travail")
        return Path(cible)

    # ── Tableau de bord ──
    @app.get("/api/etat")
    def etat_general():
        fichiers = []
        cache_noms = {}
        for f, cote in esp.fichiers_a_traiter():
            from .importers import empreinte

            try:
                h = empreinte(f)
                info_fichier = f.stat()
            except OSError:
                # Fichier supprimé ou déplacé (Explorateur) entre la liste et la lecture : on l'ignore, sans erreur.
                continue
            rel = esp.stockage.cache_lire(h)
            cache_noms[str(f)] = h
            fichiers.append({
                "chemin": str(f), "nom": f.name, "dossier": cote, "taille": info_fichier.st_size,
                "modifie": datetime.fromtimestamp(info_fichier.st_mtime).isoformat(timespec="minutes"),
                "lu": rel is not None,
                "documents": [{"cote": r.cote, "compte": r.numero_compte, "debut": en_json(r.debut), "fin": en_json(r.fin),
                               "lignes": len(r.lignes), "methode": r.methode, "alertes": r.alertes,
                               "a_verifier": sum(1 for x in r.lignes if x.a_verifier),
                               "dates_deduites": sum(1 for x in r.lignes if x.date_deduite),
                               "notes": r.notes} for r in (rel or [])],
            })
        brouillons = esp.stockage.sessions("brouillon")
        return {
            "version": __version__, "editeur": EDITEUR, "racine": str(esp.racine),
            "dossiers": {"banque": str(esp.dossier_banque), "compta": str(esp.dossier_compta),
                         "traites": str(esp.racine / "2_TRAITES")},
            "fichiers": fichiers, "brouillons": brouillons,
            "valides": len(esp.stockage.sessions("valide")),
            "entreprise": esp.stockage.entreprise(),
            "tache": tache.__dict__,
        }

    def journaliser_rapprochement(s, p, b, c, precedent) -> None:
        """Bilan d'un rapprochement automatique : où il réussit, où il échoue, et pourquoi.
        Montants seulement en diagnostic détaillé (voir journal.py)."""
        from collections import Counter

        e = etat(s, p)
        modes = Counter(pt.mode for pt in s.pointages)
        JOURNAL.info("Rapprochement %s : relevé %s (%s) ↔ extrait %s (%s) ; rapprochement précédent : %s",
                     s.id, J.compte(b.numero_compte), Path(b.fichier).name, J.compte(c.numero_compte),
                     Path(c.fichier).name, "validé (suspens détaillés)" if precedent and "suspens_compta" in precedent
                     else "soldes saisis" if precedent else "aucun")
        JOURNAL.info("Rapprochement %s : %d correspondance(s) %s ; non rapprochées : %d banque, %d comptabilité",
                     s.id, len(s.pointages), dict(modes), e["nb_non_pointees_banque"], e["nb_non_pointees_compta"])
        statut = {"equilibre": "équilibré", "arrondi": "équilibré à l'arrondi près", "ecart": "ÉCART À JUSTIFIER"}
        ouverture = e["ecart_ouverture"]
        JOURNAL.info("Rapprochement %s : %s%s ; écart d'ouverture %s%s", s.id, statut.get(e["statut"], e["statut"]),
                     (f" — solde comptable {e['compta']['solde']} → rapproché {e['compta']['solde_rapproche']}, "
                      f"solde banque {e['banque']['solde']} → rapproché {e['banque']['solde_rapproche']}, "
                      f"écart {e['ecart']}") if J.detaille() else "",
                     "inconnu" if ouverture is None else "nul" if not ouverture else "présent", J.montant(ouverture or ""))
        cats = Counter(a["categorie"] for a in e["compta"]["ajustements"] + e["compta"]["a_justifier"])
        if cats:
            JOURNAL.info("Rapprochement %s : opérations bancaires à traiter par catégorie %s ; suspens comptables : %d",
                         s.id, dict(cats), len(e["banque"]["ajustements"]))
        if J.detaille():
            for a in e["compta"]["ajustements"] + e["compta"]["a_justifier"]:
                if a.get("compte") in ("4711", ""):
                    JOURNAL.info("Rapprochement %s : à identifier côté banque — %s %s %s (%s)", s.id, a["date"],
                                 a["libelle"], a["flux"], a["categorie"])
            for a in e["banque"]["ajustements"]:
                JOURNAL.info("Rapprochement %s : suspens comptable — %s %s %s", s.id, a["date"], a["libelle"], a["flux"])
        for k in controles(s, p):
            if k["statut"] in ("erreur", "alerte"):
                (JOURNAL.warning if k["statut"] == "erreur" else JOURNAL.info)(
                    "Rapprochement %s : contrôle %s %s (%s) — %s", s.id, k["code"], k["statut"].upper(), k["titre"],
                    J.texte(k["message"]))

    # ── Analyse automatique ──
    def analyser_fond():
        t0 = time.perf_counter()
        try:
            tache.erreur, tache.resultat, tache.annulee = "", {}, False

            def prog(msg, i, n):
                if annulation.is_set():
                    raise AnalyseAnnulee
                tache.message, tache.avance, tache.total = msg, i, n

            JOURNAL.info("Analyse lancée")
            fichiers = esp.analyser(prog)
            t1 = time.perf_counter()
            if annulation.is_set():
                raise AnalyseAnnulee
            tache.message = "Rapprochement…"
            paires = esp.apparier(fichiers)
            p = esp.stockage.parametres()
            existants = {}
            conserves = []
            for x in (esp.stockage.session(b["id"]) for b in esp.stockage.sessions("brouillon")):
                if not x:
                    continue
                cle = (x["banque"]["empreinte"], x["compta"]["empreinte"], (x["banque"]["pages"] or [None])[0])
                if x.get("version") != __version__:
                    manuel = [j for j in x.get("journal", []) if j.get("action") != "rapprochement automatique"]
                    if not manuel:
                        # Brouillon d'une version précédente, jamais retouché : il est refait avec la lecture actuelle.
                        esp.stockage.supprimer_session(x["id"])
                        JOURNAL.info("Brouillon %s (version %s, non modifié) recréé avec la version %s", x["id"],
                                     x.get("version") or "antérieure à 1.2.2", __version__)
                        continue
                    conserves.append(x["id"])
                    JOURNAL.warning("Brouillon %s (version %s) conservé : %d action(s) manuelle(s). Abandonnez-le "
                                    "pour le refaire avec la version %s.", x["id"], x.get("version") or "antérieure",
                                    len(manuel), __version__)
                existants[cle] = x["id"]
            crees = []
            for b, c in paires:
                cle = (b.empreinte, c.empreinte, (b.pages or [None])[0])
                if cle in existants:
                    crees.append(existants[cle])
                    continue
                compte = esp.stockage.trouver_compte(b.numero_compte, c.numero_compte)
                if compte is None:
                    compte = esp.stockage.enregistrer_compte(Compte(
                        intitule=f"Compte n° {b.numero_compte}" if b.numero_compte else f"Compte {c.numero_compte}",
                        numero_bancaire=b.numero_compte, compte_comptable=c.numero_compte,
                        devise=b.devise or c.devise or "XAF"))
                precedent = esp.stockage.precedent(compte.id, b.debut.isoformat() if b.debut else None)
                s = nouvelle_session(compte, b, c, p, precedent)
                journaliser_rapprochement(s, p, b, c, precedent)
                sauver(s)
                crees.append(s.id)
            orphelins = [{"fichier": Path(r.fichier).name, "cote": r.cote} for f in fichiers for r in f.releves
                         if not any(r is b or r is c for b, c in paires)]
            erreurs = [{"fichier": f.nom, "erreur": f.erreur} for f in fichiers if f.erreur]
            bilan = ""
            if not crees and fichiers:
                bilan = bilan_sans_rapprochement(fichiers)
                JOURNAL.warning("Aucun rapprochement : %s", bilan)
            tache.resultat = {"sessions": crees, "orphelins": orphelins, "erreurs": erreurs,
                              "brouillons_anciens": conserves, "bilan": bilan}
            tache.message = f"{len(crees)} rapprochement(s) prêt(s)"
            JOURNAL.info("Analyse terminée en %.1f s : lecture %.1f s, rapprochement %.2f s, %d rapprochement(s)",
                         time.perf_counter() - t0, t1 - t0, time.perf_counter() - t1, len(crees))
        except AnalyseAnnulee:
            tache.annulee, tache.message = True, "Analyse annulée"
            JOURNAL.info("Analyse annulée par l'utilisateur après %.1f s", time.perf_counter() - t0)
        except Exception as e:  # pragma: no cover - remonté à l'interface
            tache.erreur = f"{e}"
            JOURNAL.exception("Analyse en erreur")
            traceback.print_exc()
        finally:
            tache.en_cours = False
            tache.termine_le = datetime.now().isoformat(timespec="seconds")

    @app.post("/api/analyser")
    def analyser():
        with verrou:
            if tache.en_cours:
                return {"en_cours": True}
            tache.en_cours, tache.message, tache.avance, tache.total = True, "Démarrage…", 0, 0
            annulation.clear()
        threading.Thread(target=analyser_fond, daemon=True).start()
        return {"en_cours": True}

    @app.post("/api/analyser/annuler")
    def annuler_analyse():
        """Arrête l'analyse en cours à la fin de la page lue (l'OCR d'une page ne s'interrompt pas)."""
        if not tache.en_cours:
            return {"en_cours": False}
        annulation.set()
        tache.message = "Annulation… (fin de la page en cours)"
        JOURNAL.info("Annulation demandée")
        return {"en_cours": True, "annulation": True}

    def arreter_analyse(delai: float = 90.0) -> bool:
        """Annule l'analyse en cours et attend qu'elle s'arrête. Faux si elle tourne encore après le délai."""
        if not tache.en_cours:
            return True
        annuler_analyse()
        fin = time.monotonic() + delai
        while tache.en_cours and time.monotonic() < fin:
            time.sleep(0.2)
        return not tache.en_cours

    @app.get("/api/tache")
    def etat_tache():
        return tache.__dict__

    @app.post("/api/depot")
    async def depot(cote: str = Form(...), fichiers: list[UploadFile] = File(...)):
        cible = esp.dossier_banque if cote == "banque" else esp.dossier_compta
        noms = []
        for f in fichiers:
            nom = re.sub(r"[^\w.\- ()°]", "_", Path(f.filename or "fichier").name).lstrip(".") or "fichier"
            destination = dans_espace(str(cible / nom))
            with open(destination, "wb") as out:
                shutil.copyfileobj(f.file, out)
            noms.append(nom)
        return {"deposes": noms}

    @app.delete("/api/fichiers")
    def retirer_fichier(chemin: str):
        p = dans_espace(chemin)
        if (esp.racine / "1_A_TRAITER").resolve() not in p.parents:
            raise HTTPException(403, "Seuls les fichiers à traiter peuvent être retirés.")
        if p.exists():
            # Un fichier en cours de lecture est ouvert par l'analyse : on l'arrête d'abord (« changer de fichier »).
            if tache.en_cours and not arreter_analyse():
                raise HTTPException(409, "L'analyse se termine sur la page en cours : réessayez dans quelques secondes.")
            try:
                p.unlink()
            except PermissionError as e:  # Windows : fichier ouvert ailleurs (Excel, lecteur PDF, analyse en cours)
                raise HTTPException(409, "Ce fichier est ouvert dans une autre application ou en cours de lecture : "
                                         "fermez-le, ou attendez la fin de l'analyse, puis réessayez.") from e
        return {"ok": True}

    # ── Sessions ──
    @app.get("/api/sessions/{sid}")
    def lire_session(sid: str):
        s, d = charger(sid)
        v = vue(s)
        v["dossier"] = d.get("_dossier", "")
        return v

    @app.delete("/api/sessions/{sid}")
    def supprimer_session(sid: str):
        esp.stockage.supprimer_session(sid)
        return {"ok": True}

    @app.post("/api/sessions/{sid}/pointer")
    def api_pointer(sid: str, corps: dict = Body(...)):
        s, _ = charger(sid, modification=True)
        try:
            pointer_manuellement(s, corps.get("banque", []), corps.get("compta", []), esp.stockage.parametres(),
                                 frais=bool(corps.get("frais")))
        except (ValueError, KeyError) as e:
            raise HTTPException(400, str(e)) from e
        sauver(s)
        return vue(s)

    @app.delete("/api/sessions/{sid}/pointages/{pid}")
    def api_depointer(sid: str, pid: str):
        """`pid` : identifiant du pointage ou son code de lettrage (AA, AB…)."""
        s, _ = charger(sid, modification=True)
        try:
            depointer(s, pid, esp.stockage.parametres())
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        sauver(s)
        return vue(s)

    def corriger(sid: str, action):
        s, _ = charger(sid, modification=True)
        try:
            action(s, esp.stockage.parametres())
        except (ValueError, KeyError) as e:
            raise HTTPException(400, str(e)) from e
        sauver(s)
        return vue(s)

    @app.put("/api/sessions/{sid}/lignes/{lid}")
    def api_modifier_ligne(sid: str, lid: str, corps: dict = Body(...)):
        """Corrige une ligne mal lue (date, libellé, débit, crédit…) ou la confirme telle quelle ({})."""
        return corriger(sid, lambda s, p: modifier_ligne(s, lid, corps, p))

    @app.post("/api/sessions/{sid}/exemplaire")
    def api_exemplaire(sid: str, corps: dict = Body(...)):
        """{cote, index} : rapprocher une autre version du document trouvée dans le même PDF."""
        return corriger(sid, lambda s, p: changer_exemplaire(s, corps.get("cote", ""), int(corps.get("index", -1)), p))

    @app.post("/api/sessions/{sid}/lignes/confirmer")
    def api_confirmer_lignes(sid: str, corps: dict = Body(...)):
        """Confirme en une fois les lignes vérifiées par l'utilisateur ({ids: [...]})."""
        return corriger(sid, lambda s, p: confirmer_lignes(s, list(corps.get("ids") or [])))

    @app.post("/api/sessions/{sid}/lignes")
    def api_ajouter_ligne(sid: str, corps: dict = Body(...)):
        return corriger(sid, lambda s, p: ajouter_ligne(s, corps.get("cote", ""), corps, p))

    @app.delete("/api/sessions/{sid}/lignes/{lid}")
    def api_supprimer_ligne(sid: str, lid: str):
        return corriger(sid, lambda s, p: supprimer_ligne(s, lid, p))

    @app.put("/api/sessions/{sid}/soldes")
    def api_soldes(sid: str, corps: dict = Body(...)):
        return corriger(sid, lambda s, p: modifier_soldes(s, corps.get("cote", ""), corps))

    @app.get("/api/sessions/{sid}/page")
    def api_page(sid: str, cote: str, page: int):
        """Image d'une page de la pièce, à l'endroit, pour vérifier une ligne lue. Seules les pièces de ce
        rapprochement sont servies (aucun chemin fourni par le navigateur)."""
        s, _ = charger(sid)
        if cote not in ("banque", "compta"):
            raise HTTPException(400, "Côté inconnu")
        doc = s.banque if cote == "banque" else s.compta
        chemin = trouver_piece(doc.fichier)
        if chemin is None or chemin.suffix.lower() != ".pdf":
            raise HTTPException(404, "Pièce introuvable : elle a été déplacée ou supprimée.")
        import pymupdf

        with pymupdf.open(chemin) as pdf:
            if not 1 <= page <= len(pdf):
                raise HTTPException(404, "Page introuvable")
            rot = int(doc.rotations.get(str(page), 0))
            m = pymupdf.Matrix(110 / 72, 110 / 72)
            pix = pdf[page - 1].get_pixmap(matrix=m.prerotate(rot) if rot else m)
            return Response(pix.tobytes("png"), media_type="image/png", headers={"Cache-Control": "max-age=600"})

    def trouver_piece(fichier: str) -> Path | None:
        """La pièce à son emplacement d'origine, ou rangée depuis (même nom) dans l'espace de travail."""
        p = Path(fichier)
        if p.is_file():
            return p
        for d in (esp.dossier_banque, esp.dossier_compta, esp.racine / "2_TRAITES"):
            trouve = next((x for x in d.rglob(p.name) if x.is_file()), None) if d.is_dir() else None
            if trouve:
                return trouve
        return None

    @app.post("/api/sessions/{sid}/classer")
    def api_classer(sid: str, corps: dict = Body(...)):
        s, _ = charger(sid, modification=True)
        ids = corps.get("lignes") or [corps["ligne"]]
        for lid in ids:
            reclasser(s, lid, esp.stockage.parametres(), categorie=corps.get("categorie"), compte=corps.get("compte"),
                      libelle=corps.get("libelle"), action=corps.get("action"))
        # Apprentissage : mémoriser la règle si l'utilisateur le demande.
        if corps.get("memoriser") and corps.get("compte"):
            p = esp.stockage.parametres()
            idx = s.index()
            motif = compact(idx[ids[0]].libelle)[:12]
            if motif:
                p.regles.insert(0, Regle(motif, corps.get("categorie") or "Règle personnalisée", corps["compte"],
                                         corps.get("libelle") or corps.get("categorie") or "", "tous",
                                         corps.get("action") or "a_comptabiliser"))
                esp.stockage.ecrire_parametres(p)
        sauver(s)
        return vue(s)

    @app.post("/api/sessions/{sid}/relancer")
    def api_relancer(sid: str):
        s, _ = charger(sid, modification=True)
        relancer(s, esp.stockage.parametres())
        sauver(s)
        return vue(s)

    @app.post("/api/sessions/{sid}/compte")
    def api_compte(sid: str, corps: dict = Body(...)):
        s, _ = charger(sid, modification=True)
        for k in ("intitule", "banque", "compte_comptable", "journal", "devise", "numero_bancaire"):
            if k in corps and corps[k] is not None:
                setattr(s.compte, k, str(corps[k]).strip())
        esp.stockage.enregistrer_compte(s.compte)
        s.trace("compte modifié", **{k: v for k, v in corps.items() if v is not None})
        sauver(s)
        return vue(s)

    @app.post("/api/sessions/{sid}/precedent")
    def api_precedent(sid: str, corps: dict = Body(...)):
        s, _ = charger(sid, modification=True)
        prec = dict(s.precedent or {})
        for k in ("solde_banque", "solde_compta", "fin"):
            if corps.get(k) not in (None, ""):
                prec[k] = str(corps[k]).replace(" ", "").replace(" ", "").replace(",", ".") if k != "fin" else corps[k]
        s.precedent = prec
        esp.stockage.ecrire(f"precedent:{s.compte.id}", prec)
        s.trace("rapprochement précédent saisi", **prec)
        report_ouverture(s, esp.stockage.parametres())  # l'écart d'ouverture devient un suspens reporté
        relancer(s, esp.stockage.parametres())
        sauver(s)
        return vue(s)

    @app.post("/api/sessions/{sid}/note")
    def api_note(sid: str, corps: dict = Body(...)):
        s, _ = charger(sid, modification=True)
        s.note = corps.get("note", "")
        sauver(s)
        return {"ok": True}

    @app.get("/api/sessions/{sid}/apercu.pdf")
    def apercu(sid: str):
        s, _ = charger(sid)
        fd, nom = tempfile.mkstemp(prefix="facil_rappro_apercu_", suffix=".pdf")
        os.close(fd)
        sortie = Path(nom)
        rapports.pdf(vue(s), esp.stockage.entreprise(), sortie, chemin_ressource("facil_rappro/web/assets/logo-facil.png"))
        # Affiché dans l'application (cadre intégré) ; le fichier temporaire est supprimé une fois envoyé.
        return FileResponse(sortie, media_type="application/pdf", filename=f"Apercu_{rapports.nom_fichier(vue(s))}.pdf",
                            content_disposition_type="inline", background=BackgroundTask(sortie.unlink, missing_ok=True))

    @app.post("/api/sessions/{sid}/valider")
    def valider(sid: str, corps: dict = Body(default={})):
        s, _ = charger(sid)
        if s.statut == "valide":
            raise HTTPException(400, "Ce rapprochement est déjà validé.")
        from .moteur import controles as _controles

        anomalies = [c["code"] for c in _controles(s, esp.stockage.parametres()) if c["statut"] == "erreur"]
        if anomalies and not corps.get("forcer"):
            raise HTTPException(409, f"Anomalies à lever ou à confirmer avant validation : {', '.join(anomalies)}.")
        ent = esp.stockage.entreprise()
        if corps.get("utilisateur"):
            ent["utilisateur"] = corps["utilisateur"]
        s.statut = "valide"
        s.valide_le = datetime.now().isoformat(timespec="seconds")
        s.valide_par = corps.get("utilisateur") or ent.get("utilisateur") or os.environ.get("USERNAME", "")
        s.trace("validation", par=s.valide_par)
        v = vue(s)
        v["entreprise"] = ent
        dossier = esp.dossier_traite(s.compte.intitule or s.compte.compte_comptable, s.debut, s.fin)
        base = rapports.nom_fichier(v)
        produits = {
            "excel": str(rapports.excel(v, ent, dossier / f"{base}.xlsx")),
            "pdf": str(rapports.pdf(v, ent, dossier / f"{base}.pdf", chemin_ressource("facil_rappro/web/assets/logo-facil.png"))),
            "csv": str(rapports.csv_ecritures(v, dossier / f"{base}_ecritures_import.csv")),
        }
        sources = esp.archiver_sources([s.banque.fichier, s.compta.fichier], dossier)
        # Les autres brouillons qui utilisaient les mêmes fichiers sont caducs.
        for autre in esp.stockage.sessions("brouillon"):
            if autre["id"] != s.id and set(autre["fichiers"]) & {s.banque.fichier, s.compta.fichier}:
                esp.stockage.supprimer_session(autre["id"])
        audit = {
            "application": f"{PRODUIT_COMPLET} {__version__}", "editeur": EDITEUR, "valide_le": s.valide_le,
            "valide_par": s.valide_par, "compte": asdict(s.compte), "periode": [en_json(s.debut), en_json(s.fin)],
            "sources": [{"fichier": Path(x).name, "sha256": h} for x, h in
                        ((s.banque.fichier, s.banque.empreinte), (s.compta.fichier, s.compta.empreinte))],
            "etat": v["etat"], "controles": v["controles"], "ecritures": v["ecritures"], "journal": s.journal,
            "produits": {k: Path(x).name for k, x in produits.items()},
        }
        (dossier / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        donnees = session_en_json(s)
        donnees["report"] = en_json(suspens_pour_suite(s))
        donnees["produits"] = produits
        donnees["sources_archivees"] = sources
        esp.stockage.enregistrer_session(donnees, str(dossier))
        chaines = chainer_suivant(s, donnees["report"])
        return {"dossier": str(dossier), "produits": produits, "sources": sources, "chaines": chaines}

    def chainer_suivant(s, report: dict) -> list[str]:
        """Le brouillon de la période suivante du même compte, s'il existe déjà, reprend ce rapprochement."""
        suivants = sorted((x for x in esp.stockage.sessions("brouillon")
                           if x["compte_id"] == s.compte.id and x["debut"] and s.fin and x["debut"] > s.fin.isoformat()),
                          key=lambda x: x["debut"])
        if not suivants:
            return []
        suivant, _ = charger(suivants[0]["id"], modification=True)
        rattacher_precedent(suivant, report, esp.stockage.parametres())
        sauver(suivant)
        JOURNAL.info("Rapprochement %s : précédent validé repris (%s)", suivant.id, s.id)
        return [suivant.id]

    # ── Historique et fichiers produits ──
    def sessions_analyse(comptes: str, du: str, au: str, brouillons: bool):
        from datetime import date as _date

        try:
            d1 = _date.fromisoformat(du) if du else None
            d2 = _date.fromisoformat(au) if au else None
        except ValueError as e:
            raise HTTPException(400, "Date invalide (AAAA-MM-JJ).") from e
        voulus = {c for c in comptes.split(",") if c} if comptes else None
        out = []
        for x in esp.stockage.sessions():
            if x["statut"] != "valide" and not brouillons:
                continue
            if voulus is not None and x["compte_id"] not in voulus:
                continue
            if (d2 and x["debut"] and x["debut"] > d2.isoformat()) or (d1 and x["fin"] and x["fin"] < d1.isoformat()):
                continue
            try:
                out.append(session_depuis_json(esp.stockage.session(x["id"]) or {}))
            except Exception:  # brouillon illisible : ignoré dans l'analyse
                continue
        return out, d1, d2

    @app.get("/api/analyse")
    def api_analyse(comptes: str = "", du: str = "", au: str = "", brouillons: bool = True):
        """Tableau de bord : rapprochements des comptes et de la période choisis (brouillons inclus par défaut)."""
        from .analyse import analyser

        sessions, d1, d2 = sessions_analyse(comptes, du, au, brouillons)
        a = analyser(sessions, esp.stockage.parametres(), d1, d2)
        a["comptes"] = [{"id": c.id, "intitule": c.intitule or c.numero_bancaire or c.compte_comptable}
                        for c in esp.stockage.comptes()]
        annees = sorted({(x["debut"] or "")[:4] for x in esp.stockage.sessions() if x["debut"]} - {""}, reverse=True)
        a["annees"] = annees
        return a

    @app.get("/api/analyse/dossier.{ext}")
    def api_dossier(ext: str, comptes: str = "", du: str = "", au: str = "", brouillons: bool = True):
        """Dossier de rapprochement de la période (PDF à remettre, Excel avec les données pour tableaux croisés)."""
        from .analyse import analyser, dossier_excel
        from .dossier import generer as dossier_pdf

        if ext not in ("pdf", "xlsx"):
            raise HTTPException(404, "Format inconnu")
        sessions, d1, d2 = sessions_analyse(comptes, du, au, brouillons)
        a = analyser(sessions, esp.stockage.parametres(), d1, d2)
        fd, nom = tempfile.mkstemp(prefix="facil_rappro_dossier_", suffix="." + ext)
        os.close(fd)
        sortie = Path(nom)
        ent = esp.stockage.entreprise()
        if ext == "pdf":
            dossier_pdf(a, ent, sortie, chemin_ressource("facil_rappro/web/assets/dossier"), d1, d2)
        else:
            dossier_excel(a, ent, sortie, d1, d2)
        suffixe = f"{du or 'debut'}_{au or 'fin'}"
        return FileResponse(sortie, filename=f"Dossier_rapprochement_{suffixe}.{ext}",
                            content_disposition_type="inline" if ext == "pdf" else "attachment",
                            background=BackgroundTask(sortie.unlink, missing_ok=True))

    @app.get("/api/rapprochements")
    def rapprochements():
        """Sélecteur rapide (en-tête de toutes les pages) : brouillons avec leur état, puis derniers validés."""
        p = esp.stockage.parametres()
        out = []
        for x in esp.stockage.sessions("brouillon") + esp.stockage.sessions("valide")[:8]:
            d = esp.stockage.session(x["id"]) or {}
            try:
                s = session_depuis_json(d)
                e = etat(s, p)
                resume = {"statut_ecart": e["statut"], "ecart": en_json(e["ecart"]),
                          "a_traiter": e["nb_non_pointees_banque"] + e["nb_non_pointees_compta"],
                          "devise": s.compte.devise or s.banque.devise}
            except Exception:  # brouillon illisible : on le liste quand même, sans résumé
                resume = {}
            out.append({"id": x["id"], "statut": x["statut"], "intitule": x["intitule"], "debut": x["debut"],
                        "fin": x["fin"], "valide_le": x["valide_le"], **resume})
        return out

    @app.get("/api/historique")
    def historique():
        out = []
        for x in esp.stockage.sessions("valide"):
            d = esp.stockage.session(x["id"]) or {}
            out.append({**x, "produits": d.get("produits", {}), "valide_par": d.get("valide_par", ""),
                        "ecart": None})
        return out

    @app.get("/api/telecharger")
    def telecharger(chemin: str):
        p = dans_espace(chemin)
        if not p.is_file():
            raise HTTPException(404, "Fichier introuvable")
        return FileResponse(p, filename=p.name)

    @app.post("/api/ouvrir")
    def ouvrir(corps: dict = Body(...)):
        p = dans_espace(corps.get("chemin") or str(esp.racine))
        if not p.exists():
            raise HTTPException(404, "Dossier introuvable")
        systeme.ouvrir_dossier(p)
        return {"ok": True, "chemin": str(p)}

    @app.post("/api/ouvrir-lien")
    def ouvrir_lien(corps: dict = Body(...)):
        url = str(corps.get("url") or "")
        if not systeme.lien_autorise(url):
            raise HTTPException(400, "Lien refusé : seuls https, http et mailto sont ouverts")
        systeme.ouvrir_lien(url)
        return {"ok": True}

    # ── Paramètres ──
    @app.get("/api/entreprise")
    def lire_entreprise():
        return esp.stockage.entreprise()

    @app.put("/api/entreprise")
    def ecrire_entreprise(corps: dict = Body(...)):
        ent = {**esp.stockage.entreprise(), **{k: v for k, v in corps.items() if k != "logo"}}
        esp.stockage.ecrire("entreprise", ent)
        return ent

    @app.post("/api/entreprise/logo")
    async def logo(fichier: UploadFile = File(...)):
        ext = Path(fichier.filename or "logo.png").suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg"):
            raise HTTPException(400, "Logo attendu au format PNG ou JPG.")
        cible = esp.racine / "3_PARAMETRES" / f"logo_entreprise{ext}"
        with open(cible, "wb") as out:
            shutil.copyfileobj(fichier.file, out)
        ent = esp.stockage.entreprise()
        ent["logo"] = str(cible)
        esp.stockage.ecrire("entreprise", ent)
        return ent

    @app.get("/api/entreprise/logo")
    def lire_logo():
        ent = esp.stockage.entreprise()
        if not ent.get("logo") or not Path(ent["logo"]).exists():
            raise HTTPException(404)
        return FileResponse(ent["logo"])

    @app.get("/api/parametres")
    def lire_parametres():
        p = esp.stockage.parametres()
        return en_json({**{k: v for k, v in asdict(p).items() if k != "regles"}, "regles": [asdict(r) for r in p.regles]})

    @app.put("/api/parametres")
    def ecrire_parametres(corps: dict = Body(...)):
        p = esp.stockage.parametres()
        for k in ("fenetre_jours", "taille_max_combinaison", "jours_suspens_ancien"):
            if k in corps:
                setattr(p, k, int(corps[k]))
        if "tolerance_arrondi" in corps:
            p.tolerance_arrondi = Decimal(str(corps["tolerance_arrondi"]))
        if "regles" in corps:
            p.regles = [Regle(**r) for r in corps["regles"]] if corps["regles"] else list(REGLES_DEFAUT)
        esp.stockage.ecrire_parametres(p)
        return lire_parametres()

    @app.get("/api/journal")
    def lire_journal():
        return {"detaille": J.detaille(), "fichier": str(J.chemin_journal())}

    @app.put("/api/journal")
    def ecrire_journal(corps: dict = Body(...)):
        actif = bool(corps.get("detaille"))
        esp.stockage.ecrire("journal_detaille", actif)
        J.regler(actif)
        return lire_journal()

    @app.get("/api/comptes")
    def comptes():
        return [asdict(c) for c in esp.stockage.comptes()]

    @app.put("/api/comptes")
    def ecrire_compte(corps: dict = Body(...)):
        return asdict(esp.stockage.enregistrer_compte(Compte(**{k: str(v) for k, v in corps.items() if k in Compte.__dataclass_fields__})))

    @app.delete("/api/comptes/{cid}")
    def supprimer_compte(cid: str):
        esp.stockage.supprimer_compte(cid)
        return {"ok": True}

    @app.get("/api/suggestions")
    def suggestions():
        """Autocomplétion : comptes, catégories et libellés déjà utilisés (aucune ressaisie)."""
        p = esp.stockage.parametres()
        comptes = {r.compte: r.categorie for r in p.regles}
        categories = {r.categorie for r in p.regles}
        libelles = {r.libelle for r in p.regles}
        journaux = {c.journal for c in esp.stockage.comptes() if c.journal}
        banques = {c.banque for c in esp.stockage.comptes() if c.banque}
        for x in esp.stockage.sessions():
            d = esp.stockage.session(x["id"]) or {}
            for c in d.get("classements", {}).values():
                if c.get("compte"):
                    comptes.setdefault(c["compte"], c.get("categorie", ""))
                if c.get("categorie"):
                    categories.add(c["categorie"])
                if c.get("libelle"):
                    libelles.add(c["libelle"])
        for c in esp.stockage.comptes():
            if c.compte_comptable:
                comptes.setdefault(c.compte_comptable, c.intitule)
        return {"comptes": [{"compte": k, "libelle": v} for k, v in sorted(comptes.items())],
                "categories": sorted(categories), "libelles": sorted(x for x in libelles if x),
                "journaux": sorted(journaux), "banques": sorted(banques)}

    # ── Mises à jour ──
    @app.get("/api/mise-a-jour")
    def verifier_maj():
        return mises_a_jour.verifier()

    @app.post("/api/mise-a-jour/installer")
    def installer_maj():
        return mises_a_jour.telecharger_et_installer()

    @app.get("/api/nouveautes")
    def api_nouveautes():
        """Nouveautés de la version installée, et si l'utilisateur les a déjà vues."""
        from .nouveautes import nouveautes

        return {"version": __version__, "points": nouveautes(__version__),
                "deja_vues": esp.stockage.lire("nouveautes_vues", "") == __version__}

    @app.post("/api/nouveautes/vues")
    def api_nouveautes_vues():
        esp.stockage.ecrire("nouveautes_vues", __version__)
        return {"ok": True}

    @app.post("/api/au-revoir")
    def au_revoir():
        """La fenêtre se ferme (pagehide) : le lanceur arrête le serveur peu après, sauf rechargement."""
        return {"ok": True}

    @app.get("/api/version")
    def version():
        return {"version": __version__, "produit": PRODUIT_COMPLET, "editeur": EDITEUR}

    # ── Interface et aide ──
    aide = chemin_ressource("aide")
    if aide.exists():
        app.mount("/aide", StaticFiles(directory=aide, html=True), name="aide")

    @app.get("/")
    def racine():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/aide")
    def aide_absente():
        return RedirectResponse("/#aide")

    app.mount("/", StaticFiles(directory=WEB), name="web")
    return app
