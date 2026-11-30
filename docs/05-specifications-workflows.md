# Spécifications des workflows et processus

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026 · conforme au code `facil_rappro` 1.0.0

Ce document est la **source unique** des règles de gestion (RG-xx) et des contrôles (C1 à C11). Chaque règle cite l'endroit du code qui l'implémente. Les valeurs par défaut sont celles de `moteur.Parametres` et sont modifiables dans **Paramètres → Tolérances**.

| Paramètre | Défaut | Rôle |
|---|---|---|
| `fenetre_jours` | 20 | Écart de dates maximal entre deux lignes pointées |
| `tolerance_arrondi` | 1 | Écart de montant toléré (pointage « approché », statut « arrondi ») |
| `taille_max_combinaison` | 4 | Nombre maximal de lignes regroupées dans un pointage 1↔n |
| `jours_suspens_ancien` | 60 | Âge à partir duquel un suspens comptable est « ancien » |

## 1. Vue d'ensemble du workflow

```mermaid
flowchart TD
  A["Dépôt dans 1_A_TRAITER"] --> B["Import : lecture, normalisation,<br/>réparation par le solde"]
  B --> C["Cache par empreinte SHA-256"]
  C --> D["Appariement relevé ↔ extrait"]
  D --> E["Création de la session (brouillon)<br/>+ report de la période précédente"]
  E --> F["Pointage automatique (3 passes)"]
  F --> G["Classement des lignes non pointées"]
  G --> H["État, contrôles C1–C11, écritures, explication"]
  H --> I{"Revue utilisateur"}
  I -- "ajuster" --> J["Pointer / dépointer / reclasser /<br/>saisir le précédent / modifier le compte"]
  J --> G
  I -- "valider" --> K["Livrables + archivage + audit.json<br/>+ report pour la période suivante"]
```

## 2. Convention de signe (RG-01)

**RG-01 — Flux.** Toute ligne porte un *flux* signé : le mouvement **en faveur de l'entreprise** (`modeles.Ligne.flux`).

| Côté | Flux | Solde positif signifie |
|---|---|---|
| Banque (relevé) | crédit − débit | solde créditeur chez la banque, en faveur du client |
| Comptabilité (compte 52x) | débit − crédit | solde débiteur en comptabilité |

**Deux lignes se rapprochent si leurs flux sont égaux.** Un prélèvement de frais de 11 500 vaut −11 500 côté banque. S'il était comptabilisé, il vaudrait −11 500 côté comptable (crédit du 52x). Le moteur ne manipule ainsi qu'une seule grandeur, sans inverser les sens d'un côté à l'autre.

**RG-02 — Arithmétique.** Tous les montants sont des `Decimal`. Aucun calcul ne passe par des nombres flottants. L'affichage n'arrondit jamais des centimes présents dans les données (`texte.fmt_montant`).

**RG-03 — Décimales par devise.** XAF, XOF, GNF et JPY s'affichent sans décimales, les autres devises avec 2 (`moteur.DECIMALES`). Une devise sans décimales qui porte des centimes, comme un grand livre tenu à 2 décimales en XAF, est affichée avec ses centimes.

## 3. Import et normalisation

**RG-04 — Formats acceptés.** `.pdf`, `.csv`, `.txt`, `.xlsx`, `.xlsm`, `.ofx` (`importers.EXTENSIONS`) ; l'ancien format `.xls` doit être réenregistré en `.xlsx`. Les fichiers commençant par `~$` (verrous Office) ou `.` sont ignorés.

