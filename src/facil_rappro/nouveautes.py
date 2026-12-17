"""Ce qui change pour l'utilisateur, affiché une fois après chaque mise à jour (fenêtre « Nouveautés »).

Rédigé pour un comptable, pas pour un développeur : ce qu'il voit et ce que cela change dans son travail.
"""

from __future__ import annotations

NOUVEAUTES: dict[str, list[str]] = {
    "1.2.5": [
        "Nouveau menu « Analyse » : frais et agios bancaires par mois, encaissements et décaissements, suspens ouverts, "
        "qualité des rapprochements, sur une ou plusieurs périodes et un ou plusieurs comptes ; tableau croisé ; "
        "« Dossier annuel PDF » à remettre et classeur Excel prêt pour vos tableaux croisés dynamiques.",
        "Bouton « ⇄ Rapprochements » en haut de chaque page : passez d'un dossier à l'autre en un clic, avec son état "
        "(équilibré, écart, opérations à traiter). Dans un rapprochement, les flèches ◀ ▶ passent au précédent ou au "
        "suivant.",
        "Écarts à traiter : les boutons « Voir » fonctionnent aussi sur un rapprochement complet ; « Voir les lignes » "
        "n'affiche que les lignes concernées ; « Saisir le précédent » ouvre directement le formulaire.",
        "Dates rognées au scan : quand seul le chiffre des unités du jour est lisible, la date est reconstituée "
        "(« 6/08 » + valeur au 25/08 → 26/08). Ces lignes, dont le montant est confirmé par le solde, sont marquées "
        "« date déduite » et ne sont plus comptées « à vérifier ».",
        "Données lues : « Confirmer les N lignes à vérifier » en une fois, et filtre « N'afficher que les lignes à "
        "vérifier ».",
        "Si le PDF contient plusieurs versions du grand livre (avant et après régularisation), choisissez celle à "
        "rapprocher dans Données lues.",
        "Valider la période précédente met à jour automatiquement le rapprochement suivant déjà ouvert (soldes et "
        "suspens repris) : le résultat ne dépend plus de l'ordre de travail.",
        "La validation rappelle les lignes encore à vérifier et les points à vérifier non traités.",
        "Le tableau de bord ne plante plus si un fichier est supprimé depuis l'Explorateur pendant son affichage.",
    ],
}


def nouveautes(version: str) -> list[str]:
    return NOUVEAUTES.get(version, [])
