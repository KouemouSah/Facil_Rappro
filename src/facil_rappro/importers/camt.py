"""Import ISO 20022 CAMT.053 (relevé de compte) et CAMT.052 (relevé intrajournalier), toutes versions .001.xx.

Lecture sans dépendance (xml.etree) et sans risque XXE : un fichier qui déclare un DOCTYPE ou des entités est
refusé avant l'analyse. Les espaces de noms sont ignorés (comparaison sur le nom local des balises).

Correspondances :
- ``Stmt/Acct/Id/IBAN`` (ou ``Othr/Id``) → numéro de compte ; ``Acct/Ccy`` → devise ; ``Acct/Nm`` → intitulé ;
- ``Bal`` de type ``OPBD`` (ou ``PRCD``) → ouverture, ``CLBD`` → clôture, signe par ``CdtDbtInd`` ;
- ``Ntry`` → une ligne : ``Amt``, ``CdtDbtInd`` (``RvslInd`` inverse le sens), ``BookgDt``, ``ValDt``,
  libellé = ``Ustrd`` + ``AddtlTxInf`` + ``AddtlNtryInf`` + nom de la contrepartie, référence =
  ``EndToEndId`` (si renseigné) sinon ``AcctSvcrRef`` ; les écritures non comptabilisées (``PDNG``, ``INFO``)
  sont écartées et signalées.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..modeles import ZERO, Cote, Ligne, Releve

_INTERDIT = re.compile(rb"<!(DOCTYPE|ENTITY)", re.I)


def ressemble_camt(debut: bytes) -> bool:
    return b"camt.05" in debut or b"BkToCstmrStmt" in debut or b"BkToCstmrAcctRpt" in debut


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _enfants(el: ET.Element, nom: str) -> list[ET.Element]:
    return [e for e in el if _local(e.tag) == nom]


def _un(el: ET.Element | None, *chemin: str) -> ET.Element | None:
    for nom in chemin:
        if el is None:
            return None
        el = next((e for e in el if _local(e.tag) == nom), None)
    return el


def _texte(el: ET.Element | None, *chemin: str) -> str:
    e = _un(el, *chemin)
    return (e.text or "").strip() if e is not None else ""


def _tous(el: ET.Element, nom: str) -> list[ET.Element]:
    return [e for e in el.iter() if _local(e.tag) == nom]


def _decimal(s: str) -> Decimal:
    try:
        return Decimal(s.strip())
    except InvalidOperation as e:
        raise ValueError(f"Montant CAMT illisible : {s!r}") from e


def _date(el: ET.Element | None) -> date | None:
    t = _texte(el, "Dt") or _texte(el, "DtTm")
    try:
        return date.fromisoformat(t[:10]) if t else None
    except ValueError:
        return None


def lire_camt(chemin: Path, indice: Cote | None = None) -> list[Releve]:
    brut = chemin.read_bytes()
    if _INTERDIT.search(brut[:4096]) or _INTERDIT.search(brut):
        raise ValueError(f"{chemin.name} : fichier XML refusé (DOCTYPE ou entités déclarées).")
    racine = ET.fromstring(brut)  # noqa: S314 - DOCTYPE/entités refusés ci-dessus
    releves: list[Releve] = []
    for stmt in [e for e in racine.iter() if _local(e.tag) in ("Stmt", "Rpt")]:
        acct = _un(stmt, "Acct")
        rel = Releve(cote="banque", fichier=str(chemin), methode="camt053")
        rel.numero_compte = _texte(acct, "Id", "IBAN") or _texte(acct, "Id", "Othr", "Id")
        rel.devise = _texte(acct, "Ccy")
        rel.intitule = _texte(acct, "Nm") or _texte(acct, "Ownr", "Nm")
        periode = _un(stmt, "FrToDt")
        for cle, attr in (("FrDtTm", "debut"), ("ToDtTm", "fin")):
            t = _texte(periode, cle)
            if t:
                try:
                    setattr(rel, attr, date.fromisoformat(t[:10]))
                except ValueError:
                    pass  # période facultative : les dates des écritures suffisent
        for bal in _enfants(stmt, "Bal"):
            code = _texte(bal, "Tp", "CdOrPrtry", "Cd") or _texte(bal, "Tp", "CdOrPrtry", "Prtry")
            amt = _un(bal, "Amt")
            if amt is None or not (amt.text or "").strip():
                continue
            v = _decimal(amt.text or "0")
            if _texte(bal, "CdtDbtInd") == "DBIT":
                v = -v
            rel.devise = rel.devise or amt.get("Ccy", "")
            if code == "OPBD" or (code == "PRCD" and rel.solde_ouverture is None):
                rel.solde_ouverture = v
            elif code == "CLBD":
                rel.solde_cloture = v
        ecartees = 0
        for ntry in _enfants(stmt, "Ntry"):
            statut = _texte(ntry, "Sts", "Cd") or _texte(ntry, "Sts")
            if statut and statut not in ("BOOK",):
                ecartees += 1
                continue
            amt = _un(ntry, "Amt")
            montant = _decimal((amt.text if amt is not None else "") or "0")
            credit = _texte(ntry, "CdtDbtInd") == "CRDT"
            if _texte(ntry, "RvslInd").lower() == "true":
                credit = not credit
            rel.devise = rel.devise or (amt.get("Ccy", "") if amt is not None else "")
            textes = [e.text.strip() for e in _tous(ntry, "Ustrd") if e.text and e.text.strip()]
            textes += [e.text.strip() for e in _tous(ntry, "AddtlTxInf") if e.text and e.text.strip()]
            info = _texte(ntry, "AddtlNtryInf")
            if info:
                textes.append(info)
            noms = []
            for partie in ("Dbtr", "Cdtr"):
                for p in _tous(ntry, partie):
                    nom = _texte(p, "Nm") or _texte(p, "Pty", "Nm")
                    if nom and nom not in noms:
                        noms.append(nom)
            # Contrepartie : le débiteur pour un crédit, le créancier pour un débit (sinon le premier connu).
            libelle = " ".join(dict.fromkeys(textes + noms[:1])).strip()
            e2e = next((e.text.strip() for e in _tous(ntry, "EndToEndId")
                        if e.text and e.text.strip() and e.text.strip().upper() != "NOTPROVIDED"), "")
            reference = e2e or _texte(ntry, "AcctSvcrRef") or _texte(ntry, "NtryRef")
            d_compta, d_valeur = _date(_un(ntry, "BookgDt")), _date(_un(ntry, "ValDt"))
            ligne = Ligne(
                id=f"B{len(rel.lignes) + 1}", cote="banque", date=d_compta or d_valeur, date_valeur=d_valeur,
                libelle=libelle or reference, debit=ZERO if credit else montant, credit=montant if credit else ZERO,
                reference=reference, piece=_texte(ntry, "BkTxCd", "Prtry", "Cd"), source=str(chemin),
            )
            if _texte(ntry, "RvslInd").lower() == "true":
                ligne.alertes.append("Écriture d'annulation (contre-passation) signalée par la banque.")
            rel.lignes.append(ligne)
        if ecartees:
            rel.alertes.append(f"CAMT : {ecartees} écriture(s) non comptabilisée(s) (en attente ou pour information) "
                               "écartée(s).")
        if rel.solde_ouverture is not None and rel.solde_cloture is not None:
            ecart = rel.solde_ouverture + rel.total_flux() - rel.solde_cloture
            if ecart:
                rel.alertes.append(f"CAMT : ouverture + mouvements ≠ clôture (écart {ecart}).")
        if rel.lignes or rel.solde_ouverture is not None:
            releves.append(rel)
    return releves
