<p align="center"><img src="assets/branding/logo-editeur.png" alt="FACIL" width="320"></p>

# Facil_Rappro — Rapprochement bancaire automatisé

Application **100 % locale** qui automatise le rapprochement bancaire : elle compare les relevés de la banque et les extraits du grand livre (compte banque), identifie les écarts (agios, frais, chèques non encaissés, remises non créditées…), propose les écritures à passer, puis produit un état de rapprochement **Excel et PDF** aux couleurs de l'entreprise cliente.

> Statut : **cadrage** — voir [`docs/`](docs/).

## Principes
- **Confidentialité** : les données comptables ne quittent jamais le poste. Aucun relevé ni fichier client n'est versionné dans ce dépôt.
- **Automatisation** : dossiers de travail créés automatiquement, traitement par période, archivage des fichiers traités.
- **Validation humaine** : l'utilisateur ajuste et valide avant toute génération finale.

## Feuille de route
| Version | Livrable |
|---|---|
| v1 | Application web locale installable sous Windows (Inno Setup), mises à jour depuis les releases GitHub |
| v2 | Extension Claude (`.mcpb`) : commande `rapprochement`, l'IA supervise le processus sans lire les données |

## Éditeur
© FACIL — Kouemou Sah. Tous droits réservés.