| Format | Lecture | Particularités |
|---|---|---|
| PDF texte | mots positionnés (PyMuPDF) | utilisé si la page contient au moins 15 mots natifs |
| PDF scanné | OCR RapidOCR à 200 DPI | redressement si l'inclinaison médiane est inférieure à 0,15 rad ; si plus de 40 % des mots longs sont verticaux, essai à 90° et 270°, et conservation du sens où l'en-tête se lit correctement |
| CSV / TXT | encodage UTF-8 (BOM), puis CP1252, puis Latin-1 ; séparateur détecté parmi `;` `,` tabulation `|` | en-tête cherché dans les 40 premières lignes |
| XLSX / XLSM | feuille active uniquement (openpyxl) | dates converties au format JJ/MM/AAAA |
| XLS (97-2003) | **non lisible** par openpyxl | erreur « fichier illisible » ; enregistrer en `.xlsx` |
| OFX | balises `STMTTRN`, `ACCTID`, `CURDEF`, `LEDGERBAL` | solde d'ouverture déduit : clôture − somme des flux |

**RG-05 — Réparation par la continuité du solde** (`disposition.reparer_par_solde`). Elle s'applique à tout document dont au moins une ligne porte un solde. On pose `solde(i) = solde(i−1) + flux(i)` avec une tolérance de 0,01. Pour chaque ligne :

1. si le montant lu explique l'écart entre le solde précédent et le solde lu, le sens débit/crédit est fixé par ce solde ;
2. sinon, si le solde lu est confirmé par la ligne suivante, c'est le **montant** qui est corrigé (alerte « montant corrigé par le solde courant ») ;
3. sinon, si un montant existe, le **solde** est recalculé (alerte « solde corrigé » ou « solde absent, recalculé ») ;
4. sinon, la ligne est marquée « ligne incertaine : montant illisible ».

Le solde d'ouverture manquant est déduit de la première ligne (alerte sur le document). Un solde final calculé différent du solde de clôture lu est signalé.

**RG-06 — Nature des pages.** Un PDF peut contenir plusieurs documents : chaque page est classée « banque » ou « comptabilité » par mots-clés (grand livre, lettrage, n° de pièce… contre relevé, IBAN, agence…) et par les colonnes de son en-tête. Une page sans en-tête est rattachée au document en cours, en reprenant l'en-tête de la page précédente. Les pages contenant « état de rapprochement », « impression des pièces » ou « critères de tri » sont ignorées : ce ne sont pas des sources. Un document déposé dans le mauvais dossier reçoit une alerte.

**RG-07 — Métadonnées.**

- Période : motif « du … au … ».
- Devise : XAF, XOF, EUR, USD, MAD, GNF, CDF ; « CFA » et « FCFA » valent XAF.
- N° de compte bancaire : groupe de 10 à 12 chiffres le plus fréquent.
- Compte général : motif « compte : 52… ».

À défaut de période lue, elle est déduite des dates des lignes.

## 4. Appariement et création de session

**RG-08 — Cache.** Un fichier est identifié par son empreinte SHA-256. Une empreinte déjà lue n'est jamais relue (`Espace.analyser`). Renommer un fichier ne provoque pas de relecture ; le modifier, si.

**RG-09 — Appariement** (`Espace.apparier`). Pour chaque relevé, on retient l'extrait comptable libre de meilleur score :

| Critère | Points |
|---|---|
| N° de compte bancaire présent dans l'intitulé ou le n° de l'extrait | +10 |
| Même date de fin | +5 |
| Même fichier (relevé et grand livre dans un seul PDF) | +4 |
| Même date de début | +3 |
| Périodes qui se chevauchent | +2 |

Une paire est formée si le score est supérieur à 0, ou s'il n'existe qu'un relevé et qu'un extrait. Les documents non appariés sont signalés comme orphelins et restent à traiter.

Le compte est retrouvé dans le référentiel par son n° bancaire (inclusion des chiffres) ou par son compte comptable. À défaut, il est **créé automatiquement** : intitulé « Compte n° … », devise lue, ou XAF par défaut. Une paire de fichiers déjà en brouillon (mêmes empreintes, même première page) n'est pas recréée.

## 5. Pointage automatique

**Fenêtre de dates.** L'écart de dates de deux lignes est le **minimum** des écarts entre leurs dates d'opération et de valeur (`_ecart_jours`). Une ligne sans date a un écart nul. Seules les lignes de montant non nul sont pointées.

