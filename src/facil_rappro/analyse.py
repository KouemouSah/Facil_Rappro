"""Analyse et dossier annuel des rapprochements (plusieurs périodes, un ou plusieurs comptes).

Ce que les données permettent, et seulement cela : les comptes de banque (52) tels que rapprochés.
- Frais et agios bancaires par mois : lignes de frais/agios du relevé + frais retenus dans des virements
  (pointages « frais »), comptés une fois.
- Encaissements et décaissements bancaires par mois : lignes réelles du relevé (les frais inclus n'y sont pas
  ajoutés une seconde fois).
- Suspens ouverts à la fin de chaque période, avec leur ancienneté.
- Qualité : taux de pointage, montants à identifier (4711), écart final.
Ce n'est pas une analyse financière de l'entreprise : ni chiffre d'affaires, ni charges par nature, ni tiers fiables.

Périodes qui se chevauchent pour un même compte (deux brouillons tirés de fichiers différents) : une seule est
retenue (validée d'abord, sinon la plus récente), pour ne jamais compter deux fois les mêmes opérations.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .modeles import ZERO, en_json
from .moteur import Parametres, Session, etat, non_pointees

FRAIS, AGIOS = "Frais bancaires", "Agios et intérêts débiteurs"


def _nature_charge(compte: str, categorie: str) -> str | None:
    c = (categorie or "").lower()
    if compte == "6745" or "agio" in c or "intérêts débiteurs" in c:
        return AGIOS
    if compte == "6318" or "frais" in c or "commission" in c:
        return FRAIS
    return None


def _mois(d: date | None) -> str:
    return d.strftime("%Y-%m") if d else ""


def retenir(sessions: list[Session]) -> tuple[list[Session], list[Session]]:
    """Une période par compte et par intervalle : (retenues, écartées pour chevauchement)."""
    ordre = sorted(sessions, key=lambda s: (s.statut != "valide", s.valide_le or "", s.cree_le or ""), reverse=False)
    # Validées d'abord ; parmi les brouillons, le plus récent d'abord.
    ordre = [s for s in ordre if s.statut == "valide"] + sorted(
        (s for s in ordre if s.statut != "valide"), key=lambda s: s.cree_le or "", reverse=True)
    retenues: list[Session] = []
    ecartees: list[Session] = []
    for s in ordre:
        chevauche = any(r.compte.id == s.compte.id and s.debut and s.fin and r.debut and r.fin
                        and s.debut <= r.fin and r.debut <= s.fin for r in retenues)
        (ecartees if chevauche else retenues).append(s)
    return sorted(retenues, key=lambda s: (s.compte.intitule, s.debut or date.min)), ecartees


def _regle(p: Parametres, ligne):
    return next((r for r in p.regles if r.s_applique(ligne)), None)


def lignes_plates(s: Session, p: Parametres) -> list[dict]:
    """Une ligne par opération réelle (hors suspens reportés de la période précédente, déjà comptés avant), avec
    ses dimensions : prête pour un tableau croisé dynamique."""
    pointe = {i: pt for pt in s.pointages for i in pt.banque + pt.compta}
    out = []
    for ligne in s.banque.lignes + s.compta.lignes:
        if ligne.id.startswith("R"):
            continue
        c = s.classements.get(ligne.id, {})
        pt = pointe.get(ligne.id)
        regle = _regle(p, ligne) if ligne.cote == "banque" else None
        specifique = regle is not None and regle.motif != "."
        categorie = c.get("categorie") or (regle.categorie if specifique else "")
        compte = c.get("compte") or (regle.compte if specifique else "")
        if not categorie:
            categorie = "Opérations rapprochées" if pt else ("Encaissement à identifier" if ligne.flux > 0
                                                              else "Décaissement à identifier")
        traitement = ("Rapprochée" if pt else {"a_comptabiliser": "À comptabiliser", "suspens": "Suspens",
                                               "ignorer": "Ignorée"}.get(c.get("action", ""), "Suspens"))
        out.append({
            "rapprochement": s.id, "compte": s.compte.intitule or s.banque.numero_compte, "compte_id": s.compte.id,
            "periode": f"{s.debut} → {s.fin}", "statut": "Validé" if s.statut == "valide" else "Brouillon",
            "mois": _mois(ligne.date), "date": ligne.date, "cote": "Banque" if ligne.cote == "banque" else "Comptabilité",
            "libelle": ligne.libelle, "montant": ligne.flux, "sens": "Entrée" if ligne.flux > 0 else "Sortie",
            "categorie": categorie, "compte_comptable": compte, "traitement": traitement,
            "lettrage": pt.code if pt else "", "charge": _nature_charge(compte, categorie) if ligne.cote == "banque" else None,
        })
    return out


def _frais_inclus(s: Session) -> list[dict]:
    """Frais retenus par la banque à l'intérieur d'un virement (pointages « frais ») : une charge, pas un flux."""
    idx = s.index()
    out = []
    for pt in s.pointages:
        if pt.mode == "frais" and pt.ecart < 0 and pt.banque and pt.banque[0] in idx:
            b = idx[pt.banque[0]]
            out.append({"mois": _mois(b.date), "montant": -pt.ecart, "libelle": f"Frais inclus dans « {b.libelle} »",
                        "compte": s.compte.intitule, "date": b.date})
    return out


def analyser(sessions: list[Session], p: Parametres, du: date | None = None, au: date | None = None) -> dict:
    retenues, ecartees = retenir(sessions)
    dans = lambda d: d is not None and (du is None or d >= du) and (au is None or d <= au)  # noqa: E731
    lignes, periodes, suspens = [], [], []
    conc: dict[str, dict] = {}
    soldes: dict[str, dict] = {}
    tous_delais: list[dict] = []
    frais_mois: dict[str, dict[str, Decimal]] = {}
    frais_inclus = ZERO
    flux_mois: dict[str, dict[str, Decimal]] = {}
    for s in retenues:
        e = etat(s, p)
        rows = [x for x in lignes_plates(s, p) if dans(x["date"])]
        lignes += rows
        for x in rows:
            if x["cote"] != "Banque":
                continue
            f = flux_mois.setdefault(x["mois"], {"entrees": ZERO, "sorties": ZERO})
            f["entrees" if x["montant"] > 0 else "sorties"] += abs(x["montant"])
            if x["charge"] and x["montant"] < 0:
                c = frais_mois.setdefault(x["mois"], {FRAIS: ZERO, AGIOS: ZERO})
                c[x["charge"]] += -x["montant"]
        for fi in _frais_inclus(s):
            if dans(fi["date"]):
                frais_mois.setdefault(fi["mois"], {FRAIS: ZERO, AGIOS: ZERO})[FRAIS] += fi["montant"]
                frais_inclus += fi["montant"]
        for m, v in concordance(s).items():
            if not dans(date.fromisoformat(m + "-15")) and (du or au):
                continue
            cible = conc.setdefault(m, {"banque_entrees": ZERO, "banque_sorties": ZERO, "compta_entrees": ZERO,
                                        "compta_sorties": ZERO, "causes": {}})
            for k in ("banque_entrees", "banque_sorties", "compta_entrees", "compta_sorties"):
                cible[k] += v[k]
            for k, c in v["causes"].items():
                t = cible["causes"].setdefault(k, {"montant": ZERO, "exemples": []})
                t["montant"] += c["montant"]
                t["exemples"] = (t["exemples"] + c["exemples"])[:3]
        for m, v in soldes_fin_de_mois(s).items():
            if not (du or au) or dans(date.fromisoformat(m + "-15")):
                soldes.setdefault(m, {}).update({k: soldes.get(m, {}).get(k, ZERO) + x for k, x in v.items()})
        tous_delais += [d_ for d_ in delais(s) if dans(d_["date_banque"])]
        nb, nc = non_pointees(s)
        ouverts = [x for x in nb + nc if s.classements.get(x.id, {}).get("action") != "a_comptabiliser"]
        for x in ouverts:
            suspens.append({"compte": s.compte.intitule, "periode_fin": s.fin, "cote": "Banque" if x.cote == "banque"
                            else "Comptabilité", "date": x.date, "libelle": x.libelle, "montant": x.flux,
                            "anciennete": (s.fin - x.date).days if s.fin and x.date else None})
        a_identifier = sum((abs(x.flux) for x in nb if s.classements.get(x.id, {}).get("compte") == "4711"), ZERO)
        periodes.append({
            "id": s.id, "compte": s.compte.intitule or s.banque.numero_compte, "compte_id": s.compte.id,
            "debut": s.debut, "fin": s.fin, "statut": "Validé" if s.statut == "valide" else "Brouillon",
            "solde_banque": s.banque.solde_cloture, "solde_compta": s.compta.solde_cloture, "ecart": e["ecart"],
            "statut_ecart": e["statut"], "taux_pointage": e["taux_pointage"], "nb_suspens": len(ouverts),
            "montant_suspens": sum((x.flux for x in ouverts), ZERO), "a_identifier": a_identifier,
            "devise": s.compte.devise or s.banque.devise,
        })
    mois = sorted(set(flux_mois) | set(frais_mois))
    concordance_mois = []
    for m in sorted(conc):
        v = conc[m]
        net = (v["banque_entrees"] - v["banque_sorties"]) - (v["compta_entrees"] - v["compta_sorties"])
        causes = [{"cle": k, "libelle": CAUSES[k], **c} for k, c in sorted(
            v["causes"].items(), key=lambda kv: -abs(kv[1]["montant"])) if c["montant"]]
        concordance_mois.append({"mois": m, **{k: v[k] for k in ("banque_entrees", "banque_sorties",
                                 "compta_entrees", "compta_sorties")}, "ecart": net, "causes": causes})
    stats_delais = {}
    for sens in ("Entrée", "Sortie"):
        js = sorted(x["jours"] for x in tous_delais if x["sens"] == sens)
        if js:
            stats_delais[sens] = {"n": len(js), "moyenne": round(sum(js) / len(js), 1), "mediane": js[len(js) // 2],
                                  "max": max(js, key=abs)}
    anciennete: dict[str, dict] = {}
    for x in suspens:
        t = anciennete.setdefault(_tranche(x["anciennete"]), {"nombre": 0, "montant": ZERO})
        t["nombre"] += 1
        t["montant"] += abs(x["montant"])
    banque_rows = [x for x in lignes if x["cote"] == "Banque"]
    natures: dict[str, dict] = {}
    for x in banque_rows:
        n = "Frais et agios" if x["charge"] else nature(x["libelle"])
        t = natures.setdefault(n, {"entrees": ZERO, "sorties": ZERO, "nombre": 0})
        t["entrees" if x["montant"] > 0 else "sorties"] += abs(x["montant"])
        t["nombre"] += 1
    total_frais = sum((v[FRAIS] for v in frais_mois.values()), ZERO)
    total_agios = sum((v[AGIOS] for v in frais_mois.values()), ZERO)
    resultat = en_json({
        "periodes": periodes, "mois": mois, "lignes": lignes,
        "frais_mois": [{"mois": m, **{k: frais_mois.get(m, {}).get(k, ZERO) for k in (FRAIS, AGIOS)}} for m in mois],
        "flux_mois": [{"mois": m, **flux_mois.get(m, {"entrees": ZERO, "sorties": ZERO})} for m in mois],
        "suspens": sorted(suspens, key=lambda x: -(x["anciennete"] or 0)),
        "indicateurs": {
            "frais": total_frais, "agios": total_agios, "charges_bancaires": total_frais + total_agios,
            "frais_inclus": frais_inclus,
            "entrees": sum((v["entrees"] for v in flux_mois.values()), ZERO),
            "sorties": sum((v["sorties"] for v in flux_mois.values()), ZERO),
            "nb_periodes": len(periodes), "nb_brouillons": sum(1 for x in periodes if x["statut"] == "Brouillon"),
            "suspens_nb": len(suspens), "suspens_montant": sum((abs(x["montant"]) for x in suspens), ZERO),
            "a_identifier": sum((x["a_identifier"] for x in periodes), ZERO),
            "ecart_max": max((abs(x["ecart"]) for x in periodes), default=ZERO),
        },
        "ecartees": [{"id": s.id, "compte": s.compte.intitule, "debut": s.debut, "fin": s.fin} for s in ecartees],
        "series": [FRAIS, AGIOS],
        "concordance": concordance_mois,
        "soldes_mois": _reporter(soldes),
        "delais": stats_delais,
        "delais_anormaux": sorted((x for x in tous_delais if abs(x["jours"]) > 10), key=lambda x: -abs(x["jours"]))[:15],
        "anciennete": [{"tranche": t, **anciennete[t]} for t in ("0 à 30 jours", "31 à 60 jours", "61 à 90 jours",
                                                                 "Plus de 90 jours", "Inconnue") if t in anciennete],
        "operations_significatives": sorted(banque_rows, key=lambda x: -abs(x["montant"]))[:10],
        "natures": [{"nature": k, **v} for k, v in sorted(natures.items(), key=lambda kv: -(kv[1]["entrees"]
                                                                                              + kv[1]["sorties"]))],
    })
    resultat["constats"] = constats(resultat)
    return resultat


# ── Analyses d'expert : concordance des flux, soldes, délais, ancienneté, opérations, natures, constats ────────
CAUSES = {
    "decalage": "Décalage de période (comptabilisé un autre mois que l'opération bancaire)",
    "global": "Frais comptabilisés en une écriture globale",
    "montant": "Différence de montant sur une opération rapprochée (frais retenus, arrondi)",
    "non_compta": "Opérations bancaires non encore comptabilisées",
    "suspens": "Écritures comptables pas encore passées en banque (suspens)",
    "anterieur": "Dénouement d'un suspens de la période précédente",
}


def concordance(s: Session) -> dict[str, dict]:
    """Mois par mois : mouvements banque contre mouvements du compte 52, et l'écart décomposé EXACTEMENT par
    cause. Pour chaque ensemble rapproché, la contribution d'un mois est (flux banque du mois − flux compta du
    mois) : nulle si tout tombe le même mois au même montant, sinon un décalage, une différence ou des frais
    globaux. Les lignes non rapprochées et les reports de la période précédente complètent la décomposition."""
    out: dict[str, dict] = {}

    def mois(m: str) -> dict:
        return out.setdefault(m, {"banque_entrees": ZERO, "banque_sorties": ZERO, "compta_entrees": ZERO,
                                  "compta_sorties": ZERO, "causes": {}})

    def cause(m: str, cle: str, montant: Decimal, exemple: str) -> None:
        if not montant:
            return
        c = mois(m)["causes"].setdefault(cle, {"montant": ZERO, "exemples": []})
        c["montant"] += montant
        if len(c["exemples"]) < 3:
            c["exemples"].append(exemple)

    for ligne in s.banque.lignes + s.compta.lignes:
        if ligne.id.startswith("R") or not ligne.date:
            continue
        cote = "banque" if ligne.cote == "banque" else "compta"
        mois(_mois(ligne.date))[f"{cote}_{'entrees' if ligne.flux > 0 else 'sorties'}"] += abs(ligne.flux)
    idx = s.index()
    pointees = set()
    for pt in s.pointages:
        lb = [idx[i] for i in pt.banque if i in idx]
        lc = [idx[i] for i in pt.compta if i in idx]
        pointees |= {x.id for x in lb + lc}
        contrib: dict[str, Decimal] = {}
        for x in lb:
            if x.date:
                contrib[_mois(x.date)] = contrib.get(_mois(x.date), ZERO) + x.flux
        for x in lc:
            if x.date and not x.id.startswith("R"):
                contrib[_mois(x.date)] = contrib.get(_mois(x.date), ZERO) - x.flux
        anterieur = any(x.id.startswith("R") for x in lc)
        mois_b = {_mois(x.date) for x in lb if x.date}
        mois_c = {_mois(x.date) for x in lc if x.date and not x.id.startswith("R")}
        cle = ("global" if pt.mode == "frais_global" else "anterieur" if anterieur
               else "decalage" if mois_b != mois_c else "montant")
        tete = (lc or lb) if pt.mode == "frais_global" else (lb or lc)  # l'écriture globale se nomme côté compta
        libelle = tete[0].libelle if tete else ""
        for m, v in contrib.items():
            cause(m, cle, v, f"{pt.code} · {libelle[:40]} · {_fr(abs(v))}")
    for x in s.banque.lignes + s.compta.lignes:
        if x.id in pointees or x.id.startswith("R") or not x.date:
            continue
        if x.cote == "banque":
            cause(_mois(x.date), "non_compta", x.flux, f"{x.libelle[:40]} · {_fr(abs(x.flux))}")
        else:
            cause(_mois(x.date), "suspens", -x.flux, f"{x.libelle[:40]} · {_fr(abs(x.flux))}")
    return out


def soldes_fin_de_mois(s: Session) -> dict[str, dict]:
    """Solde bancaire et solde comptable en fin de chaque mois (ouverture + mouvements cumulés)."""
    out: dict[str, dict] = {}
    for cle, doc in (("banque", s.banque), ("compta", s.compta)):
        solde = doc.solde_ouverture or ZERO
        for ligne in sorted((x for x in doc.lignes if not x.id.startswith("R") and x.date), key=lambda x: x.date):
            solde += ligne.flux
            out.setdefault(_mois(ligne.date), {})[cle] = solde
    return out


def delais(s: Session) -> list[dict]:
    """Délai de dénouement (jours entre l'écriture comptable et l'opération bancaire) des rapprochements 1 pour 1."""
    idx = s.index()
    out = []
    for pt in s.pointages:
        if len(pt.banque) == 1 and len(pt.compta) == 1 and pt.banque[0] in idx and pt.compta[0] in idx:
            b, c = idx[pt.banque[0]], idx[pt.compta[0]]
            if b.date and c.date and not c.id.startswith("R"):
                out.append({"sens": "Entrée" if b.flux > 0 else "Sortie", "jours": (b.date - c.date).days,
                            "libelle": b.libelle, "montant": b.flux, "date_banque": b.date, "date_compta": c.date,
                            "lettrage": pt.code, "compte": s.compte.intitule})
    return out


NATURES = [("Virement", r"\bvir|vrt|virement|transfer"), ("Chèque", r"\bchq|cheque|chèque"),
           ("Prélèvement", r"prlv|prelev"), ("Espèces", r"espece|esp\b|retrait|versement"),
           ("Carte", r"\bcb\b|carte"), ("Effet", r"\blcr\b|effet|traite")]


def nature(libelle: str) -> str:
    import re as _re

    t = libelle.lower()
    return next((n for n, motif in NATURES if _re.search(motif, t)), "Autre")


def _reporter(soldes: dict[str, dict]) -> list[dict]:
    """Un mois sans mouvement garde le solde de fin du mois précédent."""
    out, dernier = [], {}
    for m in sorted(soldes):
        dernier = {**dernier, **soldes[m]}
        out.append({"mois": m, "banque": dernier.get("banque"), "compta": dernier.get("compta")})
    return out


def _fr(v, dec: int = 0) -> str:
    from .texte import fmt_montant

    return fmt_montant(Decimal(str(v)), dec).replace("\u202f", "\u00a0")


def _mois_fr(m: str) -> str:
    noms = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
            "novembre", "décembre"]
    return f"{noms[int(m[5:7]) - 1]} {m[:4]}" if m else ""


def constats(a: dict) -> list[dict]:
    """Ce qu'un expert-comptable retient des chiffres, et ce qu'il recommande. Chaque constat cite ses montants ;
    aucun n'est écrit si les données ne le justifient pas."""
    ind, out = a["indicateurs"], []
    charges, sorties = Decimal(str(ind["charges_bancaires"])), Decimal(str(ind["sorties"]))
    if charges:
        mois_max = max(a["frais_mois"], key=lambda x: x["Frais bancaires"] + x["Agios et intérêts débiteurs"])
        total_max = mois_max["Frais bancaires"] + mois_max["Agios et intérêts débiteurs"]
        nb = max(1, len(a["frais_mois"]))
        part = f", soit {charges / sorties * 100:.2f} % des décaissements".replace(".", ",") if sorties else ""
        out.append({"theme": "Charges bancaires", "niveau": "info",
                    "constat": f"Les frais et agios s'élèvent à {_fr(charges)}{part} (moyenne de {_fr(charges / nb)} "
                               f"par mois). Le mois le plus coûteux est {_mois_fr(mois_max['mois'])} ({_fr(total_max)}).",
                    "recommandation": "Rapprocher ces montants des conditions tarifaires de la banque ; au-delà "
                                      "d'un seuil annuel significatif, une renégociation des commissions se justifie."})
    globales = [(m["mois"], c) for m in a["concordance"] for c in m["causes"] if c["cle"] == "global"]
    if globales:
        mois_g = max(globales, key=lambda x: x[1]["montant"])[0]
        cumul = maxi = Decimal(0)
        for _, c in globales:
            cumul += Decimal(str(c["montant"]))
            maxi = max(maxi, abs(cumul))
        out.append({"theme": "Comptabilisation des frais", "niveau": "alerte",
                    "constat": f"Les frais bancaires sont comptabilisés en une seule écriture ({_mois_fr(mois_g)}) "
                               f"et non mois par mois : entre-temps, le solde comptable s'écarte du solde réel de "
                               f"jusqu'à {_fr(maxi)}.",
                    "recommandation": "Comptabiliser les frais et agios chaque mois, à réception du relevé, pour que "
                                      "les situations intermédiaires soient justes."})
    decal = [(m["mois"], c) for m in a["concordance"] for c in m["causes"] if c["cle"] == "decalage"]
    if decal:
        total = sum((abs(Decimal(str(c["montant"]))) for _, c in decal), Decimal(0)) / 2
        exemple = max(decal, key=lambda x: abs(x[1]["montant"]))
        out.append({"theme": "Décalages de période", "niveau": "alerte",
                    "constat": f"{len({m for m, _ in decal})} mois présentent des opérations comptabilisées un autre "
                               f"mois que leur passage en banque, pour environ {_fr(total)} ; le plus important en "
                               f"{_mois_fr(exemple[0])} ({exemple[1]['exemples'][0]}).",
                    "recommandation": "Dater les écritures de banque à la date de l'opération bancaire (ou de valeur) "
                                      "et contrôler les opérations de fin de mois : c'est un point de coupure (cut-off)."})
    non_compta = [(m["mois"], c) for m in a["concordance"] for c in m["causes"] if c["cle"] == "non_compta"]
    if non_compta:
        total = sum((Decimal(str(c["montant"])) for _, c in non_compta), Decimal(0))
        out.append({"theme": "Opérations non comptabilisées", "niveau": "alerte",
                    "constat": f"Des opérations bancaires ne sont pas encore en comptabilité, pour {_fr(abs(total))} "
                               f"(mois concernés : {', '.join(_mois_fr(m) for m in sorted({m for m, _ in non_compta}))}).",
                    "recommandation": "Passer les écritures proposées dans les rapprochements (onglet « Écritures à "
                                      "passer ») avant la clôture."})
    d = a["delais"]
    if d.get("Entrée"):
        def jours(v) -> str:
            v = float(v)
            n = f"{abs(v):.1f}".rstrip("0").rstrip(".").replace(".", ",")
            return "le jour même" if abs(v) < 0.5 else f"{n} jour(s) {'après' if v > 0 else 'avant'} leur comptabilisation"

        sortie = d.get("Sortie")
        out.append({"theme": "Délais de dénouement", "niveau": "info",
                    "constat": f"Les encaissements arrivent en banque en moyenne {jours(d['Entrée']['moyenne'])} "
                               f"(jusqu'à {abs(d['Entrée']['max'])} jours)"
                               + (f" ; les décaissements, en moyenne {jours(sortie['moyenne'])}." if sortie else ".")
                               + (f" {len(a['delais_anormaux'])} opération(s) dépassent 10 jours." if a["delais_anormaux"] else ""),
                    "recommandation": "Un délai d'encaissement qui s'allonge signale des remises tardives ou des "
                                      "chèques en attente : à suivre d'une période à l'autre."})
    if ind["suspens_nb"]:
        anciens = sum(t["nombre"] for t in a["anciennete"] if t["tranche"] in ("61 à 90 jours", "Plus de 90 jours"))
        out.append({"theme": "Suspens", "niveau": "alerte" if anciens else "info",
                    "constat": f"{ind['suspens_nb']} suspens restent ouverts pour {_fr(ind['suspens_montant'])}"
                               + (f", dont {anciens} de plus de 60 jours." if anciens else "."),
                    "recommandation": "Justifier chaque suspens ancien (chèque perdu, erreur d'imputation, opération "
                                      "contestée) avant la clôture."})
    else:
        out.append({"theme": "Suspens", "niveau": "ok", "constat": "Aucun suspens ouvert en fin de période.",
                    "recommandation": ""})
    if ind["nb_brouillons"]:
        out.append({"theme": "Statut", "niveau": "alerte",
                    "constat": f"{ind['nb_brouillons']} rapprochement(s) ne sont pas validés : chiffres provisoires.",
                    "recommandation": "Valider les rapprochements avant de remettre ce dossier."})
    return out


