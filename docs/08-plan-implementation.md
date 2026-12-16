# Plan d'implémentation

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

Ce plan découpe la réalisation en **lots**, jalonnés et organisés en **sprints d'une semaine**. Chaque lot a ses livrables et une définition de fini (DoD) vérifiable. La v1 (application Windows) précède la v2 (extension Claude `.mcpb`), qui réutilise le même cœur.

## 1. Lots et livrables

| Lot | Contenu | Livrables | État au 30/11/2026 |
|---|---|---|---|
| **L0 — Cadrage** | Reformulation du brief, objectifs, décisions d'architecture | `docs/01-cadrage.md` | Fait |
| **L1 — Import** | PDF texte, OCR RapidOCR (rotation, redressement), CSV/XLSX/OFX, reconstruction de tableaux, métadonnées, réparation par le solde | `importers/`, `texte.py`, `modeles.py` | Fait |
| **L2 — Moteur** | Pointage en 3 passes, pointage manuel, classement SYSCOHADA, état, contrôles C1–C11, écritures, explication, report des suspens | `moteur.py` | Fait |
| **L3 — Persistance et espace** | SQLite, cache par empreinte, référentiel de comptes, dossiers, appariement, archivage | `stockage.py`, `espace.py` | Fait |
| **L4 — Rapports** | Excel 8 onglets, PDF signable, CSV d'import, identité client et éditeur | `rapports.py` | Fait |
| **L5 — API et interface** | FastAPI locale, garde d'hôte, interface (tableau de bord, rapprochement en 6 onglets, historique, paramètres, aide), autocomplétion | `api.py`, `web/` | Fait |
| **L6 — Poste Windows** | Lanceur (fenêtre Edge, arrêt à la fermeture de la fenêtre, journal), mises à jour GitHub, PyInstaller, Inno Setup | `launcher.py`, `mises_a_jour.py`, `packaging/` | Fait ; signature à faire |
| **L7 — Industrialisation** | Dépôt, protections, CI (garde-données, gitleaks, ruff, pytest Ubuntu et Windows), CodeQL, release, Pages | `.github/`, [politique](06-politique-github-cicd.md) | En cours |
| **L8 — Documentation et démo** | Ce site, aide intégrée, démo en ligne sur données fictives | `docs/`, `mkdocs.yml`, `scripts/construire_site.py` | En cours |
| **L9 — Pilote** | Deux cycles de clôture réels chez le client, mesures, corrections | Rapport de pilote, release 1.0.x | À faire |
| **L10 — v2 Extension Claude** | Serveur MCP à retour agrégé, manifeste `.mcpb`, invite « rapprochement », règles de supervision, tests anti-fuite | `mcp_serveur.py`, `packaging/mcpb/`, `test_mcp.py` | Prototype fait, packaging et recette à faire |

## 2. Jalons

| Jalon | Critère de passage | Lots |
|---|---|---|
| **J1 — Moteur validé** | Le test sur les pièces réelles reproduit le résultat du comptable : nombres de lignes, 17 correspondances, écritures 6318/6745, solde rapproché, écart résiduel hérité de l'ouverture | L1, L2 |
| **J2 — Parcours complet local** | Dépôt → analyse → revue → validation → livrables et archivage, testé par `test_api` et le test e2e | L3, L4, L5 |
| **J3 — Installable** | Installateur produit, installation sans droits d'administrateur sur un Windows 10 et un Windows 11 propres ; mise à jour de N vers N+1 vérifiée | L6 |
| **J4 — Industrialisé** | CI verte sur Ubuntu et Windows, protections actives, release produite par tag, site publié | L7, L8 |
| **J5 — Pilote concluant** | Temps moyen inférieur à 15 min par rapprochement ; aucun rapprochement validé avec un écart non justifié ; report des suspens vérifié sur 2 périodes | L9 |
| **J6 — v2 publiée** | `.mcpb` installable dans Claude Desktop ; tests anti-fuite verts ; recette de supervision | L10 |