**RG-10 — Passe 1 : un pour un, montant exact.** Toutes les paires (banque, comptabilité) de **flux identiques** et d'écart de dates ≤ `fenetre_jours` sont candidates. Chacune reçoit un score :

> score = 100 − 1,5 × écart en jours + 25 × concordance de référence + 10 × similarité des libellés

- **Concordance de référence** : 1 si un jeton alphanumérique d'au moins 6 caractères, contenant chiffres et lettres, est commun aux deux lignes. Pour les jetons d'au moins 8 caractères, l'inclusion de l'un dans l'autre ou l'égalité des 9 premiers caractères suffit.
- **Similarité** : `token_set_ratio` de RapidFuzz sur les libellés compactés.

Les candidates sont affectées **par score décroissant** (glouton). Une ligne déjà prise est écartée. Mode `exact`, motif « Même montant, dates proches ».

**RG-11 — Passe 2 : un pour plusieurs, et l'inverse.** La passe traite d'abord chaque ligne bancaire restante, puis chaque ligne comptable restante. Pour une ligne, elle forme un *pool* des lignes libres de l'autre côté :

- de même sens ;
- de montant strictement inférieur ;
- dans la fenêtre de dates.

Le pool est trié par proximité de date et limité aux 16 plus proches. On cherche la **première** combinaison de 2 à `taille_max_combinaison` lignes dont la somme des flux est **exactement** égale au flux de la ligne. Mode `combinaison`, score 90.

**RG-12 — Passe 3 : montant approché.** Pour chaque ligne bancaire restante, on retient la ligne comptable libre de même sens, d'écart de montant ≤ `tolerance_arrondi`, dans la fenêtre, d'écart minimal (montant, puis date). Mode `approche`, score 70. L'écart est mémorisé sur le pointage.

**RG-13 — Pointage manuel** (`pointer_manuellement`). Il associe n lignes banque à m lignes comptables, avec au moins une ligne de chaque côté et aucune ligne déjà pointée. Les montants peuvent différer : l'écart est mémorisé et affiché. Le dépointage libère les lignes. **Relancer** le pointage automatique conserve les pointages manuels et recalcule les autres.

!!! note "Effet d'un pointage à écart"
    L'écart d'un pointage approché ou manuel n'est **pas** absorbé : les lignes pointées sortent de l'état, mais leur différence de montant se retrouve dans l'écart final. Un pointage à 1 XAF près produit donc un écart final de 1 XAF, au statut « arrondi », ce qui est voulu : rien n'est masqué.

## 6. Classement des écarts

**RG-14a — Correspondance probable (garde anti-doublon).** Avant toute règle, une ligne bancaire non pointée de **même flux** qu'une écriture comptable non pointée n'est **pas** proposée à la comptabilisation. Ce cas se produit quand les dates sont trop éloignées pour la fenêtre de pointage. La ligne est classée « Correspondance probable à vérifier », en action `suspens`, et ses « jumelles » comptables sont mémorisées. Le contrôle C11 passe en anomalie. Comptabiliser cette opération créerait une double comptabilisation ; il faut la pointer à la main.

**RG-14 — Lignes bancaires non pointées.** Ce sont des opérations passées à la banque mais pas encore en comptabilité. La **première** règle applicable, dans l'ordre de la liste, fixe la catégorie, le compte, le libellé d'écriture et l'action. Le motif est une expression régulière appliquée au libellé et à la référence **compactés** : minuscules, sans accents, sans espaces ni ponctuation. Le sens filtre les entrées (flux > 0) ou les sorties (flux < 0).