def _tranche(jours: int | None) -> str:
    if jours is None:
        return "Inconnue"
    return "0 à 30 jours" if jours <= 30 else "31 à 60 jours" if jours <= 60 else "61 à 90 jours" if jours <= 90 \
        else "Plus de 90 jours"


# ── Dossier annuel : Excel (avec table de données prête pour un tableau croisé) et PDF ──────────────────────
def _titre_perimetre(a: dict, du: date | None, au: date | None) -> str:
    comptes = sorted({x["compte"] for x in a["periodes"]})
    fr = lambda v: date.fromisoformat(v).strftime("%d/%m/%Y") if v else ""  # noqa: E731
    debut = du.strftime("%d/%m/%Y") if du else (fr(min(x["debut"] for x in a["periodes"])) if a["periodes"] else "")
    fin = au.strftime("%d/%m/%Y") if au else (fr(max(x["fin"] for x in a["periodes"])) if a["periodes"] else "")
    periode = f"du {debut} au {fin}" if debut and fin else ""
    return f"{', '.join(comptes) or 'Aucun compte'} — {periode}"


def dossier_excel(a: dict, entreprise: dict, chemin, du=None, au=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    from .rapports import GRIS, VERT

    couleur = (entreprise.get("couleur") or VERT).lstrip("#")
    wb = Workbook()

    def feuille(ws, titre, colonnes, rangs, largeurs, montants=(), table_nom=None):
        ws.cell(1, 1, entreprise.get("nom") or "Entreprise").font = Font(bold=True, size=12)
        ws.cell(2, 1, titre).font = Font(bold=True, size=15, color=couleur)
        ws.cell(3, 1, _titre_perimetre(a, du, au)).font = Font(color=GRIS)
        for j, c in enumerate(colonnes, start=1):
            x = ws.cell(5, j, c)
            x.font, x.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=couleur)
            ws.column_dimensions[get_column_letter(j)].width = largeurs[j - 1]
        for i, r in enumerate(rangs, start=6):
            for j, v in enumerate(r, start=1):
                est_date = isinstance(v, str) and len(v) == 10 and v[4] == "-" and v[7] == "-"
                x = ws.cell(i, j, date.fromisoformat(v) if est_date else v)  # vraies dates : regroupables par mois
                if est_date:
                    x.number_format = "dd/mm/yyyy"
                elif j - 1 in montants:
                    x.number_format = "#,##0.##"
        if table_nom and rangs:
            t = Table(displayName=table_nom, ref=f"A5:{get_column_letter(len(colonnes))}{5 + len(rangs)}")
            t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium7", showRowStripes=True)
            ws.add_table(t)
        ws.freeze_panes = "A6"

    ind = a["indicateurs"]
    ws = wb.active
    ws.title = "Synthèse"
    feuille(ws, "Dossier de rapprochement — synthèse", ["Indicateur", "Valeur"], [
        ["Périodes rapprochées", ind["nb_periodes"]], ["dont brouillons (non validés)", ind["nb_brouillons"]],
        ["Frais bancaires", ind["frais"]], ["Agios et intérêts débiteurs", ind["agios"]],
        ["Total charges bancaires", ind["charges_bancaires"]], ["Encaissements bancaires", ind["entrees"]],
        ["Décaissements bancaires", ind["sorties"]], ["Suspens ouverts (nombre)", ind["suspens_nb"]],
        ["Suspens ouverts (montant)", ind["suspens_montant"]], ["Montants à identifier (4711)", ind["a_identifier"]],
        ["Écart final le plus élevé", ind["ecart_max"]]], [38, 20], montants={1})
    ws.cell(18, 1, "Périmètre : comptes de banque rapprochés. Les frais retenus dans des virements sont comptés dans "
                   "les frais, pas une seconde fois dans les décaissements.").font = Font(italic=True, color=GRIS)
    feuille(wb.create_sheet("Périodes"), "Rapprochements de la période",
            ["Compte", "Début", "Fin", "Statut", "Solde banque", "Solde comptable", "Écart", "Taux de pointage %",
             "Suspens (nb)", "Suspens (montant)", "À identifier (4711)"],
            [[x["compte"], x["debut"], x["fin"], x["statut"], x["solde_banque"], x["solde_compta"], x["ecart"],
              x["taux_pointage"], x["nb_suspens"], x["montant_suspens"], x["a_identifier"]] for x in a["periodes"]],
            [26, 12, 12, 11, 16, 16, 12, 12, 10, 16, 16], montants={4, 5, 6, 9, 10})
    feuille(wb.create_sheet("Frais par mois"), "Frais et agios bancaires par mois",
            ["Mois", FRAIS, AGIOS, "Total"],
            [[x["mois"], x[FRAIS], x[AGIOS], x[FRAIS] + x[AGIOS]] for x in a["frais_mois"]], [12, 18, 26, 16],
            montants={1, 2, 3})
    feuille(wb.create_sheet("Flux par mois"), "Encaissements et décaissements bancaires par mois",
            ["Mois", "Encaissements", "Décaissements", "Solde des flux"],
            [[x["mois"], x["entrees"], x["sorties"], x["entrees"] - x["sorties"]] for x in a["flux_mois"]],
            [12, 18, 18, 18], montants={1, 2, 3})
    feuille(wb.create_sheet("Suspens"), "Suspens ouverts en fin de période",
            ["Compte", "Fin de période", "Côté", "Date", "Libellé", "Montant", "Ancienneté (jours)"],
            [[x["compte"], x["periode_fin"], x["cote"], x["date"], x["libelle"], x["montant"], x["anciennete"]]
             for x in a["suspens"]], [24, 14, 14, 12, 44, 16, 14], montants={5})
    feuille(wb.create_sheet("Constats"), "Constats et recommandations", ["Point", "Niveau", "Constat", "Recommandation"],
            [[c["theme"], {"alerte": "À traiter", "info": "À suivre", "ok": "Conforme"}.get(c["niveau"], ""),
              c["constat"], c["recommandation"]] for c in a.get("constats", [])], [26, 12, 80, 70])
    feuille(wb.create_sheet("Concordance des flux"), "Mouvements banque et comptabilité, mois par mois",
            ["Mois", "Entrées banque", "Entrées compta", "Sorties banque", "Sorties compta", "Écart net",
             "Cause principale"],
            [[m["mois"], m["banque_entrees"], m["compta_entrees"], m["banque_sorties"], m["compta_sorties"], m["ecart"],
              m["causes"][0]["libelle"] if m["causes"] else ""] for m in a.get("concordance", [])],
            [10, 16, 16, 16, 16, 14, 60], montants={1, 2, 3, 4, 5})
    feuille(wb.create_sheet("Écarts par cause"), "D'où viennent les écarts du mois (décomposition exacte)",
            ["Mois", "Cause", "Montant", "Exemples"],
            [[m["mois"], c["libelle"], c["montant"], " ; ".join(c["exemples"])]
             for m in a.get("concordance", []) for c in m["causes"]], [10, 60, 16, 90], montants={2})
    feuille(wb.create_sheet("Soldes fin de mois"), "Soldes de fin de mois : banque et comptabilité",
            ["Mois", "Solde bancaire", "Solde comptable", "Différence"],
            [[x["mois"], x["banque"], x["compta"], (x["banque"] or 0) - (x["compta"] or 0)]
             for x in a.get("soldes_mois", [])], [10, 18, 18, 16], montants={1, 2, 3})
    feuille(wb.create_sheet("Délais"), "Délais de dénouement (jours entre écriture comptable et banque)",
            ["Sens", "Opérations", "Délai moyen", "Délai médian", "Écart extrême"],
            [[k, v["n"], v["moyenne"], v["mediane"], v["max"]] for k, v in a.get("delais", {}).items()],
            [12, 12, 14, 14, 14])
    cols = ["compte", "periode", "statut", "mois", "date", "cote", "libelle", "montant", "sens", "categorie",
            "compte_comptable", "traitement", "lettrage"]
    noms = ["Compte", "Période", "Statut", "Mois", "Date", "Côté", "Libellé", "Montant", "Sens", "Catégorie",
            "Compte comptable", "Traitement", "Lettrage"]
    feuille(wb.create_sheet("Données"), "Toutes les opérations (Insertion → Tableau croisé dynamique)", noms,
            [[x[c] for c in cols] for x in a["lignes"]], [22, 24, 11, 9, 12, 13, 40, 15, 9, 30, 12, 15, 9],
            montants={7}, table_nom="Operations")
    ordre = ["Synthèse", "Constats", "Périodes", "Concordance des flux", "Écarts par cause", "Soldes fin de mois",
             "Flux par mois", "Frais par mois", "Délais", "Suspens", "Données"]  # ordre de lecture
    wb._sheets = [wb[n] for n in ordre if n in wb.sheetnames] + [w for w in wb._sheets if w.title not in ordre]
    wb.save(chemin)
    return chemin
