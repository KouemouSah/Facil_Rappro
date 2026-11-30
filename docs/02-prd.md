# PRD — Product Requirements Document

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026 · référence : [Cadrage](01-cadrage.md)

## 1. Problème

Le rapprochement bancaire compare deux points de vue sur le même compte : celui de la **banque** (le relevé) et celui de l'**entreprise** (le compte 52x du grand livre). Il doit expliquer chaque différence. C'est une obligation de contrôle interne, mensuelle ou trimestrielle, pour chaque compte bancaire.

Aujourd'hui, ce travail est **entièrement manuel** chez le client pilote :

- impression des pièces et pointage au surligneur, ligne à ligne ;
- recherche des opérations absentes d'un côté (agios, frais, commissions, chèques non encaissés) ;
- saisie d'un état dans un tableur, puis passation des écritures dans le logiciel comptable.

Le cas pilote (un compte, un trimestre, 29 opérations bancaires et 17 écritures) montre les quatre défauts du processus :

| Défaut | Constat sur le cas pilote |
|---|---|
| **Lent** | Plusieurs heures de travail pour un compte et un trimestre. |
| **Risqué** | Dates incohérentes sur l'état produit à la main. Un écart d'arrondi inférieur à 1 XAF est absorbé sans être tracé (voir [Cadrage § 1](01-cadrage.md)). |
| **Peu traçable** | Aucun lien formel entre une ligne du relevé et une écriture du grand livre. Aucun journal des ajustements. |
| **Non standardisé** | Présentation et vocabulaire propres à chaque comptable (« le compte chez nous », « notre compte chez eux »). |

**Énoncé du problème.** *Le comptable perd plusieurs heures par compte et par période sur une tâche répétitive et à faible valeur ajoutée. Le résultat dépend de son attention et laisse peu de preuves exploitables par un auditeur. Les solutions du marché imposent souvent d'envoyer les données bancaires vers un service en ligne, ce qui est inacceptable pour le client.*

## 2. Vision et proposition de valeur

> Facil_Rappro se comporte comme un **expert-comptable spécialiste du rapprochement**, installé sur le poste du comptable, qui ne transmet aucune donnée. Il lit les pièces telles qu'elles arrivent, scans compris. Il fait le travail répétitif et explique ses conclusions. Le comptable garde la décision : il vérifie et valide.

| Pour le comptable | Pour le responsable financier / l'auditeur |
|---|---|
| 3 actions : déposer, vérifier, valider | Un état signable, un classeur détaillé, un journal d'audit horodaté |
| Écritures proposées prêtes à importer | Empreinte SHA-256 de chaque pièce source |
| Report automatique des suspens d'une période à l'autre | Contrôles de cohérence documentés (C1 à C11) |

## 3. Personas

=== "Aïssatou — comptable"

    **Rôle** : comptable fournisseurs et trésorerie, gère 4 à 8 comptes bancaires.
    **Contexte** : reçoit les relevés en PDF, souvent scannés. Extrait le grand livre de Sage X3 en PDF ou en Excel.
    **Objectif** : boucler les rapprochements avant la clôture, sans y passer ses soirées.
    **Frustrations** : les pointages oubliés, les relevés illisibles, la ressaisie des mêmes comptes de frais.
    **Compétence numérique** : bonne sur la suite bureautique, aucune en informatique.
    **Ce qu'elle attend** : que l'outil « fasse le pointage » et lui montre seulement ce qui reste à décider.

=== "Marc — directeur administratif et financier"

    **Rôle** : valide les états de rapprochement, répond aux commissaires aux comptes.
    **Objectif** : disposer d'états homogènes, signés, archivés, et retrouvables par compte et par période.
    **Frustrations** : des états différents d'un comptable à l'autre, et l'absence de justification ligne à ligne.
    **Ce qu'il attend** : un état clair, l'identité de l'entreprise sur les documents, et une piste d'audit.

=== "Auditeur externe"

    **Rôle** : contrôle la réalité des soldes de trésorerie à la clôture.
    **Ce qu'il attend** : la continuité des soldes d'une période à l'autre, la justification des suspens et leur ancienneté, et la preuve que les pièces n'ont pas été modifiées (empreintes).

=== "Administrateur informatique"

    **Rôle** : installe et maintient les postes.
    **Ce qu'il attend** : un installateur Windows standard, sans droits élevés si possible, sans service réseau exposé, et des mises à jour maîtrisées.

## 4. User stories et critères d'acceptation