| Ordre | Motif (résumé) | Sens | Catégorie | Compte | Action |
|---|---|---|---|---|---|
| 1 | agio, intérêts débiteurs | sortie | Agios et intérêts débiteurs | **6745** | à comptabiliser |
| 2 | frais, commission, tenue de compte, cotisation, abonnement, taxe, TVA, timbre, pénalité, chéquier, carte… | sortie | Frais et commissions bancaires | **6318** | à comptabiliser |
| 3 | intérêt, rémunération | entrée | Intérêts créditeurs | **7712** | à comptabiliser |
| 4 | toute entrée restante | entrée | Encaissement à identifier | **4711** | à comptabiliser |
| 5 | toute sortie restante | sortie | Décaissement à identifier | **4711** | à comptabiliser |

L'ordre compte : un libellé « frais sur agios » est classé en agios, parce que la règle 1 précède la règle 2.

!!! warning "Point de vigilance SYSCOHADA"
    Le compte **4711** est un compte d'attente. Toute imputation en 4711 déclenche le contrôle C10, qui demande de préciser le compte. Le compte **7712** (« intérêts de prêts et créances diverses ») est une proposition par défaut ; certains plans d'entreprise lui préfèrent un compte 77x plus spécifique. Les règles sont modifiables dans Paramètres.

**RG-15 — Lignes comptables non pointées.** Ce sont des écritures passées en comptabilité mais pas encore à la banque. Elles prennent l'action **suspens**, sans compte. Leur catégorie dépend du sens : « Encaissement non encore crédité par la banque » (flux > 0) ou « Paiement non encore débité par la banque » (flux < 0). Elles sont marquées **anciennes** si la date de fin moins leur date dépasse `jours_suspens_ancien`.

**RG-16 — Primauté de l'utilisateur.** Un reclassement manuel (catégorie, compte, libellé, action, sur une ou plusieurs lignes) est marqué `manuel` et n'est plus écrasé par le classement automatique. Le classement d'une ligne qui redevient pointée est supprimé.

**RG-17 — Apprentissage.** Avec « Mémoriser comme règle », une règle est insérée **en tête** de liste. Son motif est constitué des 12 premiers caractères du libellé compacté de la première ligne sélectionnée ; elle s'applique aux deux sens et reprend la catégorie, le compte et l'action choisis.

**Actions possibles** :

| Action | Écriture générée | Dans l'état | Reportée à la période suivante |
|---|---|---|---|
| `a_comptabiliser` | oui | oui (ajustement comptable) | non (supposée passée) |
| `suspens` | non | oui | oui |
| `ignorer` | non | oui, « à justifier » | non (côté banque) |

!!! warning "« Ignorer » ne fait pas disparaître une ligne de l'état"
    Une ligne bancaire ignorée reste dans le solde comptable rapproché, sous « à justifier ». L'état reste donc juste. Pour qu'elle sorte de l'écart, il faut la pointer ou la comptabiliser. Côté comptable, toutes les lignes non pointées sont reportées, quelle que soit leur action.

## 7. État de rapprochement

**RG-18 — Calcul** (`moteur.etat`).

- **Solde comptable rapproché** = clôture du grand livre + Σ flux des lignes **bancaires** non pointées.
- **Solde bancaire rapproché** = clôture du relevé + Σ flux des lignes **comptables** non pointées.
- **Écart** = solde comptable rapproché − solde bancaire rapproché.
- **Statut** :
    - `equilibre` si l'écart est nul ;
    - `arrondi` si |écart| ≤ `tolerance_arrondi` ;
    - `ecart` sinon.
- **Écart d'ouverture** = (ouverture comptable + suspens banque reportés) − (ouverture banque + suspens comptables reportés). Il permet de dire si un écart résiduel était déjà présent à l'ouverture.
- **Taux de pointage** = 1 − (lignes non pointées / lignes totales).

**Exemple chiffré** — jeu fictif « DEMO INDUSTRIES SARL / Banque Démo SA » (`tests/fixtures/generer.py`), compte 52110000, relevé n° 00012345678-90, septembre 2026, XAF, ouverture 5 250 000 des deux côtés. 12 opérations bancaires, 9 écritures comptables, 7 correspondances automatiques, dont une remise de chèques = 2 encaissements (n↔1) :