## 3. Calendrier par sprints (hypothèse : 1 développeur, sprints d'une semaine)

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  title Easy Rappro v1 puis v2
  section v1 - construction
  S1 Import et OCR                     :done, s1, 2026-11-02, 7d
  S2 Moteur et controles               :done, s2, after s1, 7d
  S3 API interface rapports            :done, s3, after s2, 7d
  S4 Packaging CI CD documentation     :active, s4, after s3, 7d
  section v1 - pilote
  S5 Cycle de cloture 1 et corrections :s5, after s4, 7d
  S6 Signature et release 1.0.x        :s6, after s5, 7d
  S7 Cycle de cloture 2 et mesures     :s7, after s6, 7d
  section v2 - extension Claude
  S8 Packaging mcpb et recette         :s8, after s7, 7d
  S9 Durcissement et publication       :s9, after s8, 7d
```

| Sprint | Objectif | Livrables | Démo de fin de sprint |
|---|---|---|---|
| S1 | Lire toutes les pièces pilotes | Importeurs, réparation par le solde | Lignes lues = lignes réelles, OCR confirmé à 100 % |
| S2 | Rapprocher comme le comptable | Moteur, contrôles, écritures | Écritures 6318/6745 identiques à celles du comptable |
| S3 | Le rendre utilisable | API, interface, rapports, archivage | Parcours complet en 3 actions |
| S4 | Le rendre livrable | PyInstaller, Inno Setup, CI/CD, site | Installateur et site publiés |
| S5 | Premier cycle réel | Corrections de lecture et de règles | Rapprochement mensuel réel |
| S6 | Diffusion maîtrisée | Installateur signé, empreintes | Mise à jour automatique N vers N+1 |
| S7 | Preuve de valeur | Mesures, rapport de pilote, business case recalculé | Décision de déploiement |
| S8 | Extension Claude | `.mcpb` construit par la CI | « rapprochement » dans Claude Desktop |
| S9 | Robustesse v2 | Verrouillages côté API (§ 6), revue de sécurité | Recette v2 |

## 4. Définition de fini (DoD)

Une fonctionnalité est **finie** quand :

- [x] le code est couvert par un test automatisé : unitaire, API ou e2e ;
- [x] `ruff check` et `ruff format --check` passent ;
- [x] la CI est verte sur Ubuntu **et** Windows ;
- [x] aucune donnée réelle ni secret n'est présent : les jobs garde-données et gitleaks sont verts ;
- [x] les règles de gestion touchées sont mises à jour dans les [spécifications](05-specifications-workflows.md), et le guide utilisateur si l'écran change ;
- [x] `mkdocs build --strict` passe sans avertissement ;
- [x] la PR est revue et fusionnée en squash avec un titre Conventional Commits.

Une **release** est finie quand :

- le tag est égal à `__version__` ;
- l'installateur, le `.mcpb` et les empreintes sont publiés ;
- l'installation propre et la mise à jour depuis la version précédente sont vérifiées sur Windows 10 et 11.

## 5. RACI

R = réalise, A = approuve (rend compte), C = consulté, I = informé.

| Activité | Éditeur (FACIL, architecte et développeur) | Comptable pilote | DAF client | Informatique client | Claude (agent de développement) |
|---|---|---|---|---|---|
| Cadrage et décisions | A/R | C | C | I | C |
| Développement du moteur et de l'import | A | C (règles métier) | I | — | R |
| Règles de classement SYSCOHADA | A | R (validation des comptes) | C | — | C |
| Interface et ergonomie | A | C (tests utilisateurs) | I | — | R |
| CI/CD, sécurité, packaging | A/R | — | I | C | R |
| Signature de code, publication des releases | A/R | — | I | I | — |
| Installation sur les postes | C | I | I | A/R | — |
| Recette pilote, mesures | R | R | A | I | — |
| Validation des états de rapprochement | — | R | A | — | — |
| Documentation | A | C | I | I | R |

## 6. Risques projet et mitigations

| ID | Risque | Prob. | Impact | Mitigation | Lot |
|---|---|---|---|---|---|
| RP-1 | Relevés d'autres banques au gabarit inconnu | Élevée | Moyen | Vocabulaire de colonnes extensible ; collecte d'exemples **anonymisés** pendant le pilote ; tests de non-régression sur fixtures fictives qui reproduisent les gabarits | L1, L9 |
| RP-2 | Qualité de scan variable | Moyenne | Élevé | Réparation par le solde ; signalement ligne à ligne ; conseil d'obtenir des PDF natifs | L1 |
| RP-3 | Contournement de la confirmation d'anomalie, ou modification d'un état validé, via l'API | Faible | Élevé | **À faire :** vérifier côté serveur, dans `valider`, le statut et la confirmation ; refuser toute modification d'une session validée (HTTP 409) | S9 |
| RP-4 | Requêtes forgées depuis une page web malveillante vers `127.0.0.1` (CSRF) | Faible | Moyen | **À faire :** jeton de session aléatoire injecté dans l'interface et exigé sur les routes de modification, ou vérification de l'en-tête `Origin` | S9 |
| RP-5 | Mise à jour non vérifiée (installateur substitué) | Faible | Élevé | Signature Authenticode ; vérification de la signature ou de l'empreinte `SHA256SUMS.txt` avant exécution | S6 |
| RP-6 | SmartScreen bloque l'installateur | Élevée | Moyen | Certificat de signature ; réputation acquise ; diffusion par l'informatique du client | S6 |
| RP-7 | Évolution de l'API du SDK MCP (1.x vers 2.x) | Moyenne | Moyen | Import compatible avec les deux SDK dans `mcp_serveur.main` ; version bornée `mcp>=1.2,<3` ; logique métier testable sans MCP | L10 |
| RP-8 | Fuite de données métier vers le modèle (v2) | Faible | Critique | Outils à retour **agrégé** uniquement ; `test_mcp` vérifie l'absence de libellés, de montants, de tiers et de numéros de compte | L10 |
| RP-9 | Disponibilité du pilote (clôtures décalées) | Moyenne | Faible | Calendrier calé sur les clôtures réelles ; rejeu possible sur les pièces déjà fournies | L9 |
| RP-10 | Développeur unique | Moyenne | Moyen | Documentation exhaustive, tests, CI reproductible | Tous |

## 7. v2 — extension Claude (`.mcpb`) : périmètre d'implémentation

Ce qui existe : `mcp_serveur.py` (5 outils et une invite), `packaging/mcpb/manifest.json`, l'exécutable `Facil_Rappro_MCP` dans le spec PyInstaller et `tests/test_mcp.py`. Ce qui reste à faire :

1. **Assemblage du `.mcpb`** par `release.yml` : manifeste, icône, `server/Facil_Rappro_MCP.exe` et ses dépendances ; la version est alignée sur le tag.
2. **Cohérence des URL** : `rappro_ouvrir_interface` annonce `http://127.0.0.1:8765/`, alors que le lanceur peut choisir un autre port si 8765 est pris. Il faut renvoyer le port effectif, par exemple écrit dans un fichier d'état local.
3. **Recette de supervision** : scénario équilibré, scénario C11 (correspondance probable), scénario C8 en écart, fichier orphelin. On vérifie à chaque fois que le modèle invite à ouvrir l'interface et ne propose jamais de valider un rapprochement en anomalie.
4. **Revue anti-fuite** : élargir `test_mcp` à tous les champs renvoyés, y compris les messages d'erreur, qui ne doivent pas citer de nom de fichier contenant un tiers.
5. **Documentation** : section v2 de la [documentation technique](10-documentation-technique.md#10-extension-mcp-v2) et du guide utilisateur.
