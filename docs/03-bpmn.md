# Processus métier (BPMN)

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

Ce document modélise le processus de rapprochement bancaire **avant** (AS-IS, manuel) et **après** (TO-BE, avec Facil_Rappro). Il suit la notation BPMN 2.0, transposée en diagrammes Mermaid :

- les **couloirs** (*lanes*) sont des sous-graphes ;
- les **événements** sont des cercles (début, fin) ;
- les **passerelles** (*gateways*) sont des losanges ;
- les **tâches** sont des rectangles arrondis ;
- les **objets de données** sont des formes « document ».

Les règles de gestion citées (RG-xx) sont définies dans les [spécifications](05-specifications-workflows.md).

## 1. Acteurs (couloirs)

| Couloir | Rôle dans le processus |
|---|---|
| **Banque** | Émet le relevé du compte pour la période (PDF, souvent scanné, ou fichier CSV/OFX). |
| **Système comptable** | Sage X3 chez le pilote. Tient le compte 52x, fournit l'extrait du grand livre, reçoit les écritures de régularisation. |
| **Comptable** | Collecte les pièces, pointe, décide, passe les écritures, fait viser l'état. |
| **Facil_Rappro** | *TO-BE seulement.* Lit, contrôle, pointe, classe, explique, produit et archive. |

## 2. AS-IS — rapprochement manuel

```mermaid
flowchart LR
  subgraph BQ["Banque"]
    direction TB
    B1(["Fin de période"]) --> B2["Émettre le relevé"]
    B2 --> B3[/"Relevé PDF / papier"/]
  end
  subgraph SC["Système comptable"]
    direction TB
    S1["Éditer le grand livre<br/>du compte 52x"] --> S2[/"Grand livre PDF"/]
    S9["Enregistrer les<br/>écritures saisies"]
  end
  subgraph CO["Comptable"]
    direction TB
    C1["Réunir relevé, grand livre<br/>et état précédent"] --> C2["Vérifier à l'œil le solde<br/>d'ouverture"]
    C2 --> C3["Imprimer et pointer<br/>ligne à ligne au surligneur"]
    C3 --> G1{"Tout est<br/>pointé ?"}
    G1 -- "Non" --> C4["Identifier agios, frais,<br/>suspens (couleurs)"]
    C4 --> C5["Saisir l'état dans<br/>un tableur"]
    G1 -- "Oui" --> C5
    C5 --> G2{"État<br/>équilibré ?"}
    G2 -- "Non" --> C3
    G2 -- "Oui" --> C6["Saisir les écritures<br/>à passer"]
    C6 --> C7["Imprimer, faire viser,<br/>classer les papiers"]
    C7 --> E1(["Rapprochement terminé"])
  end
  B3 --> C1
  S2 --> C1
  C6 --> S9
```

### Points de douleur observés

| Étape | Risque | Constat pilote |
|---|---|---|
| Vérifier le solde d'ouverture | Contrôle visuel, non tracé | Le « solde précédent » est daté du 01/07 au lieu du 31/07. |
| Pointer au surligneur | Oublis, doubles pointages, fatigue | 46 lignes à confronter pour un seul compte. |
| Saisir l'état | Erreurs de report et de date | La ligne « solde à rapprocher » est datée du 31/07 au lieu du 31/10. |
| Boucle « état équilibré ? » | Absorption silencieuse des petits écarts | Un écart inférieur à 1 XAF, hérité des décimales, n'est pas tracé. |
| Classer les papiers | Pièces dispersées, aucune empreinte | Aucune preuve que la pièce archivée est celle qui a été pointée. |

## 3. TO-BE — rapprochement avec Facil_Rappro

