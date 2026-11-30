# Business case

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

!!! info "Lecture des chiffres"
    Deux sortes de chiffres coexistent ici :

    - les **mesures du cas pilote**, faites par l'application sur les pièces réelles : 1 compte, 1 trimestre, ~1 min d'analyse, 17/17 écritures pointées ;
    - les **hypothèses**, marquées *H-n*, qui servent à extrapoler.

    Les hypothèses sont volontairement prudentes et doivent être remplacées par les valeurs réelles du client (nombre de comptes, coût horaire) avant toute décision d'investissement. La section 5 montre la sensibilité du résultat à chacune.

## 1. Résumé

| | |
|---|---|
| **Problème** | Rapprochement bancaire manuel : plusieurs heures par compte et par période, risque d'erreur, faible traçabilité. |
| **Solution** | Facil_Rappro : application locale qui lit, pointe, explique et produit les états ; le comptable vérifie et valide. |
| **Gain principal** | Le temps de traitement passe d'environ 3 h (*H-2*) à environ 15 min (*H-3*) par compte et par période. |
| **Gain secondaire** | Contrôles systématiques, piste d'audit, standardisation, et aucune exposition des données bancaires à un service en ligne. |
| **Recommandation** | **Option D : déployer Facil_Rappro v1**, puis l'extension Claude v2 si le client utilise Claude (voir § 7). |

## 2. Situation actuelle (coût du statu quo)

### Hypothèses

| ID | Hypothèse | Valeur retenue | Fondement |
|---|---|---|---|
| H-1 | Nombre de rapprochements par an | 6 comptes × 12 mois = **72** | Taille d'entreprise du pilote ; à confirmer |
| H-2 | Temps manuel par rapprochement (collecte, pointage, état, écritures, classement) | **3 h** | « Plusieurs heures » constatées sur le pilote (46 lignes, un trimestre). Un mois compte moins de lignes qu'un trimestre, mais la collecte et la mise en forme sont incompressibles. |
| H-3 | Temps avec Facil_Rappro (dépôt, revue, traitement des exceptions, validation, import du CSV) | **15 min** | ~1 min d'analyse mesurée, plus une revue prudente de 10 à 15 min. L'objectif O1 du cadrage est inférieur à 10 min. |
| H-4 | Coût horaire chargé d'un comptable | **8 000 XAF/h** | Ordre de grandeur régional, à remplacer par la valeur RH réelle |
| H-5 | Coût d'une erreur non détectée (régularisation tardive, temps d'audit, pénalité) | **non chiffré** | Gain qualitatif, non intégré au ROI |

### Coût annuel du processus manuel

72 rapprochements × 3 h = **216 h/an**, soit **216 × 8 000 = 1 728 000 XAF/an**. Cela représente environ 27 jours de travail d'un comptable.

## 3. Coûts de la solution

### 3.1 Coûts pour l'éditeur (FACIL)

| Poste | Nature | Estimation |
|---|---|---|
| Développement v1 (moteur, import, OCR, interface, rapports, packaging) | Engagé | Hors business case client (investissement éditeur) |
| Hébergement du code, CI/CD, GitHub Pages | Récurrent | 0 € : dépôt public, minutes GitHub Actions gratuites pour un dépôt public |
| Certificat de signature de code Windows (recommandé, § 6) | Récurrent | *H-6* : 300 à 600 USD/an |
| Maintenance corrective et évolutive (formats de relevés, règles) | Récurrent | *H-7* : 10 jours/an |
| Développement v2 (serveur MCP, `.mcpb`) | Projet | *H-8* : 10 à 15 jours |

### 3.2 Coûts pour le client

| Poste | Estimation |
|---|---|
| Licence ou contrat de service Facil_Rappro | *H-9* : **600 000 XAF/an** (hypothèse de prix, à fixer commercialement) |
| Installation (installateur Windows, sans serveur) | 0,5 h par poste |
| Prise en main | 1 h (objectif O5 : sans formation formelle) |
| Infrastructure (serveur, base de données, cloud) | **0** : tout est local |
| Matériel | Aucun : poste Windows 10/11 existant |

## 4. Gains et retour sur investissement (vue client)

| | Valeur |
|---|---|
| Temps manuel évité | 72 × (3 h − 0,25 h) = **198 h/an** |
| Valeur du temps évité | 198 × 8 000 = **1 584 000 XAF/an** |
| Coût annuel (licence *H-9* + installation et prise en main la 1re année) | 600 000 + (1,5 h × 8 000) = **612 000 XAF** la 1re année |
| **Gain net annuel** | **≈ 972 000 XAF** la 1re année, ≈ 984 000 XAF ensuite |
| **ROI** (gain net / coût) | **≈ 159 %** la 1re année |
| **Délai de retour** | 612 000 / (1 584 000 / 12) ≈ **4,6 mois** |

Le temps libéré (≈ 25 jours/an) n'est pas forcément un décaissement évité. Il est réaffecté à l'analyse, au recouvrement et à la clôture. Le gain est donc avant tout un **gain de capacité**.

### Gains non chiffrés

- **Contrôle interne** : continuité des soldes (C1/C2), cohérence des pièces (C3/C4), doublons (C7) et suspens anciens (C9), exécutés à chaque fois.
- **Audit** : états homogènes, journal horodaté, empreintes SHA-256 des pièces, archivage rangé par compte et par période. Les demandes des commissaires aux comptes coûtent moins de temps.
- **Confidentialité** : aucune donnée bancaire confiée à un tiers. Il n'y a ni contrat de sous-traitance de données à négocier, ni risque de fuite côté fournisseur.
- **Rapidité de clôture** : les rapprochements ne sont plus le goulot d'étranglement du calendrier de clôture.

