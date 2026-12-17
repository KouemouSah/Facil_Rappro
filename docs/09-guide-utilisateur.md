# Guide utilisateur

<span class="statut statut--valide">validé</span> · version 1.1.1 · novembre 2026 · ce guide est aussi l'**aide intégrée** à l'application (menu **Aide**)

Easy Rappro fait votre rapprochement bancaire en trois actions : **déposer**, **vérifier**, **valider**. Tout se passe sur votre ordinateur : vos relevés et votre comptabilité ne sont jamais envoyés sur Internet.

!!! tip "Essayer sans rien installer"
    La <a href="../demo/index.html">démonstration en ligne</a> présente l'interface réelle sur des données fictives.

## 1. Installation

1. Téléchargez `Facil_Rappro_Setup_X.Y.Z.exe` depuis la [page des versions](https://github.com/KouemouSah/Facil_Rappro/releases/latest), ou demandez-le à votre service informatique.
2. Double-cliquez sur le fichier. Si Windows affiche « Windows a protégé votre ordinateur », cliquez sur **Informations complémentaires**, puis **Exécuter quand même**. Faites-le uniquement si le fichier provient de la page officielle ou de votre service informatique.
3. Suivez l'assistant (en français). **Aucun droit d'administrateur n'est nécessaire.** Cochez « Créer un raccourci sur le Bureau » si vous le souhaitez.
4. À la fin, laissez cochée la case **Lancer Easy Rappro**.

L'installation crée :

- le groupe **Easy Rappro** dans le menu Démarrer : l'application, le **dossier de travail**, le **guide utilisateur (PDF)** et la **fiche produit (PDF)** ; un raccourci sur le Bureau si vous l'avez demandé ;
- l'espace de travail `Documents\Facil_Rappro`.

## 2. Premier lancement

L'application s'ouvre dans sa propre fenêtre, sans barre d'adresse. C'est une page locale affichée par Microsoft Edge. Vous arrivez sur le **tableau de bord**.

!!! tip "Le menu Aide"
    Il présente une **vidéo d'une minute** (déposer, vérifier, valider), les accès rapides, ce guide, la documentation technique, et le guide et la fiche produit en **PDF**. Les liens vers Internet (démonstration, téléchargement) s'ouvrent dans votre navigateur.

![Tableau de bord : zones de dépôt des relevés bancaires et des extraits comptables, bouton « Lancer le rapprochement »](assets/captures/accueil.png)

| Zone de l'écran | Rôle |
|---|---|
| Barre de gauche | Tableau de bord, Rapprochement, Historique, Paramètres, Aide ; bascule de thème clair ou sombre ; logo de l'éditeur et version |
| Pastille « Traitement 100 % local » | Rappel : aucune donnée ne quitte l'ordinateur |
| Bandeau du haut | L'identité de **votre** entreprise, ou un bouton pour la renseigner ; un bandeau de mise à jour si une nouvelle version existe |
| Deux zones de dépôt | **Relevés bancaires** et **Extraits comptables** |
| Rapprochements en cours | Les brouillons à vérifier |

Votre espace de travail contient :

```text
Documents\Facil_Rappro\
├── 1_A_TRAITER\RELEVES_BANQUE         ← les relevés de la banque
├── 1_A_TRAITER\EXTRAITS_COMPTABLES    ← le grand livre du compte banque
├── 2_TRAITES                          ← les rapprochements validés, rangés par compte et par période
└── 3_PARAMETRES                       ← votre logo, la base locale
```

**Fermer l'application** : fermez simplement la fenêtre. Le programme s'arrête de lui-même environ une minute et demie plus tard.

## 3. Personnaliser l'identité de votre entreprise (une seule fois)

Menu **Paramètres → Identité de l'entreprise**.

![Paramètres : identité de l'entreprise, comptes bancaires, règles de classement, tolérances](assets/captures/parametres.png)

1. Renseignez la raison sociale, l'adresse, la ville, le pays, le téléphone, l'e-mail et l'identifiant fiscal ou RCCM.
2. Indiquez dans **Préparé par (par défaut)** votre nom et votre fonction : il sera repris comme valideur.
3. Choisissez la **couleur des rapports**, qui sert pour les en-têtes de tableaux.
4. **Logo** : cliquez sur **Choisir…** et sélectionnez un PNG ou un JPG.
5. Cliquez sur **Enregistrer**.

Ces informations figurent en tête de tous vos PDF et classeurs Excel. La mention de l'éditeur FACIL reste en pied de page.

## 4. Déposer les fichiers

Vous avez deux façons de faire, au choix :

- **glisser-déposer** les fichiers sur la bonne zone du tableau de bord, ou utiliser **＋ Ajouter** ;
- **copier** les fichiers dans les dossiers : **Ouvrir le dossier** les ouvre dans l'Explorateur.

| À déposer | Dans | Formats |
|---|---|---|
| Le **relevé bancaire** de la période | Relevés bancaires | PDF (même scanné), CSV, Excel `.xlsx`, OFX, SWIFT MT940 (`.sta`, `.mt940`, `.940`), ISO 20022 CAMT.053 (`.xml`) |
| L'**extrait du grand livre** du compte banque (compte 521…), pour la **même période** | Extraits comptables | PDF (même scanné), CSV, Excel `.xlsx` |

!!! tip "Bonnes pratiques"
    - Un PDF qui contient **à la fois** le relevé et le grand livre est accepté : chaque page est reconnue. Déposez-le dans l'une ou l'autre zone.
    - **Un fichier par compte bancaire.** Un PDF regroupant plusieurs comptes serait archivé en entier avec le premier compte validé.
    - Préférez les relevés **téléchargés** (MT940, CAMT.053, OFX, CSV, PDF natif) aux scans quand la banque les propose : la lecture est alors exacte. Les formats MT940 et CAMT.053, proposés par la plupart des banques en ligne et des banques d'entreprise, sont les plus sûrs : soldes, sens et dates y sont structurés.
    - Les en-têtes de colonnes en anglais (*Value date*, *Narrative*, *Withdrawals*, *Deposits*, *Balance*…) sont reconnus, tout comme les principales devises (XAF, XOF, EUR, USD, GBP, CHF, CAD, MAD, NGN, GHS, KES, ZAR, CNY, JPY…).
    - Pour un scan : 200 DPI minimum, page entière, sans annotation manuscrite sur les montants.
    - Un fichier Excel ancien (`.xls`) doit être réenregistré en `.xlsx`.

Sous chaque fichier, l'application indique ce qu'elle a reconnu : type, n° de compte, période, nombre de lignes, et « OCR » s'il s'agit d'un scan.

## 5. L'analyse automatique

Dès qu'un fichier nouveau est présent, **l'analyse démarre seule**. Une barre de progression indique la page lue. Vous pouvez aussi cliquer sur **▶ Lancer le rapprochement**.

**Annuler ou changer de fichier pendant l'analyse.**

- **✕ Annuler l'analyse**, sous la barre de progression, arrête la lecture à la fin de la page en cours (quelques secondes pour un scan). Rien n'est enregistré pour le fichier interrompu ; l'analyse ne repart pas seule : relancez-la quand vos fichiers sont prêts.
- **✕ à côté d'un fichier** pendant l'analyse : Easy Rappro arrête d'abord l'analyse, puis retire le fichier. Les autres fichiers non lus, et tout nouveau fichier déposé, sont ensuite analysés automatiquement. C'est la façon de **remplacer un fichier** : retirez-le, puis déposez le bon.

L'application :

1. lit chaque fichier, par OCR local pour les scans ;
2. vérifie chaque ligne grâce au **solde courant** et corrige les erreurs de lecture qu'il permet de détecter ;
3. associe chaque relevé au grand livre du même compte et de la même période ;
4. pointe les opérations, classe les écarts, calcule l'état et exécute les contrôles.

Comptez de quelques secondes (CSV, Excel, PDF natif) à environ une minute pour un document scanné de plusieurs pages. Un fichier déjà lu ne l'est plus jamais : il est reconnu par son empreinte.

S'il n'y a qu'un rapprochement, son écran s'ouvre directement. Sinon, ouvrez-le depuis **Rapprochements en cours**.

!!! warning "Messages possibles"
    - « *… relevé sans extrait comptable correspondant* » : déposez le grand livre de la même période, ou vérifiez qu'il s'agit du même compte.
    - « *Aucun tableau reconnu* » : le fichier ne contient pas de tableau d'opérations lisible (voir § 13).

!!! tip "Passer d'un rapprochement à l'autre"
    Depuis n'importe quelle page, le bouton **⇄ Rapprochements** (en haut à droite) liste les rapprochements en cours, avec leur état (équilibré, arrondi, écart, nombre d'opérations à traiter), puis les derniers validés. Un clic ouvre le dossier. Au-delà de cinq dossiers, une zone permet de filtrer par compte ou période. Dans un rapprochement, les flèches **◀ ▶** passent au précédent ou au suivant parmi les rapprochements en cours, sans repasser par le tableau de bord.

## 6. Lire la synthèse

L'en-tête du rapprochement affiche quatre indicateurs : **Solde banque**, **Solde comptable**, **Pointage** (nombre de correspondances et d'opérations non rapprochées) et **Écart final**, avec son statut.

