# Politique GitHub et workflows CI/CD

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026 · dépôt : [KouemouSah/Facil_Rappro](https://github.com/KouemouSah/Facil_Rappro)

Cette politique applique au dépôt les pratiques d'un cabinet d'ingénierie logiciel. Aucun changement n'atteint `main` sans revue ni contrôles automatiques. Toute version publiée est construite par la CI, jamais sur un poste. Aucune donnée client ne peut entrer dans l'historique Git.

!!! danger "Règle n° 1 — le dépôt est public"
    Aucune pièce comptable ou bancaire réelle, aucun secret, aucun nom de tiers du client n'est versionné. Le `.gitignore` exclut `datas/`, `references/`, `.env*`, `*.mcpb` et les dossiers de travail. Le job **Garde données confidentielles** refuse tout fichier de données hors de `tests/fixtures/`, qui ne contient que des données **fictives** générées par `tests/fixtures/generer.py`. Les tests sur les pièces réelles (`-m donnees_reelles`) s'exécutent uniquement en local et sont ignorés en CI.

## 1. Modèle de branches (GitFlow allégé)

```mermaid
gitGraph
  commit id: "chore: init"
  branch develop
  checkout develop
  commit id: "feat(moteur)"
  branch feature/12-ocr-rotation
  checkout feature/12-ocr-rotation
  commit id: "feat(import): pages pivotées"
  checkout develop
  merge feature/12-ocr-rotation id: "squash #12"
  branch release/1.0.0
  checkout release/1.0.0
  commit id: "chore: version 1.0.0"
  checkout main
  merge release/1.0.0 id: "v1.0.0" tag: "v1.0.0"
  branch hotfix/1.0.1
  checkout hotfix/1.0.1
  commit id: "fix(pdf): en-tête"
  checkout main
  merge hotfix/1.0.1 id: "v1.0.1" tag: "v1.0.1"
  checkout develop
  merge main id: "report du hotfix"
```

| Branche | Rôle | Créée depuis | Fusionnée dans | Durée de vie |
|---|---|---|---|---|
| `main` | Production : chaque commit est publiable ; les tags `vX.Y.Z` en partent | — | — | permanente, **protégée** |
| `develop` | Intégration continue des fonctionnalités | `main` | `release/*` | permanente, protégée |
| `feature/<ticket>-<sujet>` | Une fonctionnalité ou une évolution | `develop` | `develop` (PR, squash) | jours |
| `fix/<ticket>-<sujet>` | Une correction non urgente | `develop` | `develop` (PR, squash) | jours |
| `release/X.Y.Z` | Stabilisation, version, notes de version | `develop` | `main`, puis report dans `develop` | jours |
| `hotfix/X.Y.Z` | Correction urgente en production | `main` | `main`, puis report dans `develop` | heures |

Les branches fusionnées sont **supprimées automatiquement** (paramètre du dépôt « Automatically delete head branches »).

## 2. Protections de branche (`main`, et `develop` à l'identique)

| Règle | Réglage |
|---|---|
| Pull Request obligatoire | Oui, aucun push direct, administrateurs compris |
| Approbations requises | 1 (propriétaire de code, via CODEOWNERS) ; les approbations sont annulées par un nouveau push |
| Checks requis avant fusion | **Garde données confidentielles**, **Détection de secrets** (bloquants) ; *Lint*, *Tests* et *CodeQL* requis dès qu'ils sont stabilisés |
| Branche à jour avant fusion | Oui (*Require branches to be up to date*) |
| Historique linéaire | Oui : aucun commit de fusion sur `main` |
| Méthode de fusion | **Squash** uniquement ; *merge commit* et *rebase merge* désactivés |
| Conversations résolues | Obligatoires avant fusion |
| Force-push et suppression | Interdits |
| Commits signés | Recommandé (clé GPG ou SSH) |

Les **tags** `v*` sont protégés par une règle d'ensemble (*ruleset*) : seuls les mainteneurs peuvent les créer, et ils ne peuvent être ni supprimés ni déplacés.

## 3. Conventions

### 3.1 Conventional Commits

Le titre de la PR devient le message du commit *squash* et suit le format `type(portée): description` à l'impératif, en français.

| Type | Usage | Effet SemVer |
|---|---|---|
| `feat` | nouvelle fonctionnalité | MINEUR |
| `fix` | correction | CORRECTIF |
| `perf`, `refactor` | performance, restructuration sans effet fonctionnel | CORRECTIF / aucun |
| `docs`, `test`, `ci`, `build`, `chore` | documentation, tests, pipelines, packaging, maintenance | aucun |
| `feat!` ou pied `BREAKING CHANGE:` | rupture de compatibilité : format de base, API, structure de l'espace | MAJEUR |

Portées usuelles : `import`, `ocr`, `moteur`, `api`, `ui`, `rapports`, `espace`, `maj`, `mcp`, `packaging`, `docs`.
Exemple : `feat(moteur): garde anti-doublon C11 sur les correspondances hors fenêtre`.

### 3.2 Versionnement sémantique (SemVer)

`MAJEUR.MINEUR.CORRECTIF`, avec une source unique : `facil_rappro.__version__`. Elle est lue par `pyproject.toml` (version dynamique), par l'installateur (`/DVersion=`) et par le manifeste `.mcpb`. Le tag `vX.Y.Z` doit correspondre exactement à cette version, ce que vérifie le workflow de release. Le module de mise à jour compare les versions numériquement, partie par partie (`mises_a_jour._tuple`).

### 3.3 CODEOWNERS, modèles et revue

- `.github/CODEOWNERS` : `* @KouemouSah`. Toute PR demande la revue du propriétaire.
- `.github/pull_request_template.md` : objet, type, liste de vérification. On y coche notamment : aucune donnée réelle ni secret dans le diff, tests ajoutés, documentation mise à jour.
- `.github/ISSUE_TEMPLATE/` : formulaires *bug* et *feature*. Les issues vierges sont désactivées.
- **Définition de prêt à fusionner** : CI verte, une approbation, documentation mise à jour dans `docs/` si le comportement change (« une seule source par fait »).

### 3.4 Sécurité de la chaîne logicielle

| Mécanisme | Réglage |
|---|---|
| **Dependabot** (`.github/dependabot.yml`) | Mises à jour hebdomadaires des actions GitHub (étiquette `type:dependencies`). À étendre à l'écosystème `pip`. |
| **Alertes Dependabot** | Activées sur les vulnérabilités connues des dépendances |
| **Secret scanning + push protection** | Activés : un push contenant un secret reconnu est refusé par GitHub |
| **Gitleaks** en CI | Analyse de tout l'historique (`fetch-depth: 0`) à chaque PR |
| **CodeQL** | Analyse statique Python et JavaScript (§ 4.2) |
| **Signalement de vulnérabilité** | Privé, via *Security → Report a vulnerability* (`SECURITY.md`) |
| **Permissions des workflows** | `contents: read` par défaut ; `contents: write` uniquement pour la release, `pages: write` et `id-token: write` uniquement pour Pages |
| **Actions tierces** | Versions majeures épinglées (`@v4`…). L'épinglage par SHA est recommandé pour les actions de publication. |

## 4. Pipelines

```mermaid
flowchart LR
  subgraph PR["Pull Request / push sur main, develop"]
    direction TB
    A1["Garde données<br/>confidentielles"]
    A2["Détection de secrets<br/>(gitleaks)"]
    A3["Lint (ruff)"]
    A4["Tests pytest + couverture<br/>Ubuntu · Windows"]
    A5["CodeQL<br/>Python · JavaScript"]
    A3 --> A4
  end
  subgraph TAG["Tag vX.Y.Z sur main"]
    direction TB
    R0["Vérifier tag = __version__"] --> R1["Construire l'aide<br/>(MkDocs → aide/)"]
    R1 --> R2["PyInstaller<br/>Facil_Rappro + Facil_Rappro_MCP"]
    R2 --> R3["Inno Setup<br/>Facil_Rappro_Setup_X.Y.Z.exe"]
    R2 --> R4["Paquet .mcpb<br/>manifest + serveur MCP"]
    R3 --> R5["GitHub Release<br/>notes + artefacts + SHA-256"]
    R4 --> R5
  end
  subgraph PAGES["Push sur main (docs/, web/)"]
    direction TB
    P1["scripts/construire_site.py"] --> P2["site/ : accueil,<br/>documentation/, demo/"]
    P2 --> P3["Déploiement<br/>GitHub Pages"]
  end
  PR -- "squash merge" --> TAG
  PR -- "squash merge" --> PAGES
  R5 -. "api.github.com/…/releases/latest" .-> U["Postes clients :<br/>mise à jour proposée"]
```

### 4.1 `ci.yml` — intégration continue

Déclencheurs : toute `pull_request`, et `push` sur `main` seulement (depuis la 1.2.3 : une PR fusionnée dans `develop` a déjà été testée, elle n'est pas retestée). Permissions : `contents: read`. Concurrence : une exécution par référence, la précédente est annulée.

**Sobriété (1.2.3).** Le job *Code modifié ?* saute les tests d'une PR qui ne touche que la documentation (`docs/`, `mkdocs*.yml`, fichiers `.md` de la racine). Les tests Windows ne tournent que pour une version (PR vers `main`, `push` sur `main`) ; les PR de fonctionnalité vers `develop` sont testées sous Ubuntu. CodeQL tourne sur les PR vers `main`, sur `main` et chaque semaine. Les deux contrôles exigés par la protection des branches (données confidentielles, secrets) tournent toujours. Le dépôt étant public, les minutes Actions sur exécuteurs standard ne sont pas décomptées : le gain porte sur le temps d'attente. Les artefacts de couverture sont conservés 7 jours.

| Job (nom affiché) | Rôle | Détail |
|---|---|---|
| **Garde données confidentielles** | Bloquer toute pièce réelle | `git ls-files` filtré sur `\.(pdf|xlsx?|csv|ofx|qif|mt940|sta)$`, en excluant `tests/fixtures/`. Échec si un fichier est trouvé. |
| **Détection de secrets** | Bloquer tout secret | `gitleaks/gitleaks-action@v2` sur l'historique complet |
| **Lint** | Qualité du code | `ruff check` (règles E, F, W, I, B, UP, SIM ; lignes de 110 caractères) et `ruff format --check` |
| **Tests** | Non-régression | `ubuntu-latest` (plus `windows-latest` pour une version), Python 3.12 ; `pip install -e .[dev,ocr,mcp]` ; `pytest -m "not e2e and not donnees_reelles" --cov=facil_rappro --cov-report=xml` ; rapport de couverture en artefact. Les tests OCR tournent sur les fixtures scannées **fictives**. |
| *E2E (optionnel)* | Parcours de l'interface | `playwright install chromium`, puis `pytest -m e2e` : il lance l'application réelle sur un espace temporaire |

Les tests marqués `donnees_reelles` sont **ignorés automatiquement** en CI, car le dossier `datas/` est absent.

### 4.2 `codeql.yml` — analyse de sécurité

- Déclencheurs : PR et push sur `main`/`develop`, plus une exécution hebdomadaire planifiée.
- Langages : `python` et `javascript`, l'interface `web/app.js` étant sans build.
- Requêtes : `security-and-quality`. Les résultats apparaissent dans *Security → Code scanning*.
- Permissions : `security-events: write`, `contents: read`.

### 4.3 `release.yml` — publication d'une version

Déclencheur : `push` d'un tag `v*.*.*`. Exécution sur **`windows-latest`**.

1. **Contrôle** : le tag `vX.Y.Z` doit être égal à `facil_rappro.__version__`, sinon échec.
2. **Environnement** : Python 3.12, puis `pip install -e .[ocr,mcp] pyinstaller mkdocs-material`.
3. **Aide intégrée** : `mkdocs build --strict -d aide`. Le site est embarqué dans l'exécutable et servi sous `/aide`.
4. **Exécutables** : `pyinstaller packaging/facil_rappro.spec --noconfirm` produit deux dossiers.
    - `dist/Facil_Rappro/` : l'application, fenêtrée, sans console.
    - `dist/Facil_Rappro_MCP/` : le serveur MCP de l'extension, avec console, en stdio.

    Les modèles RapidOCR sont embarqués : aucun téléchargement à l'exécution.
5. **Installateur** : `ISCC.exe /DVersion=X.Y.Z packaging\installateur.iss` produit `dist/Facil_Rappro_Setup_X.Y.Z.exe`. Inno Setup 6 est présent sur les images `windows-latest`, ou installé par `choco install innosetup`.
6. **Extension Claude** : assemblage de `packaging/mcpb/manifest.json`, de `icon.png` et de `server/Facil_Rappro_MCP.exe` avec ses dépendances, en une archive `facil-rappro-X.Y.Z.mcpb`. La version du manifeste est alignée sur le tag.
7. **Empreintes** : `SHA256SUMS.txt` pour tous les artefacts.
8. **Publication** : GitHub Release avec notes générées depuis les Conventional Commits, et artefacts `.exe`, `.mcpb` et `SHA256SUMS.txt`. Permission `contents: write`.

Le module de mise à jour de l'application retient le **premier asset `.exe`** de la dernière release. Une release ne doit donc contenir qu'un seul installateur.

!!! warning "Signature de code"
    Tant que l'installateur n'est pas signé (certificat Authenticode), Windows SmartScreen affiche un avertissement au premier lancement. La signature doit s'insérer entre les étapes 5 et 7, avec le certificat stocké en secret chiffré de l'environnement `release` et une approbation manuelle. Elle est recommandée avant toute diffusion hors pilote (voir [business case, R-5](04-business-case.md#6-risques)).

### 4.4 `pages.yml` — site de documentation et démo

- Déclencheurs : `push` sur `main` touchant `docs/**`, `mkdocs.yml`, `src/facil_rappro/web/**` ou `scripts/construire_site.py`, plus un déclenchement manuel.
- Construction : `python scripts/construire_site.py` produit `site/`.
    - `site/index.html` : page d'accueil.
    - `site/documentation/` : ce site MkDocs, construit en `--strict`.
    - `site/demo/` : l'interface réelle, dont l'API est simulée par un `demo.js` généré. Les données sont **fictives** et calculées par le vrai moteur sur `tests/fixtures`.
- Déploiement : `actions/upload-pages-artifact`, puis `actions/deploy-pages`. Permissions `pages: write` et `id-token: write`, environnement `github-pages`.
- URL : <https://kouemousah.github.io/Facil_Rappro/>, avec la documentation sous `/documentation/` et la démo sous `/demo/`.

## 5. Environnements GitHub

| Environnement | Usage | Protection |
|---|---|---|
| `github-pages` | Déploiement du site | Branche `main` uniquement |
| `release` | Publication des versions, secrets de signature | Tags `v*` uniquement ; approbation d'un mainteneur recommandée |

## 6. Procédure de release (résumé)

1. Créer `release/X.Y.Z` depuis `develop` ; mettre à jour `__version__` et les notes de version.
2. Ouvrir une PR vers `main` ; obtenir la CI verte et une approbation ; fusionner en squash.
3. Taguer : `git tag -s vX.Y.Z -m "Facil_Rappro X.Y.Z" && git push origin vX.Y.Z`.
4. Vérifier la release produite : installateur, `.mcpb`, empreintes. Tester l'installation sur un poste Windows propre.
5. Reporter `main` dans `develop`.

Un hotfix suit le même chemin depuis `hotfix/X.Y.Z`, créé à partir de `main`.

!!! note "État de mise en œuvre"
    Cette politique décrit la cible. Les réglages de dépôt (protections, rulesets, secret scanning, environnements) se configurent dans *Settings* et ne sont pas visibles dans le code. Leur application est vérifiée lors de la revue de jalon J4 du [plan d'implémentation](08-plan-implementation.md).

## Procédure de publication d'une version (retour d'expérience v1.0.0)

Les fusions se font uniquement en *squash* et l'historique est linéaire. Après la première release, `main` et `develop` ne partagent donc plus de commit : une PR directe `develop → main` est en conflit. La procédure retenue est la suivante :

Avant tout, sur `develop`, une seule commande met la version à jour partout (code, installateur, manifeste `.mcpb`, sites, liens de téléchargement du README) :

```bash
python scripts/changer_version.py X.Y.Z   # puis commit « chore: version X.Y.Z » sur develop
```

```bash
git fetch origin
git checkout -b release/X.Y.Z origin/main
git checkout origin/develop -- .        # arborescence exacte de develop
git commit -m "release: vX.Y.Z"
git push -u origin release/X.Y.Z        # PR release/X.Y.Z → main, checks verts, squash
git checkout main && git pull && git tag -a vX.Y.Z -m "Easy Rappro X.Y.Z" && git push origin vX.Y.Z
```

Le tag déclenche `release.yml`. Ce workflow refuse un tag différent de `__version__`, puis :

1. relance les tests ;
2. construit l'aide intégrée (`mkdocs-aide.yml` : accueil, guide utilisateur, documentation technique, vidéo et PDF), puis l'exécutable avec PyInstaller ;
3. vérifie que l'exécutable répond (test de fumée) ;
4. produit l'installateur Inno Setup et l'extension `.mcpb`, qui embarquent tous deux le guide utilisateur et la fiche produit en PDF ;
5. publie la release avec `SHA256SUMS.txt`.

Enfin, le test de l'application installée se lance sur un poste Windows :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\e2e_installe.ps1 -Installateur Facil_Rappro_Setup_X.Y.Z.exe
```

