"""Import CSV / Excel / OFX : détection automatique de l'en-tête et des colonnes."""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from ..modeles import ZERO, Cote, Ligne, Releve
from ..texte import compact, lire_date, lire_montant
from .disposition import colonne_de, metadonnees


def _cellules_csv(chemin: Path) -> list[list[str]]:
    brut = chemin.read_bytes()
    texte = brut.decode("latin-1")  # repli : latin-1 décode tout octet
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texte = brut.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialecte = csv.Sniffer().sniff(texte[:4096], delimiters=";,\t|")
    except csv.Error:
        class Dialecte(csv.excel):  # ne jamais modifier csv.excel lui-même (état global)
            delimiter = ";" if texte.count(";") > texte.count(",") else ","

        dialecte = Dialecte
    return [row for row in csv.reader(io.StringIO(texte), dialecte)]


def _cellules_excel(chemin: Path) -> list[list[str]]:
    from openpyxl import load_workbook

    wb = load_workbook(chemin, read_only=True, data_only=True)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(values_only=True):
        rows.append(["" if v is None else (v.strftime("%d/%m/%Y") if hasattr(v, "strftime") else str(v)) for v in row])
    wb.close()
    return rows


def lire_tableau(rows: list[list[str]], chemin: str, indice: Cote | None, methode: str) -> list[Releve]:
    entete_i, colonnes = -1, {}
    for i, row in enumerate(rows[:40]):
        cols = {}
        for j, cell in enumerate(row):
            cle = colonne_de(str(cell))
            if cle and cle not in cols:
                cols[cle] = j
        if len(cols) >= 3 and "date" in cols and (set(cols) & {"debit", "credit", "montant"}) and len(cols) > len(colonnes):
            entete_i, colonnes = i, cols
    if entete_i < 0:
        return []
    avant = "\n".join(" ".join(r) for r in rows[:entete_i])
    if indice:
        cote: Cote = indice
    elif {"solde_debit", "solde_credit", "piece", "lettrage"} & colonnes.keys():
        cote = "compta"
    else:
        cote = "banque"
    rel = Releve(cote=cote, fichier=chemin, methode=methode)
    meta = metadonnees(avant, cote)
    rel.debut, rel.fin, rel.devise = meta.get("debut"), meta.get("fin"), meta.get("devise", "")
    rel.numero_compte = meta.get("numero_compte") or meta.get("compte_bancaire", "")
    prefixe = "B" if cote == "banque" else "C"

    def val(row, cle):
        j = colonnes.get(cle)
        return row[j] if j is not None and j < len(row) else ""

    for row in rows[entete_i + 1:]:
        if not any(str(c).strip() for c in row):
            continue
        d = lire_date(val(row, "date"))
        lib = str(val(row, "libelle")).strip()
        debit = lire_montant(val(row, "debit")) or ZERO
        credit = lire_montant(val(row, "credit")) or ZERO
        if "montant" in colonnes:
            v = lire_montant(val(row, "montant")) or ZERO
            if cote == "banque":
                debit, credit = (-v, ZERO) if v < 0 else (ZERO, v)
            else:
                debit, credit = (v, ZERO) if v >= 0 else (ZERO, -v)
        solde = None
        if "solde" in colonnes:
            solde = lire_montant(val(row, "solde"))
        elif "solde_debit" in colonnes or "solde_credit" in colonnes:
            sd, sc = lire_montant(val(row, "solde_debit")), lire_montant(val(row, "solde_credit"))
            if sd is not None or sc is not None:
                solde = (sd or ZERO) - (sc or ZERO)
        if d is None:
            n = compact(lib + " " + " ".join(map(str, row)))
            if re.search(r"solde|report", n) and solde is not None:
                if not rel.lignes and rel.solde_ouverture is None:
                    rel.solde_ouverture = solde
                else:
                    rel.solde_cloture = solde
            elif "total" in n:
                rel.total_debit_annonce, rel.total_credit_annonce = debit or None, credit or None
            continue
        if debit == ZERO and credit == ZERO:
            if re.search(r"solde|report", compact(lib)) and solde is not None and not rel.lignes:
                rel.solde_ouverture = solde
            continue
        rel.lignes.append(Ligne(
            id=f"{prefixe}{len(rel.lignes) + 1}", cote=cote, date=d, date_valeur=lire_date(val(row, "date_valeur")),
            libelle=lib, debit=abs(debit), credit=abs(credit), reference=str(val(row, "reference")).strip(),
            piece=str(val(row, "piece")).strip(), solde=solde, source=chemin,
        ))
    return [rel] if rel.lignes else []


def lire_ofx(chemin: Path, indice: Cote | None) -> list[Releve]:
    texte = chemin.read_text(encoding="latin-1", errors="replace")

    def tag(bloc, nom):
        m = re.search(rf"<{nom}>([^<\r\n]*)", bloc, re.I)
        return m[1].strip() if m else ""

    rel = Releve(cote=indice or "banque", fichier=str(chemin), methode="ofx")
    rel.numero_compte = tag(texte, "ACCTID")
    rel.devise = tag(texte, "CURDEF")
    for i, bloc in enumerate(re.findall(r"<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|</BANKTRANLIST>)", texte, re.S | re.I)):
        v = lire_montant(tag(bloc, "TRNAMT")) or ZERO
        d = tag(bloc, "DTPOSTED")[:8]
        rel.lignes.append(Ligne(
            id=f"B{i + 1}", cote="banque", date=lire_date(f"{d[:4]}-{d[4:6]}-{d[6:8]}") if d else None,
            libelle=(tag(bloc, "NAME") + " " + tag(bloc, "MEMO")).strip(), reference=tag(bloc, "FITID"),
            debit=-v if v < 0 else ZERO, credit=v if v > 0 else ZERO, source=str(chemin),
        ))
    bal = re.search(r"<LEDGERBAL>.*?<BALAMT>([^<\r\n]+)", texte, re.S | re.I)
    if bal:
        rel.solde_cloture = lire_montant(bal[1])
        rel.solde_ouverture = rel.solde_cloture - rel.total_flux()
    dts = [ligne.date for ligne in rel.lignes if ligne.date]
    if dts:
        rel.debut, rel.fin = min(dts), max(dts)
    return [rel] if rel.lignes else []


def lire_tableur(chemin: Path, indice: Cote | None) -> list[Releve]:
    ext = chemin.suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        return lire_tableau(_cellules_excel(chemin), str(chemin), indice, "xlsx")
    if ext == ".ofx":
        return lire_ofx(chemin, indice)
    return lire_tableau(_cellules_csv(chemin), str(chemin), indice, "csv")