```mermaid
flowchart LR
  subgraph BQ["Banque"]
    direction TB
    B1(["Fin de période"]) --> B2["Émettre le relevé"]
    B2 --> B3[/"Relevé PDF, CSV, OFX"/]
  end
  subgraph SC["Système comptable"]
    direction TB
    S1["Exporter l'extrait<br/>du compte 52x"] --> S2[/"Grand livre PDF / Excel / CSV"/]
    S9["Importer le CSV<br/>d'écritures"]
  end
  subgraph CO["Comptable"]
    direction TB
    C1(["Pièces reçues"]) --> C2["Déposer les fichiers<br/>(glisser ou copier)"]
    C5["Lire la synthèse<br/>et les contrôles"]
    C5 --> G3{"Écarts ou<br/>anomalies ?"}
    G3 -- "Oui" --> C6["Traiter les écarts,<br/>pointer à la main"]
    C6 --> C5
    G3 -- "Non" --> C7["Valider"]
    C8["Faire viser l'état PDF"] --> E1(["Rapprochement clos"])
  end
  subgraph FR["Facil_Rappro"]
    direction TB
    F0(["Fichier nouveau<br/>détecté"]) --> F1["Lire : texte natif<br/>ou OCR local"]
    F1 --> F2["Réparer par la continuité<br/>du solde (RG-05)"]
    F2 --> F3["Apparier relevé et<br/>extrait (RG-07)"]
    F3 --> G1{"Paire<br/>trouvée ?"}
    G1 -- "Non" --> F9["Signaler le fichier<br/>orphelin"]
    G1 -- "Oui" --> F4["Reprendre l'état précédent<br/>et les suspens (RG-20)"]
    F4 --> F5["Pointer 1-1, n-1,<br/>arrondi (RG-10 à RG-13)"]
    F5 --> F6["Classer les écarts<br/>SYSCOHADA (RG-14)"]
    F6 --> F7["Calculer l'état, contrôles<br/>C1–C11, explication"]
    F7 --> D1[/"Brouillon"/]
    G2{"Anomalie<br/>bloquante ?"}
    G2 -- "Oui, sans confirmation" --> C5
    G2 -- "Non, ou confirmée" --> F8["Générer Excel, PDF, CSV ;<br/>archiver ; audit.json"]
    F8 --> D2[/"2_TRAITES/compte/période"/]
  end
  B3 --> C2
  S2 --> C2
  C2 --> F0
  D1 --> C5
  C7 --> G2
  D2 --> C8
  F8 --> S9
```

### Gains attendus par étape

| Étape AS-IS | Devient | Mécanisme |
|---|---|---|
| Vérifier le solde d'ouverture | Contrôles C1/C2 automatiques | Report du dernier état validé |
| Pointer ligne à ligne | Pointage automatique, revue des exceptions | Algorithme en 3 passes |
| Identifier agios et frais | Classement proposé, compte SYSCOHADA prérempli | Règles ordonnées, apprentissage |
| Saisir l'état | Calculé, expliqué, présenté en deux colonnes | Moteur déterministe |
| Saisir les écritures | CSV d'import généré | Écritures regroupées et équilibrées |
| Classer les papiers | Archivage automatique avec empreintes | `2_TRAITES` + `audit.json` |

## 4. Description des éléments BPMN (TO-BE)

### 4.1 Événements

| ID | Type | Nom | Déclencheur |
|---|---|---|---|
| EV-1 | Début (message) | Pièces reçues | La banque a émis le relevé, le grand livre est exporté. |
| EV-2 | Début (conditionnel) | Fichier nouveau détecté | Un fichier non encore lu (empreinte absente du cache) est présent dans `1_A_TRAITER`. L'interface surveille les dossiers toutes les 5 secondes et lance l'analyse sans clic. |
| EV-3 | Fin | Rapprochement clos | État PDF visé, pièces archivées, écritures importées. |
| EV-4 | Intermédiaire (signal) | Fichier orphelin | Un relevé sans extrait correspondant, ou l'inverse : notification à l'écran, le fichier reste dans `1_A_TRAITER`. |
| EV-5 | Intermédiaire (erreur) | Fichier illisible | Format non pris en charge, ou OCR indisponible : notification, les autres fichiers sont traités. |

### 4.2 Tâches

