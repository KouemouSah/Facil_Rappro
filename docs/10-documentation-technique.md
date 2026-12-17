# Documentation technique (développeur)

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026 · code de référence : `src/facil_rappro/` 1.0.0

Les règles de gestion sont spécifiées dans les [spécifications](05-specifications-workflows.md) ; ce document décrit **comment** elles sont implémentées. La mise en place du poste est décrite dans la [configuration](07-configuration-environnement.md).

## 1. Principes d'architecture

| Principe | Mise en œuvre |
|---|---|
| **Local-first** | Le serveur HTTP écoute sur `127.0.0.1` uniquement. L'OCR tourne en local (ONNX). La base est un fichier SQLite dans l'espace de travail. Aucune télémétrie. |
| **Un cœur, deux façades** | Le même moteur Python sert l'API web (v1) et le serveur MCP (v2). |
| **Déterminisme** | Aucune IA générative dans le traitement. Le pointage, le classement et l'explication sont des algorithmes et des règles explicites, reproductibles et testables. |
| **Exactitude** | `Decimal` partout ; une convention de signe unique (« flux ») ; aucun montant masqué. |
| **Humain dans la boucle** | L'automate propose, l'utilisateur dispose. Les choix manuels sont prioritaires et journalisés ; la validation est un acte explicite. |
| **Zéro build front** | HTML, CSS et JavaScript natifs, sans framework ni dépendance. Ils sont servis tels quels et fonctionnent hors ligne. |

## 2. Architecture en couches

```mermaid
flowchart TB
  subgraph PRES["Présentation"]
    UI["web/ — index.html, app.js, styles.css<br/>SPA sans build, routage par #hash"]
    EDGE["Fenêtre Edge --app<br/>(launcher.ouvrir_fenetre)"]
    CL["Claude Desktop<br/>(v2, client MCP)"]
  end
  subgraph FACADES["Façades"]
    API["api.py — FastAPI<br/>127.0.0.1, garde Host, tâche de fond"]
    MCP["mcp_serveur.py — stdio<br/>outils à retour agrégé"]
    LAN["launcher.py — uvicorn, port,<br/>arrêt à la fermeture de la fenêtre"]
  end
  subgraph METIER["Domaine"]
    MOT["moteur.py — pointage, classement,<br/>état, contrôles, écritures, explication"]
    RAP["rapports.py — Excel, PDF, CSV"]
    MOD["modeles.py — Ligne, Releve, flux"]
  end
  subgraph INFRA["Infrastructure"]
    ESP["espace.py — dossiers, découverte,<br/>appariement, archivage"]
    IMP["importers/ — pdf, disposition, tableur"]
    STO["stockage.py — SQLite"]
    MAJ["mises_a_jour.py — GitHub Releases"]
    TXT["texte.py — montants, dates"]
  end
  FS[("Espace de travail<br/>Documents\\Facil_Rappro")]
  DB[("facil_rappro.db")]
  GH(["api.github.com<br/>(lecture publique)"])
  EDGE --> UI --> API
  CL --> MCP
  LAN --> API
  API --> MOT & RAP & ESP & STO & MAJ
  MCP --> ESP & MOT & STO
  ESP --> IMP & STO
  IMP --> TXT & MOD
  MOT --> MOD & TXT
  ESP --> FS
  STO --> DB
  MAJ -.-> GH
```

Les dépendances vont toujours vers le bas. `moteur` ne connaît ni HTTP, ni SQLite, ni le système de fichiers : il est testé en mémoire.

## 3. Modèle de données

### 3.1 Objets du domaine

```mermaid
classDiagram
  class Ligne {
    id: str  « B1, C3, RB1… »
    cote: banque | compta
    date, date_valeur: date
    libelle, reference, piece: str
    debit, credit: Decimal
    solde: Decimal?
    confiance: float
    alertes: list~str~
    page: int?
    flux() Decimal
    montant() Decimal
  }
  class Releve {
    cote, fichier, methode
    numero_compte, intitule, devise
    debut, fin: date
    solde_ouverture, solde_cloture: Decimal?
    total_debit_annonce, total_credit_annonce
    empreinte: sha256
    alertes, pages
  }
  class Session {
    id, statut: brouillon | valide
    debut, fin
    precedent: dict?
    classements: dict~id, dict~
    journal: list
    valide_le, valide_par, note
  }
  class Pointage {
    id
    banque: list~id~
    compta: list~id~
    mode: exact | combinaison | approche | frais | manuel
    score: float
    ecart: Decimal
    motif: str
    code: str  lettrage AA, AB…
  }
  class Compte {
    id, intitule, banque
    numero_bancaire, compte_comptable
    journal, devise
  }
  class Parametres {
    fenetre_jours = 20
    tolerance_arrondi = 1
    taille_max_combinaison = 4
    jours_suspens_ancien = 60
    regles: list~Regle~
  }
  class Regle {
    motif: regex
    categorie, compte, libelle
    sens: tous | entree | sortie
    action: a_comptabiliser | suspens | ignorer
  }
  Releve "1" *-- "n" Ligne
  Session "1" --> "1" Compte
  Session "1" *-- "2" Releve : banque, compta
  Session "1" *-- "n" Pointage
  Parametres "1" *-- "n" Regle
```

### 3.2 Convention de signe « flux »

`Ligne.flux` est le mouvement **en faveur de l'entreprise** : `crédit − débit` pour la banque, `débit − crédit` pour la comptabilité. Deux lignes se rapprochent si leurs flux sont égaux. Tout le moteur repose sur cette seule grandeur. Exemple : des frais bancaires de 11 500 ont un flux de −11 500 sur le relevé (débit banque), et de −11 500 une fois comptabilisés (crédit du 52x). La fonction `disposition._orienter` fait l'opération inverse : elle reconstitue débit et crédit à partir d'un flux signé.

### 3.3 Base SQLite (`3_PARAMETRES/facil_rappro.db`)

| Table | Colonnes | Contenu |
|---|---|---|
| `parametres` | `cle` PK, `valeur` (JSON) | `entreprise`, `parametres` (tolérances et règles), `precedent:<compte_id>` (saisie manuelle) |
| `comptes` | `id` PK, `donnees` (JSON `Compte`) | Référentiel des comptes bancaires |
| `cache` | `empreinte` PK, `nom`, `releves` (JSON), `lu_le` | Résultat de lecture par SHA-256 : un fichier n'est lu qu'une fois |
| `sessions` | `id` PK, `compte_id`, `debut`, `fin`, `statut`, `donnees` (JSON complet), `cree_le`, `valide_le`, `dossier` | Brouillons et rapprochements validés ; `donnees.report` contient ce qui passe à la période suivante |

