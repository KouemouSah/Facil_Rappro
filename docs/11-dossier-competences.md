# Dossier de compétences, concepts et acquis

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

Ce dossier capitalise les savoirs mobilisés par Facil_Rappro. Chaque domaine présente les **concepts** (ce qu'il faut savoir), la **mise en œuvre** dans le projet (où le voir) et les **acquis**, c'est-à-dire les enseignements transférables à d'autres projets.

<div class="facil-colonnes">
  <div class="facil-colonne facil-colonne--plus"><span class="facil-colonne__icone">:lucide-scale:</span><span class="facil-colonne__titre">Métier</span>
    <ul><li>:lucide-check-check: Rapprochement bancaire</li><li>:lucide-check-check: SYSCOHADA révisé</li><li>:lucide-check-check: Contrôle interne et audit</li></ul></div>
  <div class="facil-colonne facil-colonne--neutre"><span class="facil-colonne__icone">:lucide-layers:</span><span class="facil-colonne__titre">Technique</span>
    <ul><li>:lucide-check-check: Vision documentaire et OCR</li><li>:lucide-check-check: Algorithmes d'appariement</li><li>:lucide-check-check: Architecture local-first</li><li>:lucide-check-check: MCP et agents</li></ul></div>
  <div class="facil-colonne facil-colonne--plus"><span class="facil-colonne__icone">:lucide-shield-check:</span><span class="facil-colonne__titre">Industrialisation</span>
    <ul><li>:lucide-check-check: CI/CD GitHub Actions</li><li>:lucide-check-check: Packaging Windows</li><li>:lucide-check-check: Sécurité et confidentialité</li><li>:lucide-check-check: UX sans formation</li></ul></div>
</div>

## 1. Comptabilité et rapprochement bancaire (SYSCOHADA)

**Concepts**

- **Rapprochement bancaire** : il justifie, à une date donnée, la différence entre le solde du relevé et celui du compte 52x. Il le fait par les opérations enregistrées d'un seul côté.
- **Les deux points de vue** : un crédit sur le relevé (en faveur du client) correspond à un débit au 52x. D'où la nécessité d'une convention de signe unique.
- **Suspens** :
    - opérations en banque non comptabilisées : agios, frais, virements reçus ;
    - écritures comptables non passées en banque : chèques émis, remises.
    Les premières se régularisent par écriture ; les secondes se reportent.
- **SYSCOHADA révisé** :
    - classe 5, trésorerie (521 banques) ;
    - 631 frais bancaires, dont 6318 autres frais bancaires ;
    - 674 intérêts, dont 6745 intérêts bancaires et sur opérations de trésorerie ;
    - 47 débiteurs et créditeurs divers, dont 471 compte d'attente.
- **Continuité** : le solde d'ouverture d'une période est le solde de clôture rapproché de la précédente. C'est le premier contrôle d'un auditeur.
- **Devises sans subdivision** : le XAF n'a pas de centimes. Un grand livre tenu à 2 décimales crée des écarts d'arrondi, qu'il faut **tracer** plutôt qu'absorber.

**Mise en œuvre** : `moteur.REGLES_DEFAUT`, `moteur.etat`, contrôles C1, C2 et C8 avec la notion d'écart « hérité de l'ouverture » ; [spécifications § 6–8](05-specifications-workflows.md).

**Acquis**

- Le vocabulaire du client (« notre compte chez eux ») est source d'erreurs. Un produit doit imposer un vocabulaire univoque : *Banque* et *Comptabilité*.
- Les états manuels contiennent des erreurs de date que personne ne voit. Un état calculé n'en contient pas.
- Un écart inférieur à 1 XAF n'est pas « rien » : il dit que le grand livre porte des décimales, et il doit être expliqué.

## 2. OCR et vision documentaire

**Concepts**

- **OCR** : il produit des boîtes de texte avec une confiance. Un tableau doit ensuite être *reconstruit* : rangées, colonnes, en-têtes.
- **Prétraitement** :
    - redressement de l'inclinaison (*deskew*) ;
    - détection d'orientation : pages scannées en paysage ;
    - résolution, ici 200 DPI.
- **Modèles légers locaux** : RapidOCR exécute des modèles de détection et de reconnaissance au format ONNX, sans GPU ni service distant.
- **Vérification par redondance** : un relevé contient une somme de contrôle par ligne, le solde courant. Il permet de détecter **et** de corriger une erreur de lecture.

**Mise en œuvre** : `importers/pdf.py` (rotation et redressement), `importers/disposition.py` (rangées, en-tête, affectation par proximité, alignement à droite des montants, éclatement des dates collées), `reparer_par_solde`.

**Acquis**

- La précision de l'OCR n'est pas le bon indicateur. Le bon indicateur est **la part des lignes confirmées par une contrainte métier** : 100 % sur le pilote.
- Un nombre dans un libellé (« REF 77812 ») ressemble à un montant. La géométrie, avec le bord droit aligné sur la colonne, le distingue mieux que l'expression régulière.
- Il faut toujours montrer à l'utilisateur ce qui a été lu (onglet *Données lues*) et marquer ce qui a été corrigé.

## 3. Algorithmes d'appariement

**Concepts**

- **Appariement biparti** : chaque ligne bancaire est associée à au plus une ligne comptable. L'heuristique gloutonne par score décroissant est un bon compromis face à l'affectation optimale (algorithme hongrois), quand les scores sont nettement séparés.
- **Somme de sous-ensemble** (*subset sum*) : trouver k lignes dont la somme égale un montant est NP-complet en général. On le borne en pratique par un pool limité (16), une taille maximale (4) et une fenêtre de dates.
- **Similarité de chaînes** : `token_set_ratio` (RapidFuzz), tolérant à l'ordre des mots et aux mots en plus ; normalisation préalable (minuscules, sans accents, compactage).
- **Concordance de références** : les jetons alphanumériques (n° de facture, de chèque, de pièce) sont des identifiants forts.

**Mise en œuvre** : `moteur.pointer` (3 passes), `_score`, `_sim_ref`, `_ecart_jours` sur la date d'opération **ou** la date de valeur ; garde anti-doublon C11.

**Acquis**

- L'ordre des passes est une décision métier : d'abord le sûr (exact), puis le combinatoire, puis l'approché.
- Un algorithme d'appariement doit savoir **ne pas conclure**. Quand deux montants égaux sont trop éloignés dans le temps, il vaut mieux signaler (C11) que proposer une écriture qui créerait un doublon.
- Les choix humains doivent survivre à une relance de l'automate.

## 4. Architecture local-first

**Concepts**

- **Local-first** : la donnée et le calcul restent sur le poste ; le réseau est optionnel.
- **Application web locale** : un serveur HTTP sur la boucle locale, plus une fenêtre de navigateur en mode application. On obtient une interface moderne sans Electron, et donc sans embarquer un second Chromium.
- **Cycle de vie** : port libre, détection d'une instance existante, arrêt à la fermeture de la fenêtre (adieu par `sendBeacon`, délai de grâce pour un rechargement) plutôt qu'au silence, que Windows provoque en endormant une fenêtre inactive.
- **Persistance embarquée** : SQLite, cache adressé par contenu (SHA-256).
- **Architecture hexagonale légère** : un domaine pur (moteur) et des adaptateurs (API, MCP, import, stockage).

**Mise en œuvre** : `launcher.py`, `api.py`, `stockage.py`, `espace.py`, [documentation technique § 2](10-documentation-technique.md#2-architecture-en-couches).

**Acquis**

- Un cache par empreinte rend l'OCR acceptable : on ne paie la lecture qu'une fois.
- Un dossier de travail visible dans l'Explorateur (*à traiter* puis *traités*) est l'interface la plus naturelle pour un comptable. L'application la complète, elle ne la remplace pas.

## 5. CI/CD et ingénierie logicielle

**Concepts** : GitFlow allégé, protections de branches, *squash merge*, historique linéaire, Conventional Commits, SemVer, matrices de tests multi-OS, analyse statique (ruff, CodeQL), détection de secrets (gitleaks, secret scanning), Dependabot, releases sur tag, GitHub Pages.

**Mise en œuvre** : [politique GitHub et CI/CD](06-politique-github-cicd.md), `.github/`, `pyproject.toml` (ruff, marqueurs pytest).

**Acquis**

- Sur un dépôt public, la confidentialité se **prouve par la CI** : le garde-données bloque tout fichier de données hors fixtures. Les tests sur pièces réelles s'exécutent hors CI, et sont ignorés quand les pièces sont absentes.
- Les fixtures **générées** (`generer.py`) valent mieux que des fixtures anonymisées à la main : il n'y a aucun risque de résidu.
- La documentation est un livrable construit en `--strict` : un lien cassé fait échouer la construction.

## 6. Packaging Windows

**Concepts**

- **PyInstaller en mode *onedir*** : démarrage plus rapide qu'en *onefile* ; données embarquées (`web/`, aide, modèles OCR) ; imports cachés.
- **Inno Setup** : installation par utilisateur (`PrivilegesRequired=lowest`), raccourcis, pré-création de dossiers, fermeture et relance lors d'une mise à jour (`CloseApplications`, `RestartApplications`), mode silencieux.
- **Mise à jour automatique** : interrogation de l'API GitHub Releases, comparaison SemVer, téléchargement, puis `/SILENT /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS`.
- **Signature Authenticode** et réputation SmartScreen.

**Mise en œuvre** : `packaging/facil_rappro.spec`, `packaging/installateur.iss`, `mises_a_jour.py`.

**Acquis**

- Un exécutable fenêtré n'a ni `stdout` ni `stderr`. Il faut rediriger vers un journal, sinon la moindre écriture console plante le programme (`launcher.main`).
- La désinstallation ne doit jamais supprimer les données de l'utilisateur.

## 7. MCP et agents

**Concepts**

- **Model Context Protocol** : un serveur expose des *outils* et des *invites* (prompts) à un client LLM, par stdio.
- **Extension `.mcpb`** : archive qui contient un manifeste (`manifest.json` : outils, configuration utilisateur, compatibilité) et le serveur, ici un exécutable.
- **Supervision sans lecture** : l'agent pilote le processus et interprète des **statuts agrégés** (codes de contrôle, compteurs). Il n'a jamais accès aux données ; la décision finale reste humaine.

**Mise en œuvre** : `mcp_serveur.py` (5 outils, invite `rapprochement`, règles de supervision), `packaging/mcpb/manifest.json`, `tests/test_mcp.py` (test anti-fuite).

**Acquis**

- La confidentialité vis-à-vis du modèle se **conçoit dans la signature des outils** : ce que l'outil ne renvoie pas ne peut pas fuiter. Elle se vérifie par un test qui cherche les valeurs interdites dans les réponses.
- Garder la logique métier testable sans le SDK MCP protège des changements de version du SDK.

## 8. Sécurité et confidentialité

**Concepts** : surface d'attaque locale (boucle locale, DNS rebinding, CSRF), contrôle de l'en-tête `Host`, confinement des chemins, intégrité par hachage, chaîne d'approvisionnement logicielle, minimisation des données.

**Mise en œuvre et limites** : [documentation technique § 8](10-documentation-technique.md#8-securite). Les risques résiduels y sont listés honnêtement : CSRF sur les routes simples, verrouillage côté serveur, vérification de l'installateur.

**Acquis**

- « Écoute sur 127.0.0.1 » ne suffit pas : toute page web du poste peut joindre l'adresse locale. Il faut une garde `Host` et, idéalement, un jeton de session.
- Une règle d'interface (confirmer une anomalie) doit aussi exister côté serveur.

## 9. UX pour un public non technique

**Concepts** : réduction du nombre d'actions (déposer, vérifier, valider), automatismes visibles (analyse lancée seule, progression), valeurs par défaut sûres, autocomplétion contre ressaisie, statuts lisibles (équilibré, à l'arrondi près, écart), explication en langage naturel, action destructrice confirmée, accessibilité (rôles ARIA, clavier, contrastes AA), thème sombre.

**Mise en œuvre** : `web/app.js`, [guide utilisateur](09-guide-utilisateur.md).

**Acquis**

- L'utilisateur fait confiance à un automate qui **montre son travail** : données lues, motif de chaque pointage, journal.
- Une proposition modifiable vaut mieux qu'une décision automatique, et mieux qu'une question.
