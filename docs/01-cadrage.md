# Cadrage — Easy Rappro

> Reformulation, correction et complétion du brief initial (`00-brief-initial.md`).
> Éditeur : **Studio Facil par Emac SAH**. Client pilote : société industrielle, zone CEMAC, logiciel comptable Sage X3 (anonymisée : le dépôt est public).

## 1. Notes reformulées (contexte du pilote)

Les pièces fournies documentent le rapprochement d'un compte ouvert auprès d'une **banque partenaire** (compte 521 de banque dans Sage X3, devise XAF) pour la période du **01/08/2026 au 31/10/2026**. Les montants et identifiants réels ne sont pas reproduits ici ; les exemples chiffrés de la documentation utilisent le jeu fictif « DEMO INDUSTRIES SARL / Banque Démo SA » (`tests/fixtures/generer.py`).

| Pièce | Contenu | Rôle dans le processus |
|---|---|---|
| Doc 1/3 | État de rapprochement au 31/07/2026, relevé bancaire du 01/08 au 31/10/2026, grand livre Sage X3 du compte de banque sur la même période | **Données d'entrée.** Le solde de départ doit être égal au solde rapproché de l'état précédent (31/07/2026). |
| Doc 2/3 | Pointage manuel relevé ↔ grand livre ; opérations présentes à la banque mais absentes de la comptabilité surlignées (orange : agios ; vert : frais de transfert / commissions) ; état de rapprochement avec les 2 écritures à passer | **Traitement.** Agios (3 opérations) → compte 6745 ; frais et commissions (9 opérations) → compte 6318 ; contrepartie : le compte 521 de banque. |
| Doc 3/3 | État de rapprochement final après passation des écritures | **Résultat.** Solde banque = solde comptable après les deux écritures. |