Index : `ix_sessions_compte (compte_id, fin)`. L'accès est protégé par un `threading.RLock`, avec `check_same_thread=False`. La base est mono-processus et n'est pas prévue pour un partage réseau.

La sérialisation passe par `modeles.en_json`. Un `Decimal` entier devient `int`, sinon `float`. Les dates passent en ISO. La désérialisation utilise `releve_depuis_json` et `session_depuis_json`.

!!! note "Précision de la sérialisation"
    `en_json` convertit les `Decimal` non entiers en `float` pour le JSON. C'est sans effet pour des montants à 2 décimales, relus via `Decimal(str(v))`, mais une évolution vers des chaînes décimales serait plus stricte.

## 4. Pipeline d'import

```mermaid
flowchart LR
  F["Fichier"] --> X{"Extension"}
  X -- ".pdf" --> P["pdf.lire_pdf"]
  X -- ".csv .txt .xlsx .xlsm" --> T["tableur.lire_tableau"]
  X -- ".ofx" --> O["tableur.lire_ofx"]
  X -- ".sta .mt940 .940<br/>(.txt au contenu MT940)" --> MT["mt940.lire_mt940"]
  X -- ".xml (CAMT.052/053)" --> CA["camt.lire_camt"]
  P --> M["mots_page : texte natif ≥ 15 mots ?"]
  M -- "oui" --> N["mots PyMuPDF"]
  M -- "non" --> R["OCR RapidOCR 200 DPI<br/>redressement · essai 90°/270°"]
  N & R --> G["rangees (regroupement vertical)"]
  G --> H["detecter_entete"]
  H --> NP["nature_page : banque / compta"]
  NP --> E["extraire_lignes :<br/>colonnes, dates, montants, soldes, totaux"]
  T --> E2["en-tête dans 40 lignes,<br/>colonne_de()"]
  E & E2 & O & MT & CA --> RS["reparer_par_solde"]
  RS --> REL["Releve normalisé + SHA-256"]
```

Les étapes clés :