| ID | Tâche | Couloir | Type BPMN | Entrées → sorties |
|---|---|---|---|---|
| T-1 | Déposer les fichiers | Comptable | Manuelle | Pièces → fichiers dans `RELEVES_BANQUE` / `EXTRAITS_COMPTABLES` |
| T-2 | Lire (texte ou OCR) | Facil_Rappro | Service | Fichier → document normalisé (lignes, soldes, période, compte) |
| T-3 | Réparer par le solde | Facil_Rappro | Service | Lignes lues → lignes confirmées, corrigées ou signalées |
| T-4 | Apparier | Facil_Rappro | Règle métier | Documents → paires (relevé, extrait) |
| T-5 | Reprendre l'état précédent | Facil_Rappro | Service | Dernier état validé → soldes attendus, suspens reportés |
| T-6 | Pointer | Facil_Rappro | Règle métier | Lignes → correspondances |
| T-7 | Classer les écarts | Facil_Rappro | Règle métier | Lignes non pointées → catégorie, compte, action |
| T-8 | Calculer l'état, contrôler, expliquer | Facil_Rappro | Service | Session → état, contrôles C1–C11, texte |
| T-9 | Lire la synthèse | Comptable | Utilisateur | Brouillon → décision |
| T-10 | Traiter les écarts, pointer à la main | Comptable | Utilisateur | Brouillon → brouillon ajusté (journalisé) |
| T-11 | Valider | Comptable | Utilisateur | Brouillon → demande de validation (nom du valideur, commentaire) |
| T-12 | Générer et archiver | Facil_Rappro | Service | Session validée → Excel, PDF, CSV, `audit.json`, sources déplacées |
| T-13 | Importer le CSV d'écritures | Système comptable | Manuelle (hors application) | CSV → écritures 6318 / 6745 / 4711 contre 52x |
| T-14 | Faire viser l'état | Comptable | Manuelle | PDF → PDF signé (Établi / Vérifié / Approuvé) |

### 4.3 Passerelles

| ID | Type | Question | Branches |
|---|---|---|---|
| G-1 | Exclusive | Une paire relevé / extrait est-elle trouvée ? | Oui → T-5. Non → EV-4. |
| G-2 | Exclusive | Une anomalie bloque-t-elle la validation ? Un contrôle est en « Anomalie » ou l'écart n'est pas justifié. | Non, ou confirmée par la case « Je valide en connaissance de cause » → T-12. Sinon, retour à T-9. |
| G-3 | Exclusive (boucle) | Reste-t-il des écarts ou des anomalies à traiter ? | Oui → T-10, puis retour à T-9. Non → T-11. |

### 4.4 Objets de données

| Objet | Où | Cycle de vie |
|---|---|---|
| Relevé, grand livre | `1_A_TRAITER/…` puis `2_TRAITES/…/sources/` | Déposé → lu (cache SHA-256) → archivé à la validation |
| Brouillon de rapprochement | Base SQLite `3_PARAMETRES/facil_rappro.db` | Créé par T-8 → modifié par T-10 → validé par T-12 |
| État précédent | Base SQLite (champ `report` du dernier état validé, ou saisie manuelle) | Lu par T-5 |
| Livrables | `2_TRAITES/<compte>/<période>/` | Écrits une fois, à la validation |

## 5. Sous-processus « Report des suspens » (vue temporelle)

```mermaid
sequenceDiagram
  autonumber
  participant P1 as Période N
  participant DB as Base locale
  participant P2 as Période N+1
  P1->>P1: Validation
  P1->>DB: report = soldes de clôture + suspens banque + suspens comptables
  Note over DB: Solde comptable reporté = clôture du grand livre + écritures « à comptabiliser »
  P2->>DB: Dernier état validé du compte, avec fin antérieure au début de N+1
  DB-->>P2: report
  P2->>P2: Insérer les suspens (identifiants RB1…, RC1…)
  P2->>P2: Contrôles C1/C2 : ouverture = solde reporté ?
  P2->>P2: Pointer les suspens avec les nouvelles lignes
```