Les critères sont rédigés au format *Étant donné / Quand / Alors*. Chaque story renvoie aux exigences de la section 5.

### US-01 — Espace de travail créé automatiquement
*En tant que comptable, je veux que l'application crée ses dossiers toute seule, pour n'avoir rien à configurer.*

- **Étant donné** un premier lancement, **quand** l'application démarre, **alors** l'arborescence `Documents\Facil_Rappro\1_A_TRAITER\{RELEVES_BANQUE, EXTRAITS_COMPTABLES}`, `2_TRAITES` et `3_PARAMETRES` existe, ainsi qu'un fichier `LISEZ-MOI.txt`.
- **Étant donné** la variable `FACIL_RAPPRO_ESPACE` définie, **alors** l'espace est créé à cet emplacement.
- Exigences : EF-01, EF-02.

### US-02 — Déposer les pièces sans contrainte de format
*En tant que comptable, je veux déposer mes relevés et mon grand livre tels que je les reçois.*

- **Étant donné** un PDF scanné, un PDF texte, un CSV, un XLSX ou un OFX, **quand** je le glisse sur la zone de dépôt ou le copie dans le dossier, **alors** il est listé avec le compte, la période et le nombre de lignes reconnus.
- **Étant donné** un PDF qui contient à la fois le relevé et le grand livre, **alors** les deux documents sont reconnus séparément, page par page.
- **Étant donné** un fichier déposé dans le mauvais dossier, **alors** une alerte le signale sur le document lu.
- Exigences : EF-03 à EF-07.

### US-03 — Analyse sans clic
*En tant que comptable, je veux que l'analyse démarre dès que des fichiers nouveaux sont présents.*

- **Étant donné** un fichier non encore lu, **quand** j'ouvre le tableau de bord, **alors** l'analyse démarre seule et affiche sa progression page par page.
- **Étant donné** un seul rapprochement produit, **alors** l'écran de rapprochement s'ouvre directement.
- **Étant donné** un fichier déjà lu (même empreinte SHA-256), **alors** il n'est pas relu (cache).
- Exigences : EF-08, EF-09, ENF-03.

### US-04 — Lire une synthèse d'expert
*En tant que comptable, je veux comprendre en une minute où en est le rapprochement.*

