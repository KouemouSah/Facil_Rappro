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

    @property
    def date_deduite(self) -> bool:
        return any(a.startswith(ALERTES_DE_DATE) for a in self.alertes)

    @property
    def a_verifier(self) -> bool:
        """Une ligne n'est « à vérifier » que si son MONTANT est incertain. Une date d'opération rognée au scan,
        dont le montant est confirmé par le solde courant, est une information (« date déduite »), pas une alerte :
        elle ne change que la fenêtre de pointage, pas l'état."""
        if self.verifiee:
            return False
        return any(not a.startswith(ALERTES_DE_DATE + ALERTES_INFO) for a in self.alertes)


ALERTES_DE_DATE = ("date d'opération",)
ALERTES_INFO = ("reporté de la période précédente",)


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
    exemplaires: list[dict] = field(default_factory=list)  # versions différentes du document dans le même PDF
    exemplaire_retenu: int = 0

    def total_flux(self) -> Decimal:
        return sum((ligne.flux for ligne in self.lignes), ZERO)


def en_json(obj: Any) -> Any:
    """Sérialisation JSON (Decimal → float/str, date → ISO)."""
    if hasattr(obj, "__dataclass_fields__"):
        d = {k: getattr(obj, k) for k in obj.__dataclass_fields__}
        if isinstance(obj, Ligne):
            d["flux"] = obj.flux
            d["montant"] = obj.montant
            d["a_verifier"] = obj.a_verifier
            d["date_deduite"] = obj.date_deduite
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
