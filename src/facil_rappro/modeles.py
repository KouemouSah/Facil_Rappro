"""Modèle de données du rapprochement.

Convention de signe unique, valable des deux côtés : **flux** = mouvement en faveur de l'entreprise.
- Banque (relevé) : flux = crédit − débit ; solde positif = solde créditeur chez la banque (en faveur du client).
- Comptabilité (compte 52x) : flux = débit − crédit ; solde positif = solde débiteur.
Deux lignes se rapprochent si leurs flux sont égaux.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

Cote = Literal["banque", "compta"]
ZERO = Decimal(0)


@dataclass
class Ligne:
    id: str
    cote: Cote
    date: date | None
    libelle: str
    debit: Decimal = ZERO
    credit: Decimal = ZERO
    date_valeur: date | None = None
    reference: str = ""
    piece: str = ""
    solde: Decimal | None = None
    confiance: float = 1.0
    alertes: list[str] = field(default_factory=list)
    page: int | None = None
    source: str = ""
    verifiee: bool = False  # confirmée ou corrigée par l'utilisateur dans « Données lues »

    @property
    def flux(self) -> Decimal:
        return (self.credit - self.debit) if self.cote == "banque" else (self.debit - self.credit)

    @property
    def montant(self) -> Decimal:
        return abs(self.flux)


@dataclass
class Releve:
    """Un document normalisé : relevé bancaire ou extrait du compte banque en comptabilité."""

    cote: Cote
    fichier: str
    lignes: list[Ligne] = field(default_factory=list)
    numero_compte: str = ""
    intitule: str = ""
    devise: str = ""
    debut: date | None = None
    fin: date | None = None
    solde_ouverture: Decimal | None = None
    solde_cloture: Decimal | None = None
    total_debit_annonce: Decimal | None = None
    total_credit_annonce: Decimal | None = None
    alertes: list[str] = field(default_factory=list)
    empreinte: str = ""
    methode: str = ""  # csv, xlsx, ofx, pdf-texte, pdf-ocr
    pages: list[int] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # décisions de lecture par page (ignorée, sans opération…)
    rotations: dict[str, int] = field(default_factory=dict)  # n° de page → rotation appliquée pour la lire

    def total_flux(self) -> Decimal:
        return sum((ligne.flux for ligne in self.lignes), ZERO)


def en_json(obj: Any) -> Any:
    """Sérialisation JSON (Decimal → float/str, date → ISO)."""
    if hasattr(obj, "__dataclass_fields__"):
        d = {k: getattr(obj, k) for k in obj.__dataclass_fields__}
        if isinstance(obj, Ligne):
            d["flux"] = obj.flux
            d["montant"] = obj.montant
        return en_json(d)
    if isinstance(obj, dict):
        return {k: en_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [en_json(v) for v in obj]
    if isinstance(obj, Decimal):
        return int(obj) if obj == obj.to_integral_value() else float(obj)
    if isinstance(obj, date):
        return obj.isoformat()
    return obj
