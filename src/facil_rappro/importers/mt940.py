"""Import SWIFT MT940 (relevé de compte client) : .sta, .mt940, .940, ou .txt dont le contenu est un MT940.

Structure lue :
- ``:20:`` début d'un relevé ; ``:25:`` compte ; ``:28C:`` numéro de relevé ;
- ``:60F:`` / ``:60M:`` solde d'ouverture (M = page intermédiaire : la page suit la précédente) ;
- ``:61:`` mouvement : date de valeur AAMMJJ, date comptable MMJJ facultative, sens D/C/RD/RC, code fonds
  facultatif, montant à virgule, code opération (N/F/S + 3), référence client ``//`` référence banque ;
- ``:86:`` informations complémentaires (multi-lignes ; les sous-champs ``?20``… sont aplatis) ;
- ``:62F:`` / ``:62M:`` solde de clôture.

Convention « flux » : relevé bancaire, crédit − débit. Un solde « C » est créditeur (en faveur du client).
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..modeles import ZERO, Cote, Ligne, Releve

EXTENSIONS_MT940 = {".sta", ".mt940", ".940"}
_CHAMP = re.compile(r"^:(\d{2}[A-Z]?):", re.M)
_SOLDE = re.compile(r"^([CD])(\d{6})([A-Z]{3})([\d,]+)")
_61 = re.compile(
    r"^(?P<valeur>\d{6})(?P<compta>\d{4})?(?P<sens>R?[CD])(?P<fonds>[A-Z](?=[\d,]))?(?P<montant>\d[\d,]*)"
    r"(?P<type>[NFS][A-Z0-9]{3})?(?P<ref>[^\n]*?)(?://(?P<refbq>[^\n]*))?(?:\n(?P<suite>.*))?$",
    re.S,
)


def ressemble_mt940(texte: str) -> bool:
    debut = texte.lstrip()[:400]
    return debut.startswith(("{1:", ":20:")) or bool(re.search(r"^:20:.*\n(?:.*\n)*?:25:", debut, re.M))


def _montant(s: str) -> Decimal:
    try:
        return Decimal(s.replace(",", ".").rstrip(".") or "0")
    except InvalidOperation as e:
        raise ValueError(f"Montant MT940 illisible : {s!r}") from e


def _date6(s: str) -> date:
    return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def _solde(valeur: str) -> tuple[Decimal, date, str] | None:
    m = _SOLDE.match(valeur.strip())
    if not m:
        return None
    v = _montant(m[4])
    return (-v if m[1] == "D" else v), _date6(m[2]), m[3]


def _corps(texte: str) -> str:
    """Retire les blocs d'en-tête SWIFT {1:}{2:}{3:} et garde le bloc texte {4: … -}."""
    blocs = re.findall(r"\{4:\s*\n?(.*?)\n?-\}", texte, re.S)
    return "\n".join(blocs) if blocs else texte


def _champs(releve_brut: str) -> list[tuple[str, str]]:
    pos = [(m.start(), m.end(), m[1]) for m in _CHAMP.finditer(releve_brut)]
    out = []
    for i, (_, fin, tag) in enumerate(pos):
        suivant = pos[i + 1][0] if i + 1 < len(pos) else len(releve_brut)
        out.append((tag, releve_brut[fin:suivant].strip("\r\n ")))
    return out


def _compte(valeur: str) -> str:
    v = valeur.strip().split("\n")[0].strip()
    return v.split("/")[-1].strip() if "/" in v else v


def lire_mt940(chemin: Path, indice: Cote | None = None) -> list[Releve]:
    texte = chemin.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    corps = _corps(texte)
    morceaux = [m for m in re.split(r"(?m)^(?=:20:)", corps) if m.strip().startswith(":20:")]
    releves: list[Releve] = []
    for brut in morceaux:
        champs = _champs(brut)
        compte = next((_compte(v) for t, v in champs if t == "25"), "")
        intermediaire = any(t == "60M" for t, _ in champs)
        precedent = releves[-1] if releves else None
        if intermediaire and precedent and precedent.numero_compte == compte:
            rel = precedent  # page suivante du même relevé
        else:
            rel = Releve(cote="banque", fichier=str(chemin), methode="mt940", numero_compte=compte)
            releves.append(rel)
        derniere: Ligne | None = None
        for tag, valeur in champs:
            if tag in ("60F", "60M"):
                s = _solde(valeur)
                if s and (tag == "60F" or rel.solde_ouverture is None):
                    rel.solde_ouverture = s[0]
                    rel.devise = rel.devise or s[2]
            elif tag in ("62F", "62M"):
                s = _solde(valeur)
                if s:
                    rel.solde_cloture = s[0]
                    rel.devise = rel.devise or s[2]
            elif tag == "61":
                derniere = _ligne_61(valeur, rel, chemin)
            elif tag == "86" and derniere is not None:
                info = re.sub(r"\?\d{2}", " ", valeur.replace("\n", " "))
                info = re.sub(r"\s+", " ", info).strip()
                derniere.libelle = info or derniere.libelle
                derniere = None
    for rel in releves:
        if rel.solde_ouverture is not None and rel.solde_cloture is not None:
            ecart = rel.solde_ouverture + rel.total_flux() - rel.solde_cloture
            if ecart:
                rel.alertes.append(f"MT940 : ouverture + mouvements ≠ clôture (écart {ecart}).")
    return [r for r in releves if r.lignes or r.solde_ouverture is not None]


def _ligne_61(valeur: str, rel: Releve, chemin: Path) -> Ligne:
    m = _61.match(valeur.strip())
    if not m:
        raise ValueError(f"Ligne :61: MT940 illisible : {valeur[:60]!r}")
    d_valeur = _date6(m["valeur"])
    d_compta = d_valeur
    if m["compta"]:
        mois, jour = int(m["compta"][:2]), int(m["compta"][2:])
        annee = d_valeur.year
        if mois == 12 and d_valeur.month == 1:
            annee -= 1
        elif mois == 1 and d_valeur.month == 12:
            annee += 1
        d_compta = date(annee, mois, jour)
    montant = _montant(m["montant"])
    sens = m["sens"]
    credit = sens in ("C", "RD")  # RD : annulation d'un débit = mouvement créditeur
    ref = (m["ref"] or "").strip()
    refbq = (m["refbq"] or "").strip()
    reference = ref if ref and ref.upper() != "NONREF" else refbq
    libelle = (m["suite"] or "").strip() or reference or (m["type"] or "")
    ligne = Ligne(
        id=f"B{len(rel.lignes) + 1}", cote="banque", date=d_compta, date_valeur=d_valeur, libelle=libelle,
        debit=ZERO if credit else montant, credit=montant if credit else ZERO, reference=reference,
        piece=(m["type"] or ""), source=str(chemin),
    )
    if sens.startswith("R"):
        ligne.alertes.append("Écriture d'annulation (contre-passation) signalée par la banque.")
    rel.lignes.append(ligne)
    return ligne