| | Comptabilité (52110000) | Banque |
|---|---|---|
| Solde de clôture | 5 329 200 | 5 648 950 |
| Frais et commissions (3 opérations : 11 500 + 23 000 + 5 000) → 6318 | −39 500 | |
| Agios → 6745 | −18 750 | |
| Virement reçu non identifié → 4711 (C10) | +150 000 | |
| Chèque 1003 émis, non encore débité (suspens comptable) | | −228 000 |
| **Solde rapproché** | **5 420 950** | **5 420 950** |
| **Écart** | **0**, statut « équilibré » | |

**Cas pilote réel** (anonymisé). Résultat identique à celui du comptable : 29 lignes banque, 17 écritures, 17 correspondances automatiques. Les 12 opérations bancaires non comptabilisées se répartissent en frais (6318) et agios (6745). L'écart résiduel est inférieur à 1 XAF et hérité de l'ouverture : les décimales du grand livre portent sur une devise qui n'en a pas. Il est classé au statut « arrondi ».

**RG-19 — Écritures** (`moteur.ecritures`). Les lignes « à comptabiliser » sont regroupées par compte, libellé et catégorie : une écriture équilibrée par groupe.

- **Date** : fin de période.
- **Journal** : celui du compte.
- **Libellé** : libellé de la règle suivi de la période, en majuscules, par exemple « FRAIS BANCAIRES SEPT. 26 » (ou « AOÛT-OCT. 26 » sur un trimestre).
- **Contrepartie** : le compte comptable de la banque, à défaut le n° lu sur l'extrait, à défaut 521.
- **Sortie** : débit du compte de charge, crédit de la banque. **Entrée** : débit de la banque, crédit du compte de produit ou d'attente.

Sur l'exemple fictif : débit 6318 / crédit 52110000 pour 39 500 ; débit 6745 / crédit 52110000 pour 18 750 ; débit 52110000 / crédit 4711 pour 150 000.

## 8. Contrôles C1 à C11 (tels que codés)

Chaque contrôle a un statut : `ok` (Conforme), `alerte` (À vérifier), `erreur` (Anomalie) ou `info` (Information). Source : `moteur.controles`. Le cadrage prévoyait C1 à C10 ; C11 a été ajouté pendant l'implémentation, après le constat qu'une opération bancaire hors fenêtre de dates pouvait être proposée en double comptabilisation.

| Code | Contrôle | Condition | Statut |
|---|---|---|---|
| **C1** | Continuité du solde d'ouverture (banque) | Avec un état précédent : \|ouverture du relevé − solde banque reporté\| ≤ 0,01 | ok / erreur ; info si non comparable |
| **C1** | Continuité avec le rapprochement précédent | *Sans* état précédent (premier rapprochement) | info : invite à saisir le précédent |
| **C2** | Continuité du solde d'ouverture (comptabilité) | Avec un état précédent : \|ouverture du grand livre − solde comptable reporté\| ≤ 0,01 | ok / erreur ; info si non comparable |
| **C3** | Cohérence du relevé bancaire | ouverture + Σ flux (hors lignes reportées) = clôture, à 0,01 près | ok / erreur ; alerte si un solde manque |
| C3b | Totaux du relevé | Si des totaux débit et crédit sont imprimés : ils sont égaux aux sommes lues | ok / erreur |
| C3c | Qualité de lecture du relevé | Lignes portant une alerte de lecture | alerte (n lignes à vérifier) ; ok si OCR sans correction |
| **C4** | Cohérence de l'extrait comptable | Idem C3 | idem |
| C4b, C4c | Totaux, qualité de lecture de l'extrait | Idem C3b, C3c | idem |
| **C5** | Correspondance des comptes | Le n° bancaire du relevé figure dans l'intitulé de l'extrait, ou le compte du référentiel le confirme | ok / alerte |
| **C6** | Périodes couvertes | Dates de début et de fin identiques des deux côtés | ok / alerte |
| C6b | Opérations hors période | Lignes non reportées datées hors de [début, fin] | alerte (signalées, **non exclues**) |
| **C7** | Doublons | Deux lignes d'un même côté de même date, même flux, même libellé compacté | ok / alerte |
| **C8** | Équilibre du rapprochement | Statut de l'état : `equilibre` → ok ; `arrondi` → alerte, en précisant si l'écart est hérité de l'ouverture ; `ecart` → erreur | ok / alerte / erreur |
| **C9** | Suspens anciens | Classements marqués anciens (RG-15) | alerte si au moins un |
| **C10** | Opérations à identifier | Lignes en 4711 à comptabiliser | alerte si au moins une |
| **C11** | Correspondances probables non pointées | Lignes bancaires classées « Correspondance probable » (RG-14a) | **erreur** si au moins une |