- **Quand** j'ouvre un rapprochement, **alors** je vois les soldes banque et comptable, le nombre de correspondances, l'écart final et son statut (équilibré, à l'arrondi près, écart à justifier).
- **Alors** l'état de rapprochement est présenté en deux colonnes, comptabilité et banque, avec un texte d'analyse rédigé et la liste des contrôles avec leur résultat.
- Exigences : EF-14 à EF-17.

### US-05 — Traiter les écarts
*En tant que comptable, je veux que chaque opération non rapprochée reçoive une proposition de traitement modifiable.*

- **Étant donné** une opération bancaire non comptabilisée dont le libellé évoque des frais, **alors** elle est proposée en compte 6318, à comptabiliser.
- **Étant donné** des agios, **alors** ils sont proposés en compte 6745.
- **Étant donné** une écriture comptable absente du relevé, **alors** elle est proposée en suspens à reporter.
- **Quand** je modifie la catégorie, le compte ou l'action d'une ou plusieurs lignes, **alors** la modification est enregistrée immédiatement et n'est plus écrasée par l'automate.
- **Quand** je coche « Mémoriser comme règle », **alors** une règle de classement est créée pour les prochaines fois.
- Exigences : EF-12, EF-13, EF-18, EF-19.

### US-06 — Pointer à la main
*En tant que comptable, je veux corriger le pointage automatique quand il se trompe ou n'a rien trouvé.*

- **Quand** je sélectionne n lignes banque et m lignes comptables puis « Pointer », **alors** un pointage manuel est créé, avec l'écart éventuel affiché.
- **Quand** je dépointe un pointage, **alors** les lignes redeviennent libres et reçoivent une proposition de classement.
- **Quand** je relance le pointage automatique, **alors** mes pointages manuels sont conservés.
- Exigences : EF-10, EF-11, EF-20.

### US-07 — Assurer la continuité avec la période précédente
*En tant que comptable, je veux que le solde d'ouverture soit contrôlé par rapport au dernier état validé.*

- **Étant donné** un premier rapprochement du compte dans l'application, **quand** je saisis l'arrêté et les soldes du dernier état validé, **alors** les contrôles de continuité C1 et C2 sont actifs.
- **Étant donné** un état validé dans l'application, **alors** la période suivante reprend seule ses soldes et ses suspens, sans saisie.
- Exigences : EF-21, EF-22.

### US-08 — Valider et produire les livrables
*En tant que comptable, je veux, en un clic, obtenir les documents définitifs et ranger les pièces.*

- **Quand** je valide, **alors** sont produits un classeur Excel de 8 onglets, un PDF (état signable et rapport explicatif) et un CSV d'écritures, dans `2_TRAITES/<compte>/<période>/`.
- **Alors** les pièces sources sont déplacées dans `sources/` et un `audit.json` est écrit, avec qui, quand, les empreintes SHA-256 et le journal.
- **Étant donné** un contrôle en anomalie ou un écart non justifié, **alors** la validation exige une confirmation explicite.
- **Alors** les dossiers « à traiter » ne contiennent plus que ce qui reste à faire.
- Exigences : EF-23 à EF-27.

### US-09 — Documents à l'identité de l'entreprise
*En tant que DAF, je veux que les rapports portent le nom, le logo et l'adresse de mon entreprise.*

- **Quand** je renseigne l'identité dans Paramètres (raison sociale, adresse, ville, pays, téléphone, e-mail, identifiant fiscal, logo PNG/JPG, couleur), **alors** elle figure en tête du PDF et de chaque onglet Excel.
- **Alors** la mention de l'éditeur FACIL figure toujours en pied de page des documents et dans l'interface.
- Exigences : EF-28, EF-29.

### US-10 — Mises à jour
*En tant qu'administrateur, je veux que l'application se mette à jour depuis les releases officielles, avec l'accord de l'utilisateur.*

- **Étant donné** une connexion Internet et une version plus récente publiée, **quand** l'application démarre, **alors** un bandeau propose la mise à jour, et l'installation n'a lieu qu'après un clic sur « Installer ».
- **Étant donné** l'absence de connexion, **alors** l'application fonctionne normalement, sans message bloquant.
- Exigences : EF-30, ENF-06.

### US-11 — Supervision par l'IA sans lecture des données (v2)
*En tant qu'utilisateur de Claude, je veux lancer « rapprochement » et laisser le modèle superviser le processus, sans qu'il voie mes données.*

- **Quand** j'installe l'extension `.mcpb` puis lance la commande, **alors** l'espace de travail est créé et l'analyse est lancée.
- **Alors** les outils MCP ne renvoient que des **statuts et indicateurs agrégés** : nombre de lignes, taux de pointage, statut des contrôles, statut d'équilibre. Ils ne renvoient jamais de libellé, de montant ou de tiers.
- Exigences : EF-31, ENF-01.

## 5. Exigences

### 5.1 Exigences fonctionnelles

| ID | Exigence | Priorité | Statut v1.0 |
|---|---|---|---|
| EF-01 | Créer automatiquement l'espace de travail et ses sous-dossiers au démarrage. | Must | Réalisé |
| EF-02 | Permettre de déplacer l'espace (variable `FACIL_RAPPRO_ESPACE`, option `--espace`). | Should | Réalisé |
| EF-03 | Lire les PDF à couche texte (extraction des mots positionnés). | Must | Réalisé |
| EF-04 | Lire les PDF scannés par OCR **local** (RapidOCR), y compris les pages pivotées ou légèrement inclinées. | Must | Réalisé |
| EF-05 | Lire les CSV (détection de l'encodage et du séparateur), XLSX/XLSM (première feuille) et OFX. | Must | Réalisé (XLS ancien format : non pris en charge, voir § 7) |
| EF-06 | Reconnaître automatiquement les colonnes (date, valeur, libellé, référence, pièce, débit, crédit, montant, solde, solde débiteur/créditeur). | Must | Réalisé |
| EF-07 | Distinguer relevé bancaire et extrait comptable par le contenu, y compris dans un même PDF. | Must | Réalisé |
| EF-08 | Apparier chaque relevé avec l'extrait comptable du même compte et de la même période. | Must | Réalisé |
| EF-09 | Lancer l'analyse automatiquement à l'arrivée de fichiers nouveaux. | Should | Réalisé (côté interface) |
| EF-10 | Pointer automatiquement : 1↔1 au montant exact, 1↔n et n↔1 par combinaison, 1↔1 à l'arrondi près, dans une fenêtre de dates. | Must | Réalisé |
| EF-11 | Permettre le pointage et le dépointage manuels n↔m, avec écart affiché. | Must | Réalisé |
| EF-12 | Classer les opérations bancaires non rapprochées par règles paramétrables (SYSCOHADA par défaut). | Must | Réalisé |
| EF-13 | Classer les écritures comptables non rapprochées en suspens, avec repérage des suspens anciens. | Must | Réalisé |
| EF-14 | Calculer l'état de rapprochement (soldes rapprochés des deux côtés, écart, statut). | Must | Réalisé |
| EF-15 | Exécuter les contrôles C1 à C11 et en afficher le résultat. | Must | Réalisé |
| EF-16 | Rédiger une explication textuelle du résultat. | Must | Réalisé |
| EF-17 | Afficher les données lues, avec les lignes corrigées à l'import signalées. | Should | Réalisé |
| EF-18 | Permettre de reclasser une ou plusieurs lignes (catégorie, compte, libellé, action). | Must | Réalisé |
| EF-19 | Apprendre une règle depuis un reclassement (« Mémoriser comme règle »). | Should | Réalisé |
| EF-20 | Relancer le pointage automatique en conservant les pointages manuels. | Should | Réalisé |
| EF-21 | Contrôler la continuité avec le dernier état validé, ou saisi à la main pour le premier. | Must | Réalisé |
| EF-22 | Reporter automatiquement les suspens sur la période suivante. | Must | Réalisé |
| EF-23 | Générer les écritures de régularisation équilibrées, regroupées par compte. | Must | Réalisé |
| EF-24 | Produire à la validation un Excel de 8 onglets, un PDF et un CSV d'import. | Must | Réalisé |
| EF-25 | Archiver les sources dans `2_TRAITES/<compte>/<période>/sources/`. | Must | Réalisé |
| EF-26 | Écrire un journal d'audit (`audit.json`) avec empreintes SHA-256. | Must | Réalisé |
| EF-27 | Conserver un historique consultable des rapprochements validés. | Must | Réalisé |
| EF-28 | Personnaliser l'identité de l'entreprise cliente sur les rapports. | Must | Réalisé |
| EF-29 | Afficher en permanence l'identité de l'éditeur FACIL. | Must | Réalisé |
| EF-30 | Vérifier et installer les mises à jour depuis GitHub Releases, après accord. | Should | Réalisé |
| EF-31 | Extension Claude `.mcpb` : commande « rapprochement », outils à retour agrégé. | Should | **v2, à réaliser** |
| EF-32 | Autocompléter comptes, catégories, libellés, journaux et banques déjà utilisés. | Should | Réalisé |
| EF-33 | Aide intégrée : la documentation utilisateur dans l'application. | Should | Réalisé (si le site est embarqué au packaging) |

### 5.2 Exigences non fonctionnelles

| ID | Exigence | Mesure / preuve |
|---|---|---|
| ENF-01 | **Confidentialité** : aucune donnée comptable ou bancaire ne quitte le poste. | Serveur lié à `127.0.0.1` ; OCR local ; seule sortie réseau : la lecture publique de la dernière release GitHub (désactivable). |
| ENF-02 | **Sécurité locale** : l'API refuse les requêtes dont l'en-tête `Host` n'est pas local (anti DNS-rebinding) et les chemins hors de l'espace de travail. | Middleware `garde_hote`, fonction `dans_espace`. |
| ENF-03 | **Performance** : analyse du cas pilote en environ 1 minute (OCR compris) ; relecture instantanée grâce au cache par empreinte. | Mesure sur le cas pilote. |
| ENF-04 | **Exactitude** : calculs en `Decimal`, jamais en flottant ; aucun montant masqué (décimales affichées dès qu'elles existent). | `modeles.py`, `texte.fmt_montant`. |
| ENF-05 | **Fiabilité de lecture** : chaque ligne lue est confrontée à la continuité du solde courant ; les lignes corrigées ou incertaines sont signalées. | `reparer_par_solde`, contrôles C3c/C4c. |
| ENF-06 | **Fonctionnement hors ligne** complet, mises à jour exceptées. | Interface sans dépendance externe, sans étape de build. |
| ENF-07 | **Traçabilité** : chaque action utilisateur est journalisée et horodatée. | `Session.trace`, onglet Journal, `audit.json`. |
| ENF-08 | **Utilisabilité** : prise en main sans formation, 3 actions, vocabulaire univoque (« Comptabilité » / « Banque »). | Tests utilisateurs pilote. |
| ENF-09 | **Portabilité** : Windows 10/11 64 bits ; développement possible sous Linux/macOS. | CI Ubuntu + Windows. |
| ENF-10 | **Maintenabilité** : un seul cœur Python partagé par l'API web (v1) et le serveur MCP (v2) ; lint `ruff`, tests `pytest`. | Pipeline CI. |
| ENF-11 | **Accessibilité** : navigation clavier, rôles ARIA sur les onglets et la modale, contrastes AA de la charte. | Revue d'accessibilité. |

## 6. Hors périmètre

| Hors périmètre v1 | Motif / alternative |
|---|---|
| Connexion directe aux banques (API, EBICS, SWIFT) | Contraire au principe « local, sans transmission » ; les relevés sont déposés. |
| Écriture directe dans Sage X3 ou un autre logiciel comptable | L'application produit un CSV d'import ; la passation reste un acte du comptable. |
| Formats MT940, CAMT.053, QIF, XLS (Excel 97-2003) | Non implémentés en v1.0. Le garde-données de la CI les connaît, pas les importeurs. |
| Plusieurs devises sur un même compte, conversion de change | Une devise par compte. |
| Multi-utilisateur, partage réseau de l'espace, droits | Application mono-poste ; la base SQLite n'est pas conçue pour l'accès concurrent. |
| Lettrage du grand livre, rapprochement tiers (clients/fournisseurs) | Autre processus. |
| macOS / Linux pour l'utilisateur final | Le code fonctionne, mais seul Windows est packagé et supporté. |
| Signature électronique des états | État PDF « signable » à la main (cases Établi / Vérifié / Approuvé). |

## 7. Limites connues (v1.0)

!!! warning "À connaître avant le déploiement"
    - **OCR** : la qualité dépend du scan. En dessous de 200 DPI effectifs, ou avec des tampons et des annotations manuscrites sur les montants, des lignes peuvent être mal lues. La continuité du solde en corrige une partie et signale le reste. Un relevé **sans colonne de solde** ne peut pas être réparé : seule la cohérence globale (C3) le contrôle.
    - **En-têtes non reconnus** : un tableau dont l'en-tête ne contient pas au moins une colonne de date, une colonne de montant et une troisième colonne reconnue est ignoré (« Aucun tableau reconnu »).
    - **Pages ignorées** : une page contenant « état de rapprochement », « impression des pièces » ou « critères de tri » est écartée volontairement. C'est utile pour ne pas relire un ancien état, mais un relevé portant ces mots serait ignoré.
    - **XLS** : l'ancien format `.xls` n'est pas pris en charge (refusé au dépôt) ; il faut enregistrer le fichier en `.xlsx`.
    - **Tolérance d'arrondi** : un seul paramètre (1 par défaut), commun à toutes les devises. Le cadrage prévoyait une tolérance par devise.
    - **Doublons** : le contrôle C7 signale deux lignes de même date, même montant et même libellé. Des frais identiques prélevés le même jour sont légitimes et déclenchent ce signalement ; l'utilisateur doit le lever.

## 8. Métriques de succès

| Métrique | Cible | Mesure | Base pilote |
|---|---|---|---|
| Temps de traitement par compte et par trimestre, validation comprise | < 10 min (O1) | Chronométrage pilote | ~1 min d'analyse, plus la revue |
| Taux de pointage automatique des écritures comptables | ≥ 95 % | `taux_pointage`, correspondances / écritures | 17 / 17 |
| Lignes lues par OCR confirmées par le solde courant | ≥ 98 % | Contrôles C3c/C4c | 100 % |
| Rapprochements validés avec écart non justifié | 0 | Statut `ecart` à la validation | 0 (écart résiduel < 1 XAF, tracé et expliqué) |
| Contrôles exécutés par rapprochement | 100 % (O2) | Présence de C1 à C8 dans `audit.json` | 100 % |
| Données transmises sur Internet | 0 octet de donnée métier (O4) | Revue de code, capture réseau | 0 |
| Actions utilisateur pour un rapprochement sans anomalie | 3 (O5) | Test utilisateur | 3 (déposer, vérifier, valider) |

## 9. Dépendances et hypothèses

- Le client fournit des relevés **comportant un solde courant ou des soldes d'ouverture et de clôture**. C'est le cas des pièces pilotes.
- Le grand livre est extrait **compte par compte**, pour la même période que le relevé.
- Le poste dispose de Microsoft Edge (présent par défaut sous Windows 10/11) ; à défaut, le navigateur par défaut est utilisé.
- Le plan comptable est le SYSCOHADA révisé. Les règles sont modifiables pour un autre plan.