1. **Mots positionnés.** PyMuPDF donne les mots natifs avec leurs coordonnées. Pour un scan, RapidOCR renvoie des boîtes avec texte et confiance. L'angle médian des mots longs sert à redresser la page s'il est inférieur à 0,15 rad. **Orientation sans OCR inutile.** Une détection de texte seule (sans reconnaissance, à 100 dpi, environ 5 fois moins coûteuse qu'un OCR complet) dit si la page est couchée (plus de 40 % de boîtes verticales). Une page droite est lue une fois. Une page couchée est lue d'abord dans le sens qui a réussi à la page précédente (90° par défaut) ; la lecture s'arrête dès que l'en-tête se lit à l'endroit (colonne Date à gauche des montants) ou que la page est un état à ignorer. Sinon, l'autre quart de tour est lu et `_score_orientation` départage. Si le moteur n'expose pas sa détection, l'ancienne méthode s'applique (lecture droite, puis 90° et 270°). Mesure sur un dossier de 4 pages scannées dont 3 couchées : 10 passes OCR et 51,7 s avant, 6 passes et 29,1 s après (RapidOCR 1.4.4). **Fils de calcul OCR (1.2.3).** Sous Windows, ONNX Runtime prend par défaut tous les cœurs logiques ; sur un processeur hybride, les cœurs efficaces ralentissent les cœurs performants. `fils_ocr()` limite à la moitié des cœurs logiques, 8 au plus. Mesuré sur un Core Ultra 7 155H (22 fils), 4 pages scannées : 46 à 60 s par défaut, 27 à 31 s avec 8 fils (11 mesures). Sous Linux, le réglage par défaut est meilleur et il est conservé. La lecture de plusieurs pages en parallèle a été mesurée et écartée : 16 % de gain au mieux, plus lente avec 2 fils. **Page tête-bêche (1.2.3).** Le moteur remet chaque mot à l'endroit, mais les positions restent en miroir : l'en-tête se lit alors de droite à gauche (montants à gauche de la colonne Date). `_a_l_envers` le repère et la page est relue à 180° ; on garde la lecture la mieux notée. Une page droite ne coûte rien de plus.
2. **Rangées.** Les mots sont regroupés par centre vertical, avec un seuil d'une demi-hauteur médiane.
3. **En-tête.** `detecter_entete` retient la rangée qui reconnaît le plus de colonnes (vocabulaire `COLONNES`). Il faut au moins 3 colonnes, dont une date et une colonne numérique. Les paires de mots (« Solde débiteur ») et l'en-tête sur deux lignes sont gérés. Un en-tête abîmé par un cachet ou l'OCR (« Gredit », « Debil ») est reconnu par rapprochement approché (rapidfuzz ≥ 80, avec 10 points d'avance sur le deuxième candidat).
4. **Affectation.** Un mot va à la colonne numérique ou textuelle la plus proche de son centre. Un nombre n'est pris pour un montant que si son **bord droit** atteint la colonne : les montants sont alignés à droite. Une date collée à du texte (« 29/09/26DTA… ») est éclatée (`eclater`). Une date dont la barre oblique est lue « 1 » (« 07109/2026 ») est réparée (`texte.reparer_date_ocr`) : sans cela, la ligne entière était perdue. Une rangée sans date peut être un solde, un total ou la suite du libellé précédent. Une suite de libellé n'est rattachée que si elle est proche de la ligne précédente (au plus 2,2 interlignes). Un pied de page (« Page 1 sur 2 », « Siège social ») fige la page. Après un total ou un solde final, les rangées sont aussi « figées ».
4f. **Exemplaires multiples (1.2.4).** Un PDF peut contenir le même document imprimé plusieurs fois (grand livre avant et après les écritures de régularisation). `un_seul_exemplaire` découpe les pages d'un document : une page qui recommence par les mêmes premières écritures (date et montant des trois premières) ouvre un nouvel exemplaire. Le plus complet est gardé (le dernier à égalité) ; soldes et totaux sont repris de ses pages (`infos_pages`) ; les identifiants sont renumérotés ; une note dit quelles pages sont écartées, et une alerte est ajoutée si les exemplaires diffèrent. Avant, un dossier réel comptait trois fois son grand livre (300 M de débits lus pour 100 M imprimés).

4g. **Dates rognées, toutes formes (1.2.4).** Tout fragment court du côté Date (plus proche de la colonne Date que du libellé et de la date de valeur) contenant un chiffre et un séparateur (« 705/ », « /06/0 », « D2/2026 ») est une date rognée si la rangée a une date de valeur et un montant. `reparer_date_ocr` corrige aussi « 00703/2026 » → « 07/03/2026 ».

4h. **Échelle après relecture (1.2.4).** Les mots d'une page relue à 300 dpi sont ramenés à l'échelle de `DPI_OCR` : la page suivante sans en-tête hérite de ses colonnes. Sans cela, toutes ses rangées tombaient hors colonnes.

4c. **Zéro perte silencieuse (1.2.3).** Une rangée qui porte un débit, un crédit ou un montant mais qui n'est ni une opération, ni un solde, ni un total, ni un pied de page n'est plus écartée sans trace : `extraire_lignes` la renvoie dans `info["non_lues"]`, et elle devient une alerte du document (« rangée chiffrée non interprétée »), visible sur le tableau de bord et dans **Données lues**.

4d. **Relecture des pages incohérentes (1.2.3).** `ruptures()` lit la page, applique la réparation par le solde (§ 4.1) et compte ce qu'elle ne sait pas trancher : un solde écrasé que la ligne suivante ne confirme pas, ou une ligne incertaine. S'il en reste, la page est relue à 300 dpi et l'on garde la lecture qui a le moins de ruptures. Un montant corrigé et confirmé par la ligne suivante ne déclenche rien : sur les trois dossiers réels de référence, aucune relecture inutile.

4e. **Notes de lecture.** Chaque document porte `notes` (pages ignorées et pourquoi, pages sans opération, relectures) et `rotations` (rotation appliquée par page, réutilisée pour afficher la page à l'endroit).

4i. **Ligne « à vérifier » (1.2.5).** `Ligne.a_verifier` n'est vrai que si une alerte porte sur le montant ; les alertes de date (`ALERTES_DE_DATE`) font une « date déduite » (`Ligne.date_deduite`), information sans effet sur C3c/C4c. `reconstituer_date` reprend le chiffre des unités du jour visible (« 6/08/2026 ») et choisit le jour le plus proche de la date de valeur (10 jours au plus). Sur les dossiers réels de référence : 76 lignes « à vérifier » avant, 2 après (les deux dont le montant a été corrigé par le solde).

4j. **Versions conservées (1.2.5).** Quand les exemplaires d'un document diffèrent, `un_seul_exemplaire` les garde tous dans `Releve.exemplaires` (lignes sérialisées, soldes, totaux, pages) avec `exemplaire_retenu`, pour `changer_exemplaire`.

4b. **Scan rogné (1.2.3).** Quand le bord du scan ampute la date d'opération (« /10/2026 », « 6/08/2026 » pour 26/08), la ligne était perdue ou mal datée. Si le tableau a une colonne Date de valeur, `_date_tronquee` retient la date de valeur, et la ligne porte l'alerte « date d'opération rognée au scan ». Une date entière (deux chiffres pour le jour) n'est jamais remplacée. La période « du … au … » peut aussi être lue dans un libellé (« AGIOS DU 01/08 AU 31/08 ») quand l'en-tête est rogné : `lire_fichier` l'étend alors jusqu'à la dernière opération lue, avec une alerte.

5. **Documents multiples.** Les pages sont regroupées par nature. Une page sans en-tête reprend les colonnes de la précédente, mais pas son ordonnée : la lecture part du « report de solde » s'il existe, sinon du haut de la page. Avant, une première opération située plus haut que l'en-tête de la page 1 était perdue. Les pages d'états déjà établis sont ignorées (`page_ignoree`, tolérante aux confusions d'OCR : « RAPPR0CHEMENT »). Le PDF est toujours refermé après lecture : sous Windows, un fichier resté ouvert ne pouvait plus être retiré (`WinError 32`), et `DELETE /api/fichiers` renvoie désormais 409 avec un message clair si le fichier est ouvert ailleurs.
6. **Journal de l'analyse.** `facil_rappro.log` (rotation au-delà de 5 Mo) raconte, horodaté, tout le traitement : pour chaque page, la méthode, la rotation, le nombre de passes OCR et la durée, puis la décision (ignorée et pourquoi, relevé ou extrait, colonnes reconnues, lignes extraites, soldes et totaux imprimés lus) ; pour chaque document, compte, période, soldes d'ouverture et de clôture, totaux des débits et crédits, cohérence « ouverture + mouvements = clôture », totaux imprimés, et chaque ligne corrigée ou incertaine ; pour chaque rapprochement, les correspondances par mode, les soldes rapprochés, l'écart, les opérations à identifier, les suspens et les contrôles en anomalie. **Par défaut, aucun montant** : soldes « lus » ou « INTROUVABLE », cohérence conforme ou non, statut de l'écart, numéros de compte abrégés aux 4 derniers chiffres, montants des messages de contrôle masqués (`journal.texte`). Le **diagnostic détaillé** (Paramètres → Journal de diagnostic, `PUT /api/journal`, mémorisé) ajoute les montants, les numéros complets et le début du texte des pages ignorées ; son activation est elle-même journalisée.
7. **Versions.** Le cache de lecture (`cache.version`) et chaque rapprochement (`version`) portent la version d'Easy Rappro qui les a produits. Après une mise à jour, chaque fichier est relu ; un brouillon d'une version précédente jamais retouché (journal limité au rapprochement automatique) est refait, un brouillon modifié est conservé et signalé.
8. **Windows : pas de bridage énergétique.** Le serveur n'a pas de fenêtre visible ; Windows 11 le bridait (« EcoQoS ») sur les cœurs économes. `systeme.desactiver_bridage_energetique` (SetProcessInformation, ProcessPowerThrottling) est appelée au démarrage de l'application et du serveur MCP. Mesure sur Core Ultra 7 155H, 4 pages scannées : 183 s bridé, 38 s non bridé.

**Formats bancaires normalisés.** Ils sont lus sans heuristique de mise en page, côté banque, convention « flux » (crédit − débit) :

- **SWIFT MT940** (`importers/mt940.py`). L'enveloppe `{1:}{2:}{4: … -}` est retirée. Chaque `:20:` ouvre un relevé ; un relevé dont l'ouverture est `:60M:` (page intermédiaire) et dont le compte `:25:` est celui du précédent est fusionné avec lui. `:60F:`/`:62F:` donnent les soldes (`D` = débiteur, négatif). `:61:` donne la date de valeur, la date comptable (année déduite, passage d'année géré), le sens `C`/`D`/`RC`/`RD` (contre-passations signalées), le montant, le code opération (dans `piece`) et la référence (client, sinon banque après `//`). `:86:` (multi-lignes, sous-champs `?20…` aplatis) devient le libellé. Un `.txt` dont le contenu commence par `{1:` ou `:20:` est lu comme MT940.
- **ISO 20022 CAMT.053 / CAMT.052** (`importers/camt.py`), versions `.001.02` à `.001.08` : les espaces de noms sont ignorés. Compte `Acct/Id/IBAN` ou `Othr/Id`, devise, intitulé ; soldes `OPBD` (ou `PRCD`) et `CLBD` ; une ligne par `Ntry` comptabilisée (`BOOK`). Les écritures `PDNG`/`INFO` sont écartées et signalées. `RvslInd` inverse le sens. Libellé = `Ustrd` + `AddtlTxInf` + `AddtlNtryInf` + contrepartie ; référence = `EndToEndId` (sauf `NOTPROVIDED`), sinon `AcctSvcrRef`. **Sécurité :** un XML qui déclare un `DOCTYPE` ou une entité est refusé avant l'analyse (pas de XXE ni d'expansion d'entités) ; un XML qui n'est pas un relevé CAMT est refusé.
- Dans les deux cas, un écart entre ouverture + mouvements et clôture est signalé en alerte du relevé, puis traité par les contrôles habituels.

### 4.1 Algorithme de réparation par le solde

```text
prec ← solde_ouverture (ou solde(1) − flux(1), avec alerte)
pour chaque ligne i :
    a ← montant lu, b ← solde lu, s ← ligne suivante
    si b connu et | |b − prec| − a | ≤ 0,01 et a > 0 :
        orienter(ligne, b − prec)                 # le solde fixe le sens débit/crédit
    sinon si b connu et s.solde connu et | |s.solde − b| − s.montant | ≤ 0,01 et b ≠ prec :
        orienter(ligne, b − prec)                 # solde confirmé par la suivante → montant corrigé
        alerte « montant corrigé par le solde courant »
    sinon si a = 0 et b connu et b ≠ prec :
        orienter(ligne, b − prec)                 # montant illisible, même sur plusieurs lignes de suite
        alerte « montant illisible, déduit du solde courant »
    sinon si a > 0 :
        solde ← prec + flux                       # montant cru, solde recalculé
        alerte « solde corrigé » ou « solde absent, recalculé »
    sinon :
        alerte « ligne incertaine : montant illisible »
    prec ← solde de la ligne
si clôture absente : clôture ← prec ; sinon si écart > 0,01 : alerte sur le document
```

L'idée est d'utiliser **la redondance du relevé** : chaque solde courant est une somme de contrôle de la ligne. Une erreur de lecture isolée, sur un montant ou sur un solde, est détectée et corrigée. Plusieurs montants illisibles de suite sont déduits de leurs soldes ; l'ensemble reste vérifié par C3/C4 (ouverture + mouvements = clôture). Les alertes de ligne alimentent les contrôles C3c et C4c. C'est ce qui permet d'affirmer, sur le pilote, que 100 % des lignes lues par OCR sont confirmées.

## 5. Moteur

| Fonction | Rôle |
|---|---|
| `pointer(banque, compta, p, deja)` | 4 passes : exact 1↔1 glouton par score, combinaisons 1↔n / n↔1 (pool de 16, taille ≤ 4), approché ≤ tolérance, puis **frais inclus** : la banque a retenu en plus un montant de frais déjà vu sur le relevé (≤ 5 % de l'opération), écart porté par le pointage. Un suspens reporté (`R*`) se pointe sans limite de fenêtre de dates |
| `report_ouverture(s, p)` | Rapprochement précédent sans suspens détaillés (soldes saisis, ou aucun) : l'écart d'ouverture banque − compta, arrondi à la devise et supérieur à la tolérance, devient la ligne `RC0` côté comptabilité |
| `nouvelle_session(compte, b, c, p, precedent)` | Insère les suspens reportés (`RB*`, `RC*`), pointe, classe, journalise |
| `classer(s, p)` | Correspondance probable (C11), commission jumelle (même libellé, ±1 jour, montant au moins 20 fois plus petit qu'une autre sortie → frais), puis règles ordonnées pour la banque, suspens pour la comptabilité ; respecte `manuel` |
| `etat(s, p)` | Soldes rapprochés, écart, statut, écart d'ouverture, taux de pointage ; les frais inclus (`ecarts_frais`) sont des ajustements comptables |
| `ecritures(s, p)` | Regroupement par (compte, libellé, catégorie), écritures équilibrées, frais inclus compris |
| `controles(s, p)` | C1 à C11 et leurs sous-contrôles |
| `explication(s, p)` | Texte d'analyse en français, chiffré |
| `pointer_manuellement`, `depointer`, `reclasser`, `relancer` | Ajustements utilisateur, tous tracés par `Session.trace` |
| `suspens_pour_suite(s)` | Report vers la période suivante |
| `vue_complete(s, p)` | Objet unique consommé par l'interface et les rapports |
| `rapports.etat_comptes_reciproques(vue)` | Présentation des banques : « le compte … chez nous » (52, solde débiteur au débit) face à « notre compte à la … » (relevé, solde créditeur au crédit) ; solde précédent, opérations, solde à rapprocher, régularisations (frais et agios regroupés par nature, opérations à identifier détaillées), totaux, solde rapproché. Page paysage du PDF et onglet Excel |
| `rapports.compte_general(vue)` | Compte banque façon grand livre : ouverture, écritures lues, écritures « À PASSER », solde progressif, total des mouvements. Page paysage du PDF et onglet Excel |

**Complexité.**

- Passe 1 : indexation par flux, puis tri des candidates, soit O(n log n) en pratique.
- Passe 2 : bornée par le pool de 16 et la taille 4, soit au plus C(16,2) + C(16,3) + C(16,4) = 2 500 sommes par ligne. Le temps reste négligeable pour des relevés de quelques centaines de lignes.

**Score de la passe 1** : `100 − 1,5 × jours + 25 × réf + 10 × similarité` (voir RG-10). Le terme de référence domine volontairement : un n° de pièce ou de facture commun l'emporte sur la proximité de date.

### 5.x Analyse de l'écart (1.2.4)

`analyse_ecart(s, p)` est servie dans la vue (`analyse_ecart`). Les lignes non pointées figurent de part et d'autre de l'état, donc pointer ne change jamais l'écart. Il vaut exactement :

`écart = écart d'ouverture − Σ écarts des pointages (hors mode frais) − incohérence(banque) + incohérence(compta)`

où `incohérence(doc) = clôture lue − (ouverture lue + Σ flux des lignes propres)`. Chaque terme non nul devient une part, avec explication, onglet cible et, pour les incohérences, des indices (`_indices_lecture` : ligne de même montant, du double, écart divisible par 9). Un reste non nul, qui ne devrait pas exister, est affiché « Part non expliquée ». Vérifié sur un dossier réel (hors dépôt) : la somme des parts redonne l'écart affiché par la 1.2.3, et la part de lecture correspond exactement aux lignes non lues.

**Écriture globale de frais (`regrouper_frais`).** Elle s'exécute après le pointage automatique, à la création et à chaque relance. Elle cherche une écriture comptable non pointée de frais ou d'agios dont le montant est **exactement** égal à :
- Σ des lignes de frais et d'agios à comptabiliser (toutes, ou une seule nature) ;
- \+ Σ des frais retenus dans des virements (pointages `frais`) ;
- \+ éventuellement une combinaison des quasi-correspondances (4 au plus, testées exhaustivement).

Si elle la trouve, elle crée les pointages `frais` des quasi-correspondances retenues, puis un pointage `frais_global` (`couvre` = ces pointages `frais`) : `ecarts_frais` ignore les frais couverts, les lignes de frais ne sont plus proposées en écritures, et `analyse_ecart` compense l'écart du `frais_global` par celui des frais couverts. Une égalité au centime est une preuve aussi forte qu'un pointage au montant exact ; sinon, rien n'est automatique. Sur un dossier réel (hors dépôt), l'écriture « agios + frais » du comptable valait exactement 14 lignes de frais plus 4 frais retenus dans des virements : le rapprochement est complet, sans écriture proposée en double.

**Chaînage des périodes (1.2.5).** À la validation, `chainer_suivant` cherche le brouillon du même compte dont la période commence après celle validée (le plus proche) et lui applique `rattacher_precedent` : reports `R*` retirés puis réinsérés depuis le report validé, écart d'ouverture recalculé, pointage relancé, trace. Sans cela, le résultat dépendait de l'ordre de travail.

`verifications()` liste ce qui ne change pas l'écart mais fausserait les écritures :
- quasi-correspondances (même sens, ≤ 3 %, ≤ 7 jours), avec proposition « Pointer avec frais » si la banque a débité plus ;
- écriture comptable globale de frais (agios, frais, commissions) dont le montant est entre la moitié et le double des frais bancaires proposés ;
- opérations au compte d'attente 4711.

### 5.y Analyse multi-périodes (`analyse.py`, 1.2.5)

- `retenir` : une seule période par compte et par intervalle (validée d'abord, sinon le brouillon le plus récent), pour ne jamais compter deux fois les mêmes opérations.
- `lignes_plates` : une ligne par opération réelle, sans les reports `R*` (déjà comptés dans la période précédente), avec ses dimensions (compte, période, statut, mois, côté, sens, catégorie, compte comptable, traitement, lettrage). La catégorie vient du classement, sinon de la règle spécifique qui s'applique (pour les frais pointés dans un `frais_global`), sinon « Opérations rapprochées » ou « à identifier ».
- Frais : lignes de frais et d'agios du relevé + frais retenus dans des virements (pointages `frais`), au mois de l'opération ; ils ne sont pas ajoutés aux décaissements (déjà dans le virement). Vérifié sur deux dossiers réels (hors dépôt) : totaux égaux, au franc, aux écritures de frais et d'agios du comptable.
- Graphiques en SVG sans bibliothèque (hors ligne) : colonnes ≤ 24 px, extrémité arrondie, 2 px de surface entre segments, grille en filet, infobulle par mois, légende toujours présente. Couleurs bleu / orange de la palette de référence, validées (CVD, contraste) en clair et en sombre, en jetons `--serie-1` / `--serie-2`.
- **Concordance des flux (`concordance`)** : pour chaque mois, mouvements banque et compte 52 ; l'écart net du mois est décomposé exactement. Pour chaque pointage, contribution d'un mois = flux banque du mois − flux compta du mois. Elle est classée `global` (pointage `frais_global`), `anterieur` (report `R*`), `decalage` (mois différents) ou `montant`. Les lignes non pointées complètent : `non_compta` côté banque, `suspens` côté compta. Vérifié sur deux dossiers réels : somme des causes égale à l'écart pour les dix mois.
- `soldes_fin_de_mois` (ouverture + mouvements cumulés, reportés sur les mois sans mouvement), `delais` (rapprochements 1 pour 1), `nature` (d'après le libellé, indicative), ancienneté des suspens par tranches, dix opérations les plus importantes.
- **`constats`** : texte d'expert généré à partir des chiffres seulement (aucun constat sans donnée) : charges bancaires, frais comptabilisés en une fois (écart cumulé maximal), décalages de période, opérations non comptabilisées, délais, suspens, statut.
- **Dossier PDF (`dossier.py`)** : charte documents-pro, thème Facil (couleurs, Poppins et Inter embarquées sous licence OFL dans `web/assets/dossier`), mise en page du modèle Studio Facil :
  - couverture (logo du logiciel, surtitre, titre bicolore, blocs entreprise et périmètre, bandeau en dégradé) ;
  - en-tête des pages : icône, titre, rubrique dessinée en fin de page (`onPageEnd`) ;
  - pied : coordonnées saisies de l'entreprise utilisatrice, aucune sinon ; pagination `n / N` par `Canevas` ;
  - **orientation automatique** par section (`PageTemplate` portrait et paysage, `NextPageTemplate`) : paysage pour les flux et les charges au-delà de 6 mois ;
  - chaque figure a son titre numéroté, sa légende (pastille et texte neutre), « Comment lire », sa source et un commentaire ;
  - les glyphes absents des polices (`→`, espace fine insécable) sont remplacés (`_t`).
- `chemin_ressource` cherche aussi à côté du paquet : en exécution depuis les sources, le logo et les polices étaient introuvables.
- Mesuré et écarté (1.2.5) : reconnaître les pages « état » par une lecture rapide à 100 dpi est exact (30/30) mais coûte 60 % d'une lecture complète ; le total serait plus lent.

## 6. Tâche d'analyse et concurrence

`POST /api/analyser` démarre `analyser_fond` dans un thread *daemon*. Un verrou empêche deux analyses simultanées. L'état (`en_cours`, `message`, `avance`, `total`, `erreur`, `resultat`) est exposé par `GET /api/tache` et sondé par l'interface toutes les 1,2 s. Un fichier en erreur n'interrompt pas les autres ; il remonte dans `resultat.erreurs`. Les documents non appariés remontent dans `resultat.orphelins`.

## 7. API REST

Base : `http://127.0.0.1:<port>`. Documentation interactive : `/api/docs` (Swagger). Corps en JSON, sauf mention contraire.

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/version` | Version et identité de l'éditeur (sert aussi de signe de vie) |
| POST | `/api/au-revoir` | Envoyé par la fenêtre à sa fermeture (`pagehide`, `sendBeacon`) : le lanceur s'arrête `FERMETURE_GRACE` (20 s) plus tard, sauf si une requête arrive (rechargement). Une requête refusée (403, page étrangère) ne compte ni comme signe de vie ni comme adieu |
| GET | `/api/etat` | Tableau de bord : dossiers, fichiers à traiter et documents reconnus, brouillons, nombre de validés, entreprise, tâche |
| POST | `/api/analyser` | Lance l'analyse en tâche de fond |
| GET | `/api/tache` | Progression et résultat de l'analyse |
| POST | `/api/depot` | *multipart* : `cote` (banque/compta) + `fichiers[]` → copie dans le dossier correspondant |
| DELETE | `/api/fichiers?chemin=` | Supprime un fichier (chemin contrôlé dans l'espace) |
| GET | `/api/sessions/{sid}` | Vue complète : session, état, contrôles, écritures, explication, entreprise, dossier |
| DELETE | `/api/sessions/{sid}` | Supprime un **brouillon** (sans effet sur un validé) |
| POST | `/api/sessions/{sid}/pointer` | `{banque: [ids], compta: [ids], frais?}` → pointage manuel (400 si ligne déjà pointée ou côté vide). `frais: true` et montants différents : mode `frais`, la différence devient une écriture de frais bancaires (`ecarts_frais`) ; le pointage reste manuel (`est_manuel`) et survit à la relance |
| DELETE | `/api/sessions/{sid}/pointages/{pid}` | Dépointage d'un ensemble, désigné par son identifiant ou son **code de lettrage** ; 404 s'il n'existe pas |
| PUT | `/api/sessions/{sid}/lignes/{lid}` | Correction d'une ligne lue (`date`, `date_valeur`, `libelle`, `piece`, `reference`, `debit`, `credit`) ; `{}` la confirme (`verifiee`). Montant ou date changés : lettrage défait puis pointage relancé. 400 si valeur illisible ou débit et crédit à la fois |
| POST | `/api/sessions/{sid}/lignes` | `{cote, date, debit|credit, …}` → ligne ajoutée à la main (`MB1`, `MC1`…), pointage relancé |
| DELETE | `/api/sessions/{sid}/lignes/{lid}` | Suppression d'une ligne lue par erreur ; valeurs tracées dans le journal |
| POST | `/api/sessions/{sid}/lignes/confirmer` | `{ids}` → confirmation en lot (`confirmer_lignes`, une trace « lignes confirmées ») |
| POST | `/api/sessions/{sid}/exemplaire` | `{cote, index}` → rapprocher une autre version du document (`changer_exemplaire`) : lignes, soldes (recalculés par `reparer_par_solde` s'ils ne sont pas imprimés) et totaux de cette version ; pointages et classements de ce côté refaits ; trace « exemplaire changé » |
| GET | `/api/nouveautes` | Nouveautés de la version installée (`nouveautes.py`) et si elles ont été vues ; `POST /api/nouveautes/vues` les marque vues |
| PUT | `/api/sessions/{sid}/soldes` | `{cote, solde_ouverture?, solde_cloture?}` → soldes mal lus |
| GET | `/api/sessions/{sid}/page?cote=&page=` | Image PNG (110 dpi) de la page de la pièce, tournée comme à la lecture (`Releve.rotations`). Seules les pièces du rapprochement sont servies, retrouvées par leur nom dans l'espace si elles ont été rangées ; 404 sinon |
| POST | `/api/sessions/{sid}/classer` | `{ligne | lignes, categorie?, compte?, libelle?, action?, memoriser?}` |
| POST | `/api/sessions/{sid}/relancer` | Relance du pointage automatique (manuels conservés) |
| POST | `/api/sessions/{sid}/compte` | Mise à jour du compte (intitulé, banque, compte comptable, journal, devise, n° bancaire) |
| POST | `/api/sessions/{sid}/precedent` | `{fin, solde_banque, solde_compta}` → active C1/C2, mémorisé par compte |
| POST | `/api/sessions/{sid}/note` | Commentaire |
| GET | `/api/sessions/{sid}/apercu.pdf` | Aperçu PDF (fichier temporaire) |
| POST | `/api/sessions/{sid}/valider` | `{utilisateur?}` → livrables, archivage, `audit.json`, report ; 400 si déjà validé |
| POST | `/api/analyser/annuler` | Annule l'analyse en cours : arrêt entre deux pages (`AnalyseAnnulee` levée par le suivi de progression), rien n'est mis en cache. `DELETE /api/fichiers` pendant une analyse l'annule et attend son arrêt (90 s au plus) avant de retirer le fichier ; un fichier retiré avant son tour est ignoré |
| GET | `/api/historique` | Rapprochements validés et leurs livrables |
| GET | `/api/analyse?comptes=&du=&au=&brouillons=` | Tableau de bord (`analyse.analyser`) sur les rapprochements dont la période croise l'intervalle, des comptes choisis ; brouillons inclus par défaut. 400 si date invalide |
| GET | `/api/analyse/dossier.pdf` · `dossier.xlsx` | Dossier annuel (mêmes paramètres) : PDF à remettre (`dossier_pdf`), Excel avec feuille « Données » en tableau Excel nommé `Operations` (`dossier_excel`) ; fichier temporaire supprimé après envoi |
| GET | `/api/rapprochements` | Sélecteur de l'en-tête : brouillons (avec `statut_ecart`, `ecart`, `a_traiter`, `devise`, calculés par `etat`) puis les 8 derniers validés |
| GET | `/api/telecharger?chemin=` | Téléchargement d'un fichier de l'espace |
| POST | `/api/ouvrir` | `{chemin}` (défaut : racine de l'espace) → ouvre un dossier ou un fichier dans l'Explorateur, ramené au premier plan (`systeme.py`) |
| POST | `/api/ouvrir-lien` | `{url}` → ouvre un lien externe (`https`, `http`, `mailto` uniquement ; 400 sinon) dans le navigateur par défaut |
| GET / PUT | `/api/entreprise` | Identité de l'entreprise |
| GET / POST | `/api/entreprise/logo` | Lecture / dépôt du logo (PNG, JPG) |
| GET / PUT | `/api/parametres` | Tolérances et règles (`regles: []` rétablit les règles par défaut) |
| GET / PUT | `/api/comptes` | Référentiel des comptes |
| DELETE | `/api/comptes/{cid}` | Suppression d'un compte |
| GET | `/api/suggestions` | Autocomplétion : comptes, catégories, libellés, journaux, banques |
| GET | `/api/mise-a-jour` | Vérification de la dernière release |
| POST | `/api/mise-a-jour/installer` | Téléchargement et lancement silencieux de l'installateur (Windows) |
| GET | `/`, `/aide/…`, `/*` | Interface, aide intégrée (`mkdocs-aide.yml` : accueil avec vidéo et PDF, guide utilisateur, documentation technique ; si présente), fichiers statiques |

## 8. Sécurité

### 8.1 Mesures en place

| Menace | Mesure | Code |
|---|---|---|
| Exposition réseau | Écoute sur **127.0.0.1** uniquement, jamais `0.0.0.0` | `launcher.main` (`host="127.0.0.1"`) |
| **DNS rebinding** : une page externe fait résoudre son domaine vers 127.0.0.1 pour lire l'API | Middleware `garde_hote` : refus 403 si l'en-tête `Host` n'est pas `127.0.0.1` ou `localhost` | `api.garde_hote` |
| Lecture inter-origines par une page web | Aucun en-tête CORS : le navigateur interdit à une autre origine de **lire** les réponses | FastAPI par défaut |
| Traversée de répertoires | `dans_espace` résout le chemin et exige qu'il soit dans l'espace ; les noms déposés sont réduits à leur nom de base | `api.dans_espace`, `api.depot` |
| Fuite de données | Aucune télémétrie. La seule requête sortante va vers l'API publique des releases, sans identifiant, avec l'en-tête `User-Agent: Facil_Rappro/<version>`. Elle est désactivable (`FACIL_RAPPRO_SANS_MAJ`). | `mises_a_jour.py` |
| Intégrité des pièces | Empreinte SHA-256 de chaque source dans `audit.json` | `importers.empreinte` |
| Injection dans l'interface | Toutes les valeurs affichées passent par `esc()` (échappement HTML) | `web/app.js` |
| Secrets et données dans le dépôt | Garde-données, gitleaks, secret scanning | [CI/CD](06-politique-github-cicd.md) |

### 8.2 Durcissements de la version 1.0 (issus de la revue critique)

| Risque relevé en revue | Correction | Test |
|---|---|---|
| **Requêtes forgées (CSRF)** : une page web pouvait envoyer un dépôt ou relancer une analyse | Toute requête d'écriture dont l'en-tête `Origin` (ou `Referer`) n'est pas `127.0.0.1`/`localhost` est refusée (403) | `test_validation_verrouille_et_csrf` |
| **Verrouillage côté serveur** : un rapprochement validé restait modifiable via l'API | `pointer`, `classer`, `relancer`, `compte`, `precedent`, `note` renvoient **409** sur une session `valide` ; `valider` exige `forcer: true` si un contrôle est en erreur | `test_validation_refusee_si_anomalie_non_confirmee` |
| **Mise à jour non vérifiée** | L'installateur n'est lancé que si son SHA-256 figure dans `SHA256SUMS.txt` publié avec la release | `mises_a_jour.telecharger_et_installer` |
| **Suppression trop large** | `DELETE /api/fichiers` est limité à `1_A_TRAITER` | `test_validation_verrouille_et_csrf` |

!!! warning "Risque résiduel"
    L'installateur et l'exécutable ne sont pas encore signés (Authenticode) : Windows SmartScreen affiche un avertissement au premier lancement. La signature nécessite un certificat de l'éditeur (jalon v1.1).

## 9. Interface (web/)

- **Routage** par `#hash` : `#accueil`, `#rapprochement/<id>`, `#historique`, `#parametres`, `#aide`.
- **État** global `S` : vue courante, onglet, sélections, filtres, suggestions.
- **Automatismes** :
    - surveillance des dossiers toutes les 5 s sur le tableau de bord, avec lancement de l'analyse si un fichier n'a pas été lu ;
    - signe de vie `GET /api/version` toutes les 20 s ; adieu `POST /api/au-revoir` à la fermeture. Le lanceur ne s'arrête plus sur le silence (Windows et Edge endorment les minuteries d'une fenêtre inactive : l'arrêt après 90 s laissait une fenêtre sans serveur, pages blanches), sauf après 12 h (`INACTIVITE_MAX`, fenêtre disparue sans adieu) ;
    - connexion perdue (`fetch` en échec) : bandeau `#connexion` avec « Réessayer », jamais de page blanche (`route()` affiche une carte d'erreur si une vue échoue) ; bouton « ↻ Actualiser » ; vérification au retour au premier plan (`visibilitychange`) ;
    - confirmations par `confirmer()` (boîte à la charte, bouton rouge et focus sur Annuler pour une action destructrice), plus aucun `confirm()` du navigateur ;
    - aperçu PDF dans une modale (`iframe`, lecteur PDF intégré d'Edge), fichier temporaire supprimé après envoi (`BackgroundTask`) ;
    - vérification de mise à jour 3 s après le démarrage.
- **Onglets du rapprochement** : Synthèse, Écarts à traiter, Pointage, Écritures à passer, Données lues, Journal.
- **Autocomplétion** : éléments `<datalist>` alimentés par `/api/suggestions`.
- **Accessibilité** : `role="tablist"` et `role="tab"`, modale `aria-modal`, zone `aria-live` pour les notifications, thème clair ou sombre.
- **Liens externes** : tout lien hors de l'origine locale (y compris dans l'aide, chargée dans un `iframe`) passe par `/api/ouvrir-lien` et s'ouvre dans le navigateur par défaut. En 1.0.0, le lien « Télécharger » de l'aide s'ouvrait dans la fenêtre de l'application : GitHub refuse d'être affiché dans un cadre, et la fenêtre n'a pas de bouton « Retour ». Les PDF de l'aide s'ouvrent dans une nouvelle fenêtre.
- **Aide intégrée** : site réduit construit par `mkdocs build --strict -f mkdocs-aide.yml` (dossier `aide/`, embarqué par PyInstaller). Les documents projet en sont exclus ; les liens qui y mènent sont réécrits vers le site public par `docs/overrides/hooks_aide.py`.
- **Mode démonstration** : si `window.FACIL_DEMO` existe, chargé par `demo.js` et généré par `scripts/construire_site.py`, l'appel `api()` est servi par un jeu de réponses précalculé par le vrai moteur sur les fixtures fictives.

## 10. Extension MCP (v2)

`mcp_serveur.py` expose le cœur à Claude par le protocole MCP (stdio). **Le modèle supervise sans jamais lire les données** : chaque outil exécute le traitement en local et ne renvoie que des compteurs, des codes de contrôle et des statuts.

| Outil | Retour (agrégé) |
|---|---|
| `rappro_initialiser` | Espace créé, liste des dossiers, racine, version, consigne de dépôt |
| `rappro_statut` | Nombres de fichiers en attente (banque, compta), de brouillons, de validés |
| `rappro_lancer` | Fichiers lus, fichiers en erreur, documents sans contrepartie, puis pour chaque rapprochement : statut d'équilibre, nombres de lignes, correspondances, taux de pointage, non rapprochées, écritures proposées, `{code: statut}` des contrôles, listes `anomalies` et `a_verifier` |
| `rappro_verifier(session)` | Le même résumé pour une session |
| `rappro_ouvrir_interface` | Lance l'interface locale, où la revue et la validation restent humaines |
| `rappro_aide(document)` | Ouvre sur le poste le guide utilisateur (`guide`) ou la fiche produit (`fiche`) livrés en PDF ; renvoie seulement le nom du fichier |

L'invite `rapprochement` porte des **règles de supervision**. Le modèle suit la séquence initialiser → statut → lancer → vérifier. Il explique les codes en anomalie et renvoie vers l'interface. Il ne propose jamais de valider un rapprochement en anomalie et ne demande jamais à voir les données.

`tests/test_mcp.py` vérifie, sur le jeu fictif, qu'aucun libellé, tiers, n° de compte ni montant n'apparaît dans les réponses sérialisées.

!!! note "Limites du prototype v2"
    - `rappro_lancer` crée une nouvelle session à chaque appel, sans la déduplication par empreintes que fait l'API.
    - `rappro_ouvrir_interface` annonce le port 8765, même si le lanceur a dû en choisir un autre.
    - `racine` (chemin local de l'espace) est renvoyé au modèle. C'est un chemin, pas une donnée comptable, mais il peut contenir le nom d'utilisateur Windows.

    Voir le [plan d'implémentation § 7](08-plan-implementation.md#7-v2-extension-claude-mcpb-perimetre-dimplementation).

## 11. Tests

| Fichier | Portée |
|---|---|
| `tests/test_moteur.py` | Lecture des montants et des dates, affichage, import CSV/Excel/PDF texte (identique au CSV), rapprochement complet, contrôles, pointage et dépointage manuels, reclassement conservé, sérialisation aller-retour, report des suspens, OCR d'un relevé scanné fictif |
| `tests/test_api.py` | Espace créé automatiquement, parcours complet par l'API, report vers la période suivante, sécurité (hôte, chemins), interface servie |
| `tests/test_mcp.py` | Outils MCP : résultat attendu et **absence de fuite** |
| `tests/test_version_et_journal.py` | Cache d'une autre version ignoré, migration d'une base sans version, brouillon non modifié refait, brouillon modifié conservé, journal détaillé (documents, rapprochement), bridage sans effet hors Windows |
| `tests/test_annulation.py` | Annuler une analyse (arrêt à la page suivante, rien en cache, relance possible), retirer le fichier en cours de lecture, fichier retiré avant son tour ignoré |
| `tests/test_performance_lecture.py` | Une passe OCR par page couchée quand le sens est connu, une seule par page droite, pages à ignorer malgré l'OCR, PDF refermé et journal des durées, retrait d'un fichier verrouillé (409) |
| `tests/test_robustesse.py` | Défauts relevés sur un cas réel, reproduits sur données fictives : date « 07109/2026 », en-tête « Gredit », pied de page, page sans en-tête, montants illisibles consécutifs, suspens d'ouverture (saisi, absent, détaillé, centimes), commission jumelle, paiement débité frais compris |
| `tests/test_donnees_reelles.py` | Pièces réelles (`datas/`, non versionné), un cas par `datas/attendu_*.json` : nombres de lignes, soldes d'ouverture et de clôture, correspondances, écritures, solde rapproché et écart résiduel identiques au rapprochement du comptable, C3/C4/C3b/C4b/C5 conformes. Ignoré en CI. |
| `tests/e2e/test_parcours_ui.py` | Playwright : lance l'application réelle (ou une version installée via `FACIL_RAPPRO_URL`) et parcourt l'interface |
| `tests/test_formats.py` | MT940 (deux pages fusionnées, plusieurs relevés, annulations, `.txt`), CAMT.053 (v2 et v8, IBAN, écriture en attente écartée, annulation), refus des XML à DOCTYPE et des XML non CAMT, rapprochement complet équilibré à partir du MT940 et du CAMT, devises et décimales, synonymes de colonnes (français et anglais) |
| `tests/fixtures/generer.py` | Génère le jeu **fictif** : CSV, XLSX, PDF texte, PDF scanné, MT940 (`.sta`) et CAMT.053 (`.xml`), avec correspondances, remise n↔1, frais, agios, chèque en suspens et virement non identifié |

## 12. Étendre l'application

### 12.1 Extensions réalisées en version 1.1

| Extension | Implémentation | Tests |
|---|---|---|
| Formats SWIFT **MT940** et ISO 20022 **CAMT.053 / CAMT.052** | `importers/mt940.py`, `importers/camt.py`, branchés dans `importers.lire_fichier` ; extensions `.sta`, `.mt940`, `.940`, `.xml` ajoutées à `EXTENSIONS` (voir § 4) | `tests/test_formats.py` |
| **Devises** : XAF, XOF, EUR, USD, GBP, CHF, CAD, MAD, NGN, GHS, KES, ZAR, CNY, JPY, TND, DZD, EGP, XPF, KMF, RWF, BIF, DJF, MGA, MUR, UGX, TZS, KWD | `disposition.DEVISES` (reconnaissance dans l'en-tête), `moteur.DECIMALES` (0 décimale pour XAF, XOF, JPY… ; 3 pour TND, KWD, BHD…), `texte.fmt_montant` accepte 0, 2 ou 3 décimales | `test_devises` |
| **Intitulés de colonnes** anglais et variantes françaises (*Value date*, *Transaction/Booking date*, *Narrative*, *Particulars*, *Withdrawals*, *Deposits*, *Running balance*, *Montant débit/crédit*, *Solde progressif*, *Cheque No*…) | `importers/disposition.COLONNES` | `test_synonymes_de_colonnes`, `test_tableau_en_anglais` |

### 12.2 Points d'extension

| Besoin | Où intervenir |
|---|---|
| Nouvel intitulé de colonne | `importers/disposition.COLONNES` (motif sur le texte compacté : minuscules, sans accents ni espaces) |
| Nouvelle devise | `disposition.DEVISES` (lecture), `moteur.DECIMALES` (affichage, 2 par défaut) |
| Nouveau format (CFONB 120, BAI2, camt.054…) | Nouveau module dans `importers/` qui produit des `Releve` côté banque, branché dans `importers.lire_fichier` et `EXTENSIONS` ; s'inspirer de `mt940.py` |
| Nouvelle règle de classement par défaut | `moteur.REGLES_DEFAUT` (l'ordre compte) |
| Nouveau contrôle | `moteur.controles`, puis [spécifications § 8](05-specifications-workflows.md), guide utilisateur et règles de supervision MCP |
| Nouvel onglet Excel | `rapports.excel` |