Sur le pilote, sans état précédent saisi :

- C1 est en information ;
- C3 et C4 sont conformes ;
- C3c est conforme : « Document scanné lu par OCR ; chaque ligne est confirmée par le solde courant » ;
- C8 est en alerte : écart résiduel inférieur à 1 XAF, hérité de l'ouverture.

## 9. Cycle de vie d'une session

```mermaid
stateDiagram-v2
  [*] --> Brouillon: analyse (paire relevé + extrait)
  Brouillon --> Brouillon: pointer, dépointer, reclasser,<br/>relancer, saisir le précédent,<br/>modifier le compte, note
  Brouillon --> [*]: abandon (suppression du brouillon,<br/>les fichiers restent à traiter)
  Brouillon --> Valide: valider (confirmation si anomalie)
  Valide --> [*]: archivé, non supprimable
  note right of Valide
    Livrables produits, sources déplacées,
    audit.json écrit, report mémorisé.
    Les brouillons qui partageaient
    les mêmes fichiers sont supprimés.
  end note
```

**RG-20 — Report des suspens** (`suspens_pour_suite`, `Stockage.precedent`). À la validation, le report mémorise :

- **date de fin** ;
- **solde banque** = clôture du relevé ;
- **solde comptable** = clôture du grand livre + Σ flux des lignes « à comptabiliser ». Les écritures proposées sont réputées passées à la date de fin ; c'est donc le solde d'ouverture attendu du grand livre suivant ;
- **suspens banque** = lignes bancaires non pointées en action `suspens` ;
- **suspens comptables** = toutes les lignes comptables non pointées.

À la création d'une session, le moteur cherche le dernier état **validé** du même compte dont la fin précède le début de la nouvelle période. À défaut, il prend les soldes saisis à la main (« Rapprochement précédent »). Les suspens sont insérés en tête des lignes avec les identifiants `RB1…` et `RC1…` et l'alerte « reporté de la période précédente ». Ils participent au pointage, mais sont exclus de C3/C4, de C6b et des sommes de cohérence.

**RG-21 — Premier rapprochement.** Sans historique, l'utilisateur saisit la date d'arrêté et les soldes banque et comptable du dernier état validé hors application. La saisie est mémorisée par compte et active C1/C2.

**RG-22 — Validation** (`POST /api/sessions/{id}/valider`).

1. Statut `valide`, date de validation, valideur : nom saisi, sinon « Préparé par » des paramètres, sinon l'utilisateur Windows (`USERNAME`). Une entrée est ajoutée au journal.
2. Création du dossier `2_TRAITES/<intitulé du compte>/<AAAA-MM-JJ>_<AAAA-MM-JJ>/`. L'intitulé est nettoyé : tout caractère non alphanumérique devient `_`.
3. Génération des livrables (§ 10).
4. Déplacement des sources dans `sources/`. Un nom déjà pris reçoit le suffixe des 8 premiers caractères de l'empreinte.
5. Suppression des autres brouillons qui utilisaient les mêmes fichiers.
6. Écriture d'`audit.json` et mémorisation du report.