## 5. Sensibilité

Gain net annuel, en milliers de XAF, en régime de croisière (licence 600 k, hors frais de la 1re année) :

| Rapprochements/an ↓ · Temps manuel → | 1,5 h | 3 h | 5 h |
|---|---|---|---|
| 24 (2 comptes mensuels) | −360 | −72 | 312 |
| 72 (6 comptes mensuels) | 120 | 984 | 2 136 |
| 144 (12 comptes mensuels) | 840 | 2 568 | 4 872 |

Calcul : N × (temps manuel − 0,25 h) × 8 000 − 600 000.

**Lecture.** À 3 h par rapprochement, la solution est rentable à partir d'environ 28 rapprochements par an (seuil : 600 000 / (2,75 × 8 000) ≈ 27,3). Avec très peu de comptes **et** des rapprochements déjà rapides, la licence n'est pas justifiée par le seul temps gagné. Ce sont alors l'audit et la confidentialité qui la justifient, ou un prix adapté.

## 6. Risques

| ID | Risque | Prob. | Impact | Mitigation |
|---|---|---|---|---|
| R-1 | Qualité de scan insuffisante : OCR erroné | Moyenne | Élevé | Réparation par le solde courant ; signalement ligne à ligne (C3c/C4c) ; affichage des données lues ; recommander des relevés natifs (PDF texte, CSV, OFX) quand la banque les fournit. |
| R-2 | Nouveau format de relevé non reconnu (en-têtes inhabituels) | Moyenne | Moyen | Vocabulaire de colonnes extensible (`COLONNES`) ; fichier signalé « Aucun tableau reconnu » ; corrections livrées par mise à jour. |
| R-3 | Pointage automatique erroné (montants identiques à des dates proches) | Faible | Moyen | Score de référence et de libellé ; fenêtre de dates ; revue humaine obligatoire avant validation ; dépointage en un clic. |
| R-4 | Confiance excessive : validation sans revue | Moyenne | Élevé | Confirmation explicite exigée en cas d'anomalie ; état PDF à viser par un second niveau (« Vérifié par ») ; journal d'audit. |
| R-5 | Blocage de l'installateur non signé par SmartScreen ou l'antivirus | Élevée | Moyen | Signature Authenticode (*H-6*) ; documentation du contournement contrôlé ; diffusion par l'informatique du client. |
| R-6 | Mise à jour compromise (chaîne d'approvisionnement) | Faible | Élevé | Releases construites uniquement par la CI sur tag ; protections de branche ; recommandé : signature, et vérification de l'empreinte de l'installateur avant exécution (non implémentée en v1.0). |
| R-7 | Perte de la base locale (poste réinstallé) | Faible | Moyen | Livrables et `audit.json` restent dans `2_TRAITES` ; inclure `Documents\Facil_Rappro` dans la sauvegarde du poste. |
| R-8 | Dépendance à une personne (éditeur unique) | Moyenne | Moyen | Code et documentation publics, tests automatisés, CI reproductible. |

## 7. Options étudiées

| Option | Description | Coût | Avantages | Inconvénients | Verdict |
|---|---|---|---|---|---|
| **A. Statu quo** | Pointage manuel et tableur | 1,7 M XAF/an de temps (*H-1 à H-4*) | Aucun changement | Lent, risqué, non traçable | Rejetée |
| **B. Tableur amélioré** | Modèle Excel avec formules et macros de pointage | Faible | Familier | Ne lit pas les PDF scannés ; macros fragiles et peu auditables ; ressaisie toujours nécessaire | Rejetée |
| **C1. Module de rapprochement de l'ERP** | Paramétrer le rapprochement bancaire natif du logiciel comptable | Paramétrage et intégration, souvent par un intégrateur | Intégré au grand livre | Exige des relevés électroniques normalisés (fichiers bancaires structurés), pas des PDF scannés ; projet d'intégration ; dépend de la banque | Possible à terme, pas à court terme |
| **C2. Service en ligne (SaaS) de rapprochement** | Plateforme cloud avec connecteurs bancaires | Abonnement par entité ou par compte | Fonctionnel riche | Données bancaires envoyées chez un tiers, ce que le client refuse ; connecteurs rares pour les banques de la zone | Rejetée (confidentialité) |
| **D. Facil_Rappro** | Application locale, OCR local, validation humaine | Licence *H-9* | Lit les pièces telles qu'elles arrivent ; 100 % local ; états et audit standardisés ; mises à jour automatiques | Mono-poste ; dépend de la qualité des scans ; éditeur de petite taille | **Recommandée** |

## 8. Recommandation

1. **Déployer Facil_Rappro v1** sur le poste du comptable pilote, sur deux cycles de clôture successifs, afin de valider le report automatique des suspens d'une période à l'autre.
2. **Mesurer** à chaque cycle : temps réel passé, taux de pointage automatique, nombre de lignes signalées à l'OCR. Remplacer *H-1* à *H-4* par ces valeurs et recalculer la section 4.
3. **Signer l'installateur** (certificat de signature de code) avant toute diffusion au-delà du pilote (R-5, R-6).
4. **Lancer la v2 (extension Claude)** seulement si le client utilise Claude Desktop. La v2 n'apporte pas de gain de temps supplémentaire significatif. Elle apporte une supervision par l'agent et un lancement en langage naturel.

**Critère de décision au terme du pilote** : temps moyen inférieur à 15 min par rapprochement, et aucun rapprochement validé avec un écart non justifié.