| Statut | Signification |
|---|---|
| ✓ **Équilibré** | Le solde comptable rapproché est égal au solde bancaire rapproché. |
| ≈ **Équilibré à l'arrondi près** | L'écart est inférieur à la tolérance (1 par défaut). L'explication précise s'il existait déjà à l'ouverture, ce qui arrive avec un grand livre tenu avec des centimes dans une devise qui n'en a pas. |
| ! **Écart à justifier** | Il reste des opérations à traiter ou à pointer. |

![Onglet Synthèse : état de rapprochement en deux colonnes, analyse de l'expert, contrôles](assets/captures/synthese.png)

L'onglet **Synthèse** présente :

- **l'état de rapprochement** en deux colonnes :
    - à gauche, la **comptabilité** : son solde, les opérations bancaires pas encore comptabilisées, le solde rapproché ;
    - à droite, la **banque** : son solde, les écritures pas encore passées à la banque, le solde rapproché ;
- **l'analyse de l'expert** : un texte qui résume le résultat, chiffres à l'appui ;
- **les contrôles** : ✓ conforme, ! à vérifier, ✕ anomalie, i information.

| Contrôle | Ce qu'il vérifie |
|---|---|
| C1 / C2 | Le solde d'ouverture est égal au solde du rapprochement précédent (banque / comptabilité) |
| C3 / C4 | Ouverture + mouvements = clôture, sur le relevé et sur le grand livre ; totaux imprimés ; qualité de lecture |
| C5 | Le relevé et le grand livre concernent bien le même compte |
| C6 | Les périodes coïncident ; opérations datées hors période |
| C7 | Doublons probables |
| C8 | Équilibre final |
| C9 | Suspens de plus de 60 jours |
| C10 | Opérations imputées en compte d'attente 4711 |
| C11 | Opération bancaire de même montant qu'une écriture non pointée : à pointer à la main pour éviter de la comptabiliser deux fois |

Le détail de chaque contrôle est donné dans les [spécifications § 8](05-specifications-workflows.md#8-controles-c1-a-c11-tels-que-codes).

## 7. Saisir le rapprochement précédent (premier rapprochement d'un compte)

La première fois qu'un compte est rapproché dans Easy Rappro, l'application ne connaît pas votre dernier état validé. Le contrôle C1 l'indique (« i »).

1. Dans la **Synthèse**, ouvrez **Rapprochement précédent**.
2. Saisissez la date d'**arrêté** (par exemple le 31/08), le **solde du relevé bancaire** et le **solde comptable** de votre dernier état validé, tels qu'ils figurent en haut de l'état.
3. Cliquez sur **Enregistrer**. Les contrôles C1 et C2 comparent alors les soldes d'ouverture. Un écart de centimes seulement (grand livre tenu avec des décimales dans une devise qui n'en a pas) est accepté.

**Les suspens de cet état sont repris automatiquement.** La différence entre les deux soldes saisis est le total des suspens de votre dernier état (par exemple un paiement de 275 000 comptabilisé mais pas encore débité par la banque). Easy Rappro la reporte en une ligne « Suspens du rapprochement précédent ». Cette ligne se pointe sur l'opération bancaire qui la dénoue, à n'importe quelle date de la période. Si elle reste non pointée, détaillez-la par un pointage manuel.

**Ensuite, plus rien à saisir.** Chaque rapprochement validé transmet au suivant ses soldes et ses suspens.

Le bloc **Compte rapproché** permet de compléter l'intitulé, la banque, le compte comptable, le **journal de banque** (repris dans les écritures) et la devise. Ces informations sont mémorisées.

## 8. Traiter les écarts

Onglet **Écarts à traiter**. Il se lit de haut en bas.

**1. D'où vient l'écart ?** Pointer deux lignes ne change pas l'écart : les opérations non rapprochées y sont déjà comptées, de part et d'autre. Une fois le relevé et le grand livre bien lus, l'écart final se décompose **exactement** en quatre parts au plus, chacune avec son explication et un bouton **Voir** :

| Part | Ce que cela veut dire | Que faire |
|---|---|---|
| Écart déjà présent à l'ouverture | Les suspens du rapprochement précédent | Saisir le rapprochement précédent (§ 7) |
| Ensembles rapprochés avec une différence | Des montants inégaux ont été pointés ensemble | Les dépointer, ou pointer « avec frais » |
| Le relevé bancaire lu ne boucle pas | Ouverture + opérations lues ≠ clôture : une ligne manque ou est mal lue. Les indices du comptable sont donnés (montant égal à une ligne, au double d'une ligne, écart divisible par 9) | Vérifier dans **Données lues** avec l'image de la page |
| L'extrait comptable lu ne boucle pas | Même chose côté comptabilité | Idem |

La somme des parts est l'écart final, au centime.

**2. Points à vérifier avant de valider.** Ils ne changent pas l'écart, mais fausseraient les écritures proposées. **Voir les lignes** ouvre le Pointage limité aux seules lignes concernées (bouton **Tout afficher** pour revenir à la liste complète) :

- **Même opération ?** Une opération bancaire et une écriture comptable de montants voisins (3 % au plus), à quelques jours d'intervalle. Par exemple, un virement de 2 000 000 débité 2 012 500 : les 12 500 sont des frais retenus par la banque. **Pointer avec frais** rapproche les deux lignes et propose d'enregistrer la différence en frais bancaires (6318).
- **Écriture globale de frais reconnue.** Beaucoup de comptables passent une seule écriture pour tous les frais de la période (« AGIOS + FRAIS »). Si son montant est **exactement** égal au total des frais de la période, Easy Rappro la pointe avec eux. Ce total comprend les lignes de frais et d'agios, et les frais retenus dans des virements (par exemple un virement de 2 000 000 débité 2 012 500). Aucun frais n'est alors proposé en écriture une seconde fois. L'ensemble porte le type « frais global » ; dépointez-le si ce n'est pas le cas.
- **Frais déjà comptabilisés ?** S'il n'y a pas d'égalité exacte mais qu'une écriture de frais du même ordre existe, Easy Rappro ne décide pas à votre place : il vous signale le risque de double comptabilisation. Pointez-la avec les frais qu'elle regroupe (Pointage, sélection multiple).
- **Opérations non identifiées** : elles iraient au compte d'attente 4711.

**3. Opérations non rapprochées**, regroupées par ce qu'il faut en faire, avec leur total :

- **Opérations bancaires à enregistrer en comptabilité**, sous-totalisées par catégorie (frais, agios, à identifier…) ;
- **Écritures comptables pas encore passées à la banque** (suspens normaux de fin de période) ;
- **Opérations bancaires mises en attente ou ignorées**.

**Liste simple** affiche toutes les opérations dans un seul tableau trié par date, avec une colonne Côté ; **Grouper** revient aux groupes. Les filtres (Banque / Comptabilité, traitement) et la zone de recherche (libellé, montant, date) réduisent la liste. Chaque opération non rapprochée reçoit une **proposition** :

![Onglet Écarts à traiter : catégorie, compte et traitement proposés, modifiables ligne à ligne ou par lot](assets/captures/ecarts.png)

| Cas | Proposition par défaut |
|---|---|
| Agios, intérêts débiteurs prélevés par la banque | compte **6745**, « À comptabiliser » |
| Frais, commissions, tenue de compte, cotisation carte… | compte **6318**, « À comptabiliser » |
| Intérêts créditeurs | compte **7712**, « À comptabiliser » |
| Autre entrée ou sortie à la banque, non identifiée | compte d'attente **4711**, « À comptabiliser » : précisez le compte |
| Même montant qu'une écriture non pointée | « Correspondance probable à vérifier », en suspens : allez la pointer (§ 9) |
| Écriture comptable pas encore passée à la banque (chèque émis, remise) | « Suspens (reporter) » : elle sera reprise au rapprochement suivant |

**Modifier une ligne** : changez la catégorie, le compte (la liste propose les comptes déjà utilisés) ou le traitement. L'enregistrement est immédiat.

**Modifier plusieurs lignes à la fois** :

1. cochez-les (la case d'un groupe coche tout le groupe) ;
2. une barre **Appliquer aux lignes cochées** apparaît : renseignez la catégorie, le compte et/ou le traitement ;
3. cliquez sur **Appliquer**.

Cette barre n'est pas un filtre : elle modifie les lignes cochées. Pour réduire la liste, utilisez les filtres au-dessus.

**Mémoriser comme règle** : cochez cette case avant d'appliquer. Les opérations au libellé semblable seront ensuite classées de la même façon.

| Traitement | Effet |
|---|---|
| **À comptabiliser** | Une écriture est proposée (onglet Écritures à passer) |
| **Suspens (reporter)** | Aucune écriture ; l'opération est reportée sur la période suivante |
| **Ignorer** | Aucune écriture, aucun report. L'opération reste visible dans l'état, « à justifier » |

Vos choix ne sont jamais écrasés par l'automate.

## 9. Pointer manuellement

Onglet **Pointage** : la banque à gauche, la comptabilité à droite. Les filtres permettent d'afficher les lignes non pointées, pointées ou toutes.

![Onglet Pointage : sélection de lignes de chaque côté, total et différence, bouton Pointer](assets/captures/pointage.png)

1. Cliquez sur une ou plusieurs lignes **banque**. Les lignes comptables **de même montant** sont alors encadrées.
2. Cliquez sur une ou plusieurs lignes **comptables**.
3. Vérifiez la barre du bas : les totaux de chaque côté et la **différence**.
4. Cliquez sur **⇄ Pointer**.

**Lettrage.** Chaque ensemble d'écritures rapprochées porte un **code de lettrage** unique (AA, AB, AC…), affiché des deux côtés, dans l'annexe du PDF et dans la feuille « Pointages » du classeur Excel. Le code ne change pas quand vous relancez le pointage, et un code défait n'est jamais réattribué. Cliquez sur un code pour afficher toutes les lignes de son ensemble.

Pour **dérapprocher** un ensemble, cliquez sur **✕** à côté de son code : toutes ses lignes, des deux côtés, sont dépointées (après confirmation) et l'opération est tracée dans le journal d'audit. **↻ Relancer le pointage automatique** refait les pointages automatiques et conserve les vôtres.

**Deux vues.** **Deux colonnes** sert à pointer : la banque à gauche, la comptabilité à droite. **Par ensemble lettré** montre une ligne par ensemble : ses lignes banque en face de ses lignes comptables, la différence éventuelle et le type de pointage (automatique, manuel, avec frais), avec les filtres « Automatiques », « Manuels » et « Avec différence ». Les filtres **Entrées / Sorties** valent pour les deux vues.

**Pointer avec frais.** Si la banque a débité plus que la comptabilité (frais retenus sur un virement), sélectionnez les lignes et cliquez sur **⇄ Pointer avec frais** : la différence est proposée en écriture de frais bancaires et n'apparaît pas dans l'écart.

**Rechercher des écritures.** La zone de recherche, au-dessus des deux listes, filtre la banque et la comptabilité en même temps :

| Vous tapez | Easy Rappro affiche |
|---|---|
| `dupont`, `frais` | les lignes dont le libellé, la pièce ou la référence contient ce texte (accents et majuscules ignorés) |
| `1 250 000`, `1250000`, `12,50` | les lignes de ce montant, quelle que soit la façon de l'écrire |
| `15/10`, `15/10/2026`, `10/2026` | les lignes de ce jour ou de ce mois (date d'opération ou de valeur) |
| `AB` | les lignes de l'ensemble lettré AB |
| `frais 10/2026` | plusieurs critères à la fois : les frais d'octobre |

!!! note "Pointer avec un écart"
    Vous pouvez pointer des lignes de montants différents. L'écart est enregistré et reste visible dans l'écart final : rien n'est masqué.

## 9 bis. Vérifier et corriger les données lues

Onglet **Données lues** : les lignes telles qu'Easy Rappro les a lues dans vos fichiers. Celles en **orange** sont à vérifier : leur **montant** est incertain (montant ou solde corrigé par le solde courant, ligne incertaine).

**Date déduite** (badge bleu) : la date d'opération a été rognée au scan, mais le montant est confirmé par le solde courant. Easy Rappro reprend la date de valeur ou, si le chiffre des unités du jour est lisible, reconstitue la date (« 6/08 » avec une valeur au 25/08 donne le 26/08). Ces lignes ne sont pas « à vérifier » : seule la fenêtre de pointage dépend de la date.

**Vérifier vite.** Au-dessus de chaque document : le nombre de lignes à vérifier et de dates déduites, le filtre **N'afficher que les lignes à vérifier**, et **✓ Confirmer les N lignes à vérifier** pour les confirmer en une fois après les avoir comparées à la pièce. La confirmation est tracée dans le journal d'audit.

**Plusieurs versions du même document.** Si le PDF contient plusieurs versions différentes du grand livre (par exemple avant et après vos écritures de régularisation), Easy Rappro rapproche la plus complète et vous laisse choisir l'autre dans la liste **Version rapprochée**. Les pointages et classements de ce côté sont alors refaits.

- **p.N** affiche la page de la pièce, à l'endroit, avec la ligne concernée : comparez.
- **✓** : la ligne est juste. Elle devient « vérifiée » et ne compte plus dans le contrôle de qualité de lecture (C3c/C4c).
- **✎** : corrigez la date, la date de valeur, le libellé, la pièce, la référence, le débit ou le crédit. Si le montant ou la date change, l'ensemble lettré qui contenait la ligne est défait et le pointage automatique est relancé.
- **✕** : supprimez une ligne lue par erreur (pied de page, ligne d'un état déjà établi).
- **+ Ajouter une ligne** : saisissez une opération que la lecture a manquée.
- **Corriger les soldes** : rectifiez un solde d'ouverture ou de clôture mal lu ; le contrôle « ouverture + mouvements = clôture » est recalculé.

Chaque correction est enregistrée dans le **journal d'audit** du rapprochement, avec la valeur d'avant et la valeur d'après. Un rapprochement validé n'est plus modifiable.

**Détail de la lecture.** Sur le tableau de bord, sous chaque fichier, **Détail de la lecture** indique les pages ignorées et pourquoi, les pages sans opération, les avertissements (période corrigée, fichier déposé du mauvais côté, rangée chiffrée non interprétée) et le nombre de lignes à vérifier.

## 10. Écritures à passer

L'onglet **Écritures à passer** regroupe les opérations « à comptabiliser » en **une écriture par compte**. Chaque écriture est datée de la fin de période et passée au journal de banque.

![Onglet Écritures à passer : débit 6318 et 6745, crédit du compte banque, total équilibré](assets/captures/ecritures.png)

Exemple (données fictives de la démonstration, septembre 2026) :

| Compte | Libellé | Débit | Crédit |
|---|---|---|---|
| 6318 | FRAIS BANCAIRES SEPT. 26 | 39 500 | |
| 52110000 | FRAIS BANCAIRES SEPT. 26 | | 39 500 |
| 6745 | AGIOS SEPT. 26 | 18 750 | |
| 52110000 | AGIOS SEPT. 26 | | 18 750 |
| 52110000 | ENCAISSEMENT À IDENTIFIER SEPT. 26 | 150 000 | |
| 4711 | ENCAISSEMENT À IDENTIFIER SEPT. 26 | | 150 000 |

Le détail des opérations regroupées figure dans la colonne **Détail**. À la validation, ces écritures sont exportées dans un fichier CSV prêt à importer dans votre logiciel comptable.

Les onglets **Données lues** et **Journal** servent au contrôle. *Données lues* montre les lignes telles qu'elles ont été lues ; les lignes corrigées par le solde courant y sont en orange, avec la mention « à vérifier ». *Journal* retrace chaque action, datée.

## 11. Valider

Avant de générer les documents, la fenêtre de validation rappelle ce qui reste à regarder : lignes lues encore « à vérifier », points à vérifier non traités (même opération avec frais, frais déjà comptabilisés, opérations non identifiées). Ces rappels n'empêchent pas de valider.

**Période suivante.** Si le rapprochement de la période suivante du même compte est déjà ouvert quand vous validez celle-ci, il reprend automatiquement les soldes et les suspens validés : le résultat ne dépend pas de l'ordre dans lequel vous travaillez.


Quand l'état vous convient, cliquez sur **✓ Valider et générer**. Vous pouvez d'abord ouvrir **👁 Aperçu PDF**.

![Fenêtre de validation : nom du valideur, commentaire, confirmation en cas d'anomalie](assets/captures/validation.png)

1. Indiquez **Validé par** (nom et fonction) et, si besoin, un **commentaire**.
2. Si un contrôle est en anomalie ou si l'écart n'est pas justifié, cochez **Je valide en connaissance de cause malgré les anomalies**.
3. Cliquez sur **✓ Valider et générer**.

L'application :

- produit l'**état PDF** (à faire signer : Établi par / Vérifié par / Approuvé par), le **classeur Excel** (10 onglets) et le **CSV d'écritures** ;
- ajoute, dans le PDF (pages en paysage) et dans Excel, la **présentation des banques** : l'état en comptes réciproques (« le compte … chez nous » face à « notre compte à la … », avec solde précédent, opérations, solde à rapprocher, régularisations et solde rapproché), puis le **compte général** du compte banque, écritures à passer comprises, avec solde progressif. Le nom de la banque vient du bloc **Compte rapproché** ;
- déplace vos pièces sources dans le dossier du rapprochement ;
- écrit un journal d'audit (`audit.json`) avec l'empreinte de chaque pièce.

Les dossiers « à traiter » ne contiennent plus que ce qui reste à faire.

!!! warning "Une validation est définitive"
    Un rapprochement validé ne peut plus être modifié ni supprimé. Pour corriger, faites la régularisation sur la période suivante.

## 11 bis. Analyse et dossier annuel

Menu **Analyse**. Choisissez une **année** (ou des dates), un ou plusieurs **comptes**, et si les rapprochements en cours (non validés) sont inclus : leurs chiffres sont alors provisoires, et un bandeau le rappelle.

| Élément | Ce qu'il montre |
|---|---|
| **Charges bancaires** | Frais et agios de la période, y compris les frais retenus à l'intérieur d'un virement |
| **Frais et agios par mois** | Où partent les frais bancaires, mois par mois : base d'une négociation avec la banque |
| **Encaissements et décaissements** | Les flux du relevé, mois par mois (entrées au-dessus, sorties en dessous) |
| **Rapprochements** | Chaque période : soldes, écart, taux de pointage, suspens ; **Ouvrir** y mène directement |
| **Suspens ouverts** | Ce qui reste en suspens en fin de période, du plus ancien au plus récent (au-delà de 60 jours : « ancien ») |
| **Constats et recommandations** | Ce qu'un expert-comptable retient des chiffres (charges, comptabilisation des frais, décalages de période, opérations non comptabilisées, délais, suspens) et ce qu'il recommande |
| **Soldes de fin de mois** | Solde bancaire et solde comptable, mois par mois : les deux courbes devraient se superposer |
| **Délais de dénouement** | Jours entre l'écriture comptable et son passage en banque, par sens ; opérations au-delà de 10 jours |
| **Concordance des mouvements** | Mois par mois, entrées et sorties de la banque face à celles de la comptabilité. Un clic sur un mois montre ses causes, dont la somme est exactement l'écart : décalage de période, frais comptabilisés en une écriture globale, différence de montant, opération non comptabilisée, suspens, dénouement d'un suspens antérieur |
| **Tableau croisé** | Lignes et colonnes au choix (mois, compte, catégorie, côté, sens, traitement, statut), somme ou nombre |

**Dossier annuel PDF** : le document à remettre (clôture, commissaire aux comptes), à la charte Facil :

- une **page de garde** avec votre entreprise et le périmètre ;
- la **synthèse** : chiffres clés, constats et recommandations ;
- les sections Rapprochements, Suspens, Flux (concordance et causes des écarts), Charges bancaires, Délais et opérations significatives ;
- une **annexe** de méthode et un glossaire.

Chaque figure porte un titre numéroté, une légende, un « Comment lire », sa source et un commentaire. Les sections qui ont besoin de largeur (plus de six mois de graphiques, tableaux de concordance) passent **automatiquement en paysage**, le texte reste en portrait. Le pied de page reprend **vos coordonnées** si vous les avez saisies dans Paramètres, sinon aucune ; le logo d'Easy Rappro signe le document. **Excel (tableaux croisés)** : les mêmes tableaux, plus une feuille **Données** qui contient toutes les opérations sous forme de tableau Excel ; *Insertion → Tableau croisé dynamique* suffit pour vos propres analyses.

!!! note "Ce que l'analyse couvre, et ce qu'elle ne couvre pas"
    Elle porte sur les **comptes de banque tels que rapprochés**. Ce n'est pas une analyse financière de l'entreprise : ni chiffre d'affaires, ni charges par nature, ni analyse fiable par client ou fournisseur (les libellés bancaires sont souvent tronqués). Une période n'est complète que si tous ses mois ont été rapprochés dans Easy Rappro. Deux rapprochements qui couvrent les mêmes mois d'un même compte ne sont jamais comptés deux fois : le validé est retenu, sinon le plus récent.

## 12. Retrouver vos documents

- Menu **Historique** : tous les rapprochements validés, avec leurs liens **PDF**, **Excel** et **CSV**, et 📂 pour ouvrir le dossier.
- Dans l'Explorateur : `Documents\Facil_Rappro\2_TRAITES\<compte>\<AAAA-MM-JJ>_<AAAA-MM-JJ>\`.

```text
2_TRAITES\Banque_Démo_compte_courant\2026-09-01_2026-09-30\
├── sources\                                           relevé et grand livre d'origine
├── Rapprochement_52110000_20260901-20260930.pdf
├── Rapprochement_52110000_20260901-20260930.xlsx
├── Rapprochement_52110000_20260901-20260930_ecritures_import.csv
└── audit.json
```

## 13. Mises à jour

Après chaque mise à jour, un bandeau **Nouveautés** résume ce qui change pour vous ; il disparaît quand vous l'avez lu.


Au démarrage, si l'ordinateur est connecté, Easy Rappro vérifie s'il existe une nouvelle version. Si c'est le cas, un bandeau **⬆ Version X.Y.Z disponible** apparaît. Cliquez sur **Installer** : l'application se ferme, se met à jour et redémarre. Rien n'est installé sans votre clic.

Vous pouvez aussi vérifier à tout moment : **Paramètres → À propos et mises à jour → Rechercher une mise à jour** (bouton en bas à droite). Ce bloc indique aussi la version et l'éditeur : Studio Facil par Emac SAH, emacsah.com, sah@emacsah.com, +33 6 99 33 12 30. Seule la page publique des versions est consultée : aucune de vos données n'est envoyée.

## 14. Questions fréquentes

??? question "Mes données sont-elles envoyées quelque part ?"
    Non. La lecture, y compris l'OCR, et les calculs se font sur votre ordinateur. Le programme n'écoute que sur l'adresse locale de votre poste. La seule connexion Internet est la vérification des mises à jour, qui ne transmet aucune donnée ; votre service informatique peut la désactiver.

??? question "L'application s'est trompée de pointage. Que faire ?"
    Dans **Pointage**, cliquez sur ✕ à côté du pointage erroné, puis pointez les bonnes lignes. Vos pointages manuels sont conservés si vous relancez le pointage automatique.

??? question "Pourquoi un écart de quelques centimes ?"
    Votre grand livre est probablement tenu avec des centimes alors que la devise (XAF) n'en a pas. Si l'écart existait déjà à l'ouverture, l'explication le précise ; le statut est « équilibré à l'arrondi près ». Vous pouvez le solder par une écriture d'arrondi.

??? question "Comment changer le compte proposé pour les frais ?"
    Pour une fois : modifiez le compte dans **Écarts à traiter**. Pour toujours : cochez **Mémoriser comme règle**, ou modifiez la règle dans **Paramètres → Règles de classement**. **Rétablir les règles par défaut** revient au paramétrage d'origine.

??? question "Je gère plusieurs comptes bancaires."
    Déposez le relevé et le grand livre de chaque compte. L'application forme les paires par n° de compte et par période, et crée un rapprochement par compte. Les comptes sont listés, et modifiables, dans **Paramètres → Comptes bancaires**.

??? question "Que deviennent les chèques non encaissés ?"
    Ce sont des suspens. Ils figurent dans l'état côté banque, puis sont reportés automatiquement sur le rapprochement suivant, où ils seront pointés avec le débit de la banque. Au-delà de 60 jours, le contrôle C9 les signale.

??? question "Puis-je abandonner un rapprochement en cours ?"
    Oui : sur le tableau de bord, cliquez sur ✕ à côté du brouillon. Vos fichiers restent dans les dossiers « à traiter ».

??? question "Puis-je déplacer l'espace de travail (par exemple hors OneDrive) ?"
    Oui, via la variable d'environnement `FACIL_RAPPRO_ESPACE`, à définir par votre service informatique (voir [Configuration § 2](07-configuration-environnement.md#2-variables-denvironnement)).

## 15. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| « Aucun tableau reconnu » sous un fichier | En-tête de colonnes absent ou inhabituel ; image trop floue | Utilisez le relevé téléchargé (PDF natif, CSV) ; rescannez à 200–300 DPI ; vérifiez que l'en-tête comporte au moins une date, un montant (débit/crédit ou montant) et un libellé |
| Lignes en orange « à vérifier », contrôle C3c ou C4c | Montants mal lus, corrigés ou incertains | Comparez avec la pièce dans **Données lues** ; si C3/C4 restent conformes, la correction est confirmée par les soldes |
| C3 ou C4 en anomalie | Une ligne manque ou est mal lue | Vérifiez qu'aucune page ne manque ; rescannez ; préférez un fichier natif |
| C1 / C2 en anomalie | Le solde d'ouverture diffère du précédent | Vérifiez le dernier état et la période du relevé ; corrigez la saisie du rapprochement précédent |
| C6 « Périodes couvertes » | Relevé et grand livre de périodes différentes | Extrayez le grand livre sur la même période que le relevé |
| C7 « Doublons » | Deux opérations identiques le même jour | Si elles sont légitimes (deux frais identiques), ignorez l'alerte ; sinon, il s'agit d'un doublon de saisie |
| C11 en anomalie | Même montant des deux côtés, à des dates trop éloignées | Pointez les deux lignes à la main (§ 9) |
| « Le module OCR n'est pas installé » | Installation incomplète | Réinstallez la dernière version |
| Fichier `.xls` illisible | Ancien format Excel | Ouvrez-le dans Excel et enregistrez-le en `.xlsx` |
| « Ouvrir le dossier » semble sans effet | L'Explorateur s'ouvrait derrière la fenêtre de l'application (version 1.0.0) | Corrigé en 1.1 : la fenêtre est ramenée au premier plan et un message confirme l'ouverture |
| La fenêtre ne s'ouvre pas | Edge absent ou bloqué | L'application s'ouvre alors dans le navigateur par défaut ; sinon ouvrez `http://127.0.0.1:8765/` |
| L'application s'est fermée seule | Fenêtre fermée (le programme s'arrête 20 s après ; un rechargement l'en empêche) | Relancez-la ; vos brouillons sont conservés |
| Page blanche ou bandeau « La connexion avec Easy Rappro est interrompue » | Avant la 1.2.4, le programme s'arrêtait après 90 s d'inactivité de la fenêtre (veille, fenêtre réduite) | Depuis la 1.2.4, il ne s'arrête plus qu'à la fermeture de la fenêtre. Cliquez sur **↻ Réessayer** ; si le programme a été arrêté, fermez la fenêtre et relancez Easy Rappro : vos rapprochements en cours sont conservés |
| Besoin de recharger une page | — | Bouton **↻ Actualiser**, en haut à droite |
| Avertissement SmartScreen à l'installation | Installateur non encore signé | Vérifiez la provenance, puis « Exécuter quand même » ; ou faites installer par votre service informatique |
| Besoin d'un diagnostic | — | Transmettez à l'éditeur le journal `%LOCALAPPDATA%\Facil_Rappro\facil_rappro.log`. Il raconte chaque étape : pages lues ou ignorées et pourquoi, lignes extraites, cohérence des soldes, contrôles, correspondances et statut de l'écart, **sans aucun montant**. Pour un cas difficile, activez **Paramètres → Journal de diagnostic → Diagnostic détaillé** : les montants y sont ajoutés. Désactivez-le ensuite, et relisez le journal avant de l'envoyer. |
| Après une mise à jour, même résultat qu'avant | Les fichiers et brouillons sont relus et refaits automatiquement depuis la 1.2.2 ; un brouillon que vous avez modifié est conservé | Abandonnez ce brouillon (✕ dans « Rapprochements en cours ») puis relancez l'analyse |
| « Lancer le rapprochement » semble ne rien faire | Un seul côté a pu être lu (souvent : la page du relevé est mal scannée). Avant la 1.2.3, seul un message fugace le signalait | Depuis la 1.2.3, un bandeau « Aucun rapprochement possible » dit ce qui a été lu et ce qui manque. Une page scannée à l'envers ou au bord rogné est désormais lue ; sinon, rescannez la page ou déposez l'export de la banque |
| Écart important alors que tout semble pointé | Le relevé ou le grand livre a été mal lu (lignes manquantes, document compté plusieurs fois) | Onglet **Écarts à traiter**, « D'où vient l'écart ? » : la part « … ne boucle pas » chiffre le manque ; vérifiez dans **Données lues** |
| « N exemplaires du même extrait comptable » | Le PDF contient plusieurs impressions du grand livre (avant et après les écritures de régularisation) | Easy Rappro garde la plus complète et écarte les autres ; si les versions diffèrent, vérifiez que c'est la bonne |
| « Rangée chiffrée non interprétée » | Une rangée du tableau porte des montants mais ni date lisible ni solde : elle n'a pas été retenue comme opération | Ouvrez la page (**p.N**) et, si c'est une opération, ajoutez-la dans **Données lues** (§ 9 bis) |
| Lecture lente d'un PDF scanné | Chaque page scannée passe par l'OCR (quelques secondes par page) | Le journal indique la durée de chaque page. Préférez un relevé PDF natif, Excel, CSV ou MT940 quand la banque le propose : la lecture est alors instantanée. |