**RG-23 — Confirmation des anomalies.** Si l'état est au statut `ecart` ou qu'au moins un contrôle est en `erreur`, l'interface exige de cocher « Je valide en connaissance de cause malgré les anomalies ». L'API l'impose aussi : sans `forcer: true`, la validation est refusée (409) tant qu'un contrôle est en erreur.

**RG-24 — Immuabilité.** Un rapprochement validé ne peut pas être revalidé (refus HTTP 400) ni supprimé (la suppression ne vise que les brouillons). L'interface désactive toute modification. Côté serveur, toute route de modification renvoie 409 sur une session validée.

## 10. Nommage et archivage

```text
Documents\Facil_Rappro\
├── LISEZ-MOI.txt
├── 1_A_TRAITER\
│   ├── RELEVES_BANQUE\
│   └── EXTRAITS_COMPTABLES\
├── 2_TRAITES\
│   └── <Intitulé_du_compte>\
│       └── <AAAA-MM-JJ>_<AAAA-MM-JJ>\
│           ├── sources\                                        pièces d'origine, déplacées
│           ├── Rapprochement_<compte>_<AAAAMMJJ>-<AAAAMMJJ>.xlsx
│           ├── Rapprochement_<compte>_<AAAAMMJJ>-<AAAAMMJJ>.pdf
│           ├── Rapprochement_<compte>_<AAAAMMJJ>-<AAAAMMJJ>_ecritures_import.csv
│           └── audit.json
└── 3_PARAMETRES\
    ├── facil_rappro.db                                         base SQLite (paramètres, comptes, cache, sessions)
    └── logo_entreprise.png|jpg
```

`<compte>` est le compte comptable (par exemple 52110000), à défaut l'intitulé.

| Livrable | Contenu |
|---|---|
| **Excel** (8 onglets) | État de rapprochement (deux colonnes, explications) · Écritures à passer · Pointages · Non pointées · Contrôles · Relevé bancaire (données lues) · Extrait comptable (données lues) · Journal d'audit |
| **PDF** | En-tête client (logo, raison sociale, adresse, contacts, identifiant) · bandeau de statut · état en deux colonnes (regroupé par catégorie au-delà de 8 ajustements) · écritures à passer · analyse · cadre de signatures *Établi / Vérifié / Approuvé* · annexe 1 Contrôles · annexe 2 Correspondances · pied de page éditeur FACIL, version, date, pagination · mention « Document confidentiel » |
| **CSV d'import** | Séparateur `;`, UTF-8 avec BOM, virgule décimale, colonnes `Journal;Date;Compte;Libelle;Debit;Credit`. Format **générique** : un modèle d'import propre à Sage X3 reste à paramétrer côté ERP. |
| **audit.json** | Application et version, éditeur, date et auteur de la validation, compte, période, sources (nom et SHA-256), état, contrôles, écritures, journal complet, noms des livrables |

**RG-25 — Les dossiers « à traiter » ne contiennent que ce qui reste à faire.** Après validation, les pièces utilisées en sont retirées. Un fichier orphelin ou illisible y reste.

!!! warning "PDF multi-documents"
    Le fichier source est déplacé **en entier**. Un PDF qui contient les relevés de **plusieurs** comptes est archivé avec le premier rapprochement validé. Les autres brouillons qui l'utilisaient sont alors supprimés. Il faut déposer un fichier par compte.

## 11. Personnalisation et identité

**RG-26.** L'identité de l'entreprise (raison sociale, adresse, ville, pays, téléphone, e-mail, identifiant fiscal ou RCCM, préparateur par défaut, couleur, logo PNG/JPG) est stockée dans la base. Elle est reprise en tête de tous les rapports. **RG-27.** La mention de l'éditeur « Studio Facil par Emac SAH » (© 2026, emacsah.com, sah@emacsah.com, +33 6 99 33 12 30) figure dans l'interface (barre latérale, À propos) et en pied de chaque document produit ; elle n'est pas paramétrable.