### Anomalies relevées dans les pièces (à éviter dans l'application)
1. La ligne « Solde précédent » est datée du **01/07/2026** au lieu du **31/07/2026**.
2. Sur l'état intermédiaire (Doc 2/3), la ligne « Solde à rapprocher » porte la date **31/07/2026** au lieu du **31/10/2026**.
3. Le grand livre est tenu avec 2 décimales alors que le XAF n'en a pas : un **écart d'arrondi inférieur à 1 XAF**, présent dès l'ouverture, est absorbé sans être tracé. Easy Rappro le fait apparaître et l'explique (contrôle C8, « hérité de l'ouverture »).
4. Le relevé annonce un débit postérieur (« Nous débiterons votre compte … ») : c'est une opération **hors période**, à reporter sur le rapprochement suivant.
5. Les intitulés de colonnes inversent les points de vue (« le compte [banque] chez nous » = compte 521 en comptabilité ; « notre compte à la [banque] » = relevé bancaire) : l'application emploie un vocabulaire univoque, **Comptabilité** et **Banque**.

## 2. Problématique reformulée

Le rapprochement bancaire est fait à la main : impression des relevés, pointage au surligneur, saisie d'un état dans Excel, puis passation des écritures. Ce travail est **lent** (plusieurs heures par compte et par période), **risqué** (pointages oubliés, erreurs de report, dates incohérentes comme ci-dessus), **peu traçable** (aucune justification ligne à ligne) et **non standardisé** d'une entreprise à l'autre.

**Easy Rappro** automatise ce processus de bout en bout, **en local**, sans que les données comptables quittent le poste. L'outil se comporte comme un expert-comptable spécialiste du rapprochement :
- il lit les relevés et les extraits comptables, y compris les PDF scannés ;
- il contrôle les soldes ;
- il pointe les opérations, explique les écarts et propose les écritures ;
- il laisse l'utilisateur ajuster puis valider ;
- il produit les livrables et classe les pièces.

## 3. Objectifs

| # | Objectif | Indicateur |
|---|---|---|
| O1 | Diviser par 10 le temps d'un rapprochement | moins de 10 minutes par compte et par trimestre, validation comprise |
| O2 | Fiabiliser | 100 % des contrôles de solde exécutés ; écart final justifié ligne à ligne |
| O3 | Tracer | chaque rapprochement validé est archivé avec ses sources, son rapport et un journal d'audit |
| O4 | Confidentialité | zéro donnée envoyée sur Internet (traitement et OCR locaux) |
| O5 | Adoption | prise en main sans formation : 3 actions utilisateur (déposer, vérifier, valider) |

## 4. Résultats attendus (livrables)

1. **Application v1**, web locale installable sous Windows (installateur Inno Setup, logo, raccourcis, mises à jour automatiques depuis les releases GitHub).
2. **Espace de travail créé automatiquement** (`Documents\Facil_Rappro`) :
   ```
   Facil_Rappro/
   ├── 1_A_TRAITER/
   │   ├── RELEVES_BANQUE/          relevés bancaires (PDF texte ou scanné, CSV, Excel, OFX)
   │   └── EXTRAITS_COMPTABLES/     grand livre du compte banque (PDF, CSV, Excel)
   ├── 2_TRAITES/<compte>/<AAAA-MM-JJ_AAAA-MM-JJ>/
   │   ├── sources/                 pièces d'origine, déplacées après validation
   │   ├── Rapprochement_<compte>_<période>.xlsx
   │   ├── Rapprochement_<compte>_<période>.pdf
   │   ├── Rapprochement_<compte>_<période>_ecritures_import.csv
   │   └── audit.json               journal : qui, quand, ajustements, empreintes SHA-256
   └── 3_PARAMETRES/                logo du client, base locale SQLite (facil_rappro.db)
   ```
3. **Moteur de rapprochement** :
   - contrôle de continuité avec l'état précédent ;
   - pointage automatique (montant exact, date ± tolérance, références, 1↔n et n↔1) ;
   - classement des écarts (agios, frais, commissions, suspens…) ;
   - écritures proposées au plan comptable SYSCOHADA (paramétrable) ;
   - état de rapprochement équilibré ou écart expliqué.
4. **Rapports** à l'identité du client (nom, logo, adresse) avec la mention de l'éditeur :
   - **Excel** : synthèse, pointages, suspens, écritures à passer, journal ;
   - **PDF** : état de rapprochement signable et rapport explicatif.
5. **Interface** moderne avec :
   - un tableau de bord ;
   - un écran de revue où l'on ajuste (pointer, dépointer, reclasser, modifier le compte ou le libellé) puis valide ;
   - un historique, les paramètres et l'aide intégrée ;
   - l'autocomplétion des comptes, libellés et tiers.
6. **v2 — extension Claude (`.mcpb`)** : la commande « rapprochement » déploie l'outil et crée les dossiers. Le modèle agit en **superviseur** : il pilote et contrôle par des outils MCP qui ne renvoient que des **statuts et indicateurs agrégés**, jamais de libellés ni de montants.
7. **Documentation** (Markdown + site GitHub Pages) et **démonstration en ligne** sur données fictives.

## 5. Éléments manquants du brief, complétés

| Sujet manquant | Décision |
|---|---|
| Formats d'entrée | PDF texte, **PDF scanné (OCR local RapidOCR)**, CSV, XLSX/XLSM, OFX (l'ancien format XLS n'est pas lisible en v1.0). Détection automatique des colonnes. |
| Identification du compte et de la période | Lue dans les fichiers (n° de compte, dates) ; le compte est créé automatiquement dans le référentiel, puis complété une fois par l'utilisateur et mémorisé. |
| Plusieurs comptes bancaires | Pris en charge : un référentiel de comptes (n° bancaire ↔ compte comptable ↔ journal). |
| Report des suspens | Les opérations non rapprochées d'une période sont reportées automatiquement sur la suivante. |
| Fiabilité de l'OCR | Chaque ligne est validée par la **continuité du solde courant** ; les lignes douteuses sont signalées à l'utilisateur. |
| Arrondis / devises sans décimales | Tolérance d'arrondi paramétrable (une valeur commune, 1 par défaut ; affichage sans décimales pour XAF/XOF/GNF) ; les écarts d'arrondi sont tracés. |
| Opérations hors période | Signalées (contrôle C6b), non exclues automatiquement : l'utilisateur décide (pointage, suspens ou « ignorer »). |
| Plan comptable | SYSCOHADA par défaut : 6318 frais bancaires, 6745 intérêts / agios ; modifiable. |
| Export vers la comptabilité | Écritures exportées en CSV d'import générique (`Journal;Date;Compte;Libelle;Debit;Credit`, à mapper dans le modèle d'import Sage X3) en plus du PDF et de l'Excel. |
| Sécurité et audit | Empreinte SHA-256 des sources ; journal d'audit ; aucune donnée en dépôt Git ; aucune télémétrie. |
| Mises à jour | Vérification de la dernière release GitHub au démarrage, si une connexion est disponible ; installation silencieuse après accord. |

## 6. Décisions d'architecture (résumé ; détail en ADR)

| Décision | Choix | Motif |
|---|---|---|
| Langage | Python 3.12 | Écosystème PDF, OCR, Excel ; un seul cœur partagé par v1 (API web) et v2 (MCP) |
| Serveur local | FastAPI + Uvicorn sur `127.0.0.1` (port libre) | Pas d'exposition réseau, API documentée |
| Interface | SPA HTML/CSS/JS sans étape de build, ouverte en fenêtre d'application Edge (`--app`) | Fonctionne hors ligne, aucune dépendance runtime supplémentaire |
| OCR | RapidOCR (ONNX), local | Aucune installation tierce, pas d'appel réseau |
| Rapports | openpyxl (Excel), ReportLab (PDF), charte documents-pro | Rendu fidèle sans Office |
| Persistance | SQLite dans l'espace de travail | Historique et suspens reportés, fichier unique sauvegardable |
| Packaging | PyInstaller (onedir) + Inno Setup, construits par GitHub Actions | Installateur reproductible, construit par la CI (signature Authenticode : à mettre en place) |
| v2 | Serveur MCP Python + `manifest.json` (mcpb) | Réutilise le cœur ; outils sans fuite de données |
