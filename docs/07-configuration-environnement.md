# Configuration de l'environnement

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

## 1. Poste de développement

### 1.1 Prérequis

| Outil | Version | Usage |
|---|---|---|
| Python | **3.12** (minimum 3.11, `requires-python = ">=3.11"`) | Langage unique du cœur, de l'API et du serveur MCP |
| Git | ≥ 2.40 | Gestion de version, Conventional Commits |
| Un navigateur Chromium (Edge ou Chrome) | récent | Fenêtre d'application `--app` ; tests Playwright |
| Inno Setup 6 | 6.2+ | Installateur Windows ; Windows uniquement, optionnel en développement |
| Système | Windows 10/11, Linux ou macOS | Le développement et les tests fonctionnent partout ; le packaging se fait sous Windows |

### 1.2 Installation

```bash
git clone https://github.com/KouemouSah/Facil_Rappro.git
cd Facil_Rappro
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux/macOS : source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev,ocr]"            # + ",mcp" pour le serveur MCP de la v2
playwright install chromium           # tests de bout en bout (facultatif)
```

| Extra | Paquets | Rôle |
|---|---|---|
| *(base)* | `fastapi`, `uvicorn`, `python-multipart`, `pymupdf`, `openpyxl`, `reportlab`, `rapidfuzz` | API, lecture PDF/Excel, rapports, similarité de libellés |
| `ocr` | `rapidocr-onnxruntime` | OCR local (modèles ONNX embarqués, aucun appel réseau) |
| `mcp` | `mcp>=1.2,<3` | Serveur MCP de l'extension Claude (v2) |
| `dev` | `pytest`, `pytest-cov`, `httpx`, `ruff`, `playwright`, `pytest-playwright` | Tests, couverture, lint, bout en bout |

### 1.3 Lancer l'application depuis les sources

```bash
facil-rappro                                # point d'entrée console (launcher.main)
python -m facil_rappro.launcher --espace ./espace-dev --port 8800 --permanent
```

| Option | Effet |
|---|---|
| `--port N` | Port préféré (8765 par défaut). S'il est occupé par une autre application, un port libre est choisi. Si Facil_Rappro y répond déjà, la fenêtre existante est simplement rouverte. |
| `--espace CHEMIN` | Dossier de l'espace de travail |
| `--sans-fenetre` | Serveur seul, sans ouvrir l'interface |
| `--permanent` | Ne pas s'arrêter quand l'interface est fermée. Par défaut, l'arrêt a lieu 20 s après la fermeture de la fenêtre (adieu `POST /api/au-revoir`), ou après 12 h sans aucune requête. |
| `--version` | Affiche la version |

L'API documentée (Swagger) est servie sur `http://127.0.0.1:<port>/api/docs`.

### 1.4 Qualité et tests

```bash
ruff check src tests && ruff format --check src tests
pytest                                     # tous les tests non marqués comme exclus
pytest -m "not e2e and not donnees_reelles" --cov=facil_rappro --cov-report=term-missing
pytest -m ocr                              # nécessite l'extra ocr
pytest -m e2e                              # Playwright : lance l'application réelle sur un espace temporaire
FACIL_RAPPRO_URL=http://127.0.0.1:8765 pytest -m e2e   # cible une application déjà installée
python tests/fixtures/generer.py           # régénère le jeu de données FICTIF (CSV, XLSX, PDF texte et scanné)
```

| Marqueur | Signification |
|---|---|
| `donnees_reelles` | Pièces réelles du pilote, dans `datas/`, **jamais versionné** ; ignoré automatiquement si le dossier est absent |
| `ocr` | Requiert RapidOCR |
| `e2e` | Parcours de bout en bout Playwright |

### 1.5 Documentation

```bash
pip install mkdocs-material
mkdocs serve                     # http://127.0.0.1:8000, rechargement à chaud
mkdocs build --strict            # zéro avertissement exigé ; sortie dans site/ (ignoré par Git)
python scripts/construire_site.py   # site GitHub Pages complet : accueil + documentation/ + demo/
```

Le thème (charte FACIL, icônes Lucide, Mermaid hors ligne) se trouve dans `docs/overrides/` et `docs/assets/`. Les hooks MkDocs de `docs/overrides/hooks.py` incrustent les icônes, rendent les diagrammes agrandissables et localisent le script hors ligne de la recherche.

## 2. Variables d'environnement

| Variable | Défaut | Effet | Lue par |
|---|---|---|---|
| `FACIL_RAPPRO_ESPACE` | `Documents\Facil_Rappro`, dossier « Documents » résolu par l'API Windows `SHGetFolderPathW` | Emplacement de l'espace de travail | `espace.racine_par_defaut`, serveur MCP |
| `FACIL_RAPPRO_PORT` | `8765` | Port préféré du serveur local | `launcher.main` |
| `FACIL_RAPPRO_SANS_MAJ` | *(absente)* | Toute valeur non vide désactive la vérification des mises à jour, et donc tout accès réseau | `mises_a_jour.verifier` |
| `FACIL_RAPPRO_SANS_FENETRE` | *(absente)* | N'ouvre pas de fenêtre de navigateur ; le serveur démarre quand même | `launcher.ouvrir_fenetre` |
| `FACIL_RAPPRO_URL` | *(absente)* | Tests e2e : URL d'une application déjà lancée | `tests/e2e` |
| `LOCALAPPDATA` | système | Journal de l'exécutable fenêtré : `%LOCALAPPDATA%\Facil_Rappro\facil_rappro.log` | `launcher.main` |
| `USERNAME` | système | Valideur par défaut si aucun nom n'est saisi | `api.valider` |

!!! tip "Poste en environnement sensible"
    Pour un poste qui ne doit faire **aucun** accès réseau, définir `FACIL_RAPPRO_SANS_MAJ=1` au niveau utilisateur ou par GPO. Les mises à jour se font alors en redistribuant l'installateur.

## 3. Construire l'installateur en local (Windows)

```powershell
# Depuis la racine du dépôt, venv activé
pip install -e ".[ocr,mcp]" pyinstaller mkdocs-material
mkdocs build --strict -d aide                        # aide intégrée, servie sous /aide
pyinstaller packaging\facil_rappro.spec --noconfirm   # → dist\Facil_Rappro\ et dist\Facil_Rappro_MCP\
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DVersion=1.0.0 packaging\installateur.iss
# → dist\Facil_Rappro_Setup_1.0.0.exe
```

| Fichier | Rôle |
|---|---|
| `packaging/facil_rappro.spec` | Deux exécutables en mode *onedir*. **Facil_Rappro** (fenêtré, `point_entree_app.py`) et **Facil_Rappro_MCP** (console stdio, `point_entree_mcp.py`). Ils embarquent `web/`, l'aide si `aide/` existe et les modèles RapidOCR. Les imports cachés d'uvicorn et de mcp sont déclarés ; tkinter, matplotlib et IPython sont exclus. Icône `facil_rappro.ico` ; métadonnées dans `version_info.txt`. |
| `packaging/installateur.iss` | Inno Setup 6, assistant moderne en français, x64. **Installation sans droits d'administrateur** (`PrivilegesRequired=lowest`, élévation possible). Il installe dans `{autopf}\Facil_Rappro`, le serveur MCP dans `{app}\mcp`, et crée les raccourcis du menu Démarrer (application et dossier de travail), plus un raccourci Bureau en option. Il pré-crée l'espace `Documents\Facil_Rappro`, ferme et relance l'application lors d'une mise à jour, et l'arrête avant la désinstallation. |
| `packaging/mcpb/manifest.json` | Manifeste de l'extension Claude (v2) |
| `scripts/version_info.py`, `scripts/preparer_icones.py` | Génération des métadonnées de version et des icônes |

!!! note "Désinstallation"
    La désinstallation retire l'application, **pas** l'espace de travail `Documents\Facil_Rappro`. Les rapprochements archivés et la base sont donc conservés. C'est voulu, pour ne jamais détruire de pièces comptables.

## 4. Poste utilisateur

| Élément | Exigence |
|---|---|
| Système | Windows 10 (21H2+) ou Windows 11, 64 bits |
| Navigateur | **Microsoft Edge**, présent par défaut ; à défaut Chrome, puis le navigateur par défaut |
| Droits | Utilisateur standard. Aucun service, aucun port ouvert vers l'extérieur ; le serveur écoute sur `127.0.0.1` uniquement |
| Mémoire / disque | 4 Go de RAM recommandés, car l'OCR charge des modèles ONNX ; environ 400 Mo installés (*hypothèse, à mesurer sur la release*) |
| Réseau | Aucun pour fonctionner ; HTTPS vers `api.github.com` et `github.com` pour les mises à jour seulement |
| Antivirus / SmartScreen | Un installateur non signé peut déclencher un avertissement : voir [politique CI/CD § 4.3](06-politique-github-cicd.md#43-releaseyml-publication-dune-version) |
| Synchronisation OneDrive | Si « Documents » est synchronisé, l'espace de travail l'est aussi. Pour garder les pièces strictement locales, choisir un espace hors OneDrive (`FACIL_RAPPRO_ESPACE`). |

## 5. Structure du dépôt

```text
Facil_Rappro/
├── src/facil_rappro/
│   ├── __init__.py            version, identité de l'éditeur
│   ├── modeles.py             Ligne, Releve, convention de signe « flux », sérialisation JSON
│   ├── texte.py               normalisation, lecture des montants et des dates (FR, tolérant à l'OCR)
│   ├── importers/
│   │   ├── __init__.py        point d'entrée unique : lire_fichier, empreinte SHA-256
│   │   ├── pdf.py             PDF texte et OCR RapidOCR, rotation, redressement
│   │   ├── disposition.py     reconstruction de tableau, en-têtes, métadonnées, réparation par le solde
│   │   └── tableur.py         CSV, XLSX, OFX
│   ├── moteur.py              pointage, classement, état, contrôles, écritures, explication
│   ├── stockage.py            SQLite : paramètres, comptes, cache, sessions
│   ├── espace.py              dossiers, découverte, appariement, archivage
│   ├── rapports.py            Excel (8 onglets), PDF, CSV d'import
│   ├── api.py                 FastAPI (127.0.0.1), routes, service de l'interface et de l'aide
│   ├── launcher.py            serveur + fenêtre Edge --app, arrêt à la fermeture de la fenêtre
│   ├── mises_a_jour.py        releases GitHub
│   ├── mcp_serveur.py         v2 : serveur MCP (outils à retour agrégé)
│   └── web/                   interface : index.html, app.js, styles.css, demo.js, assets/
├── tests/                     test_moteur, test_api, test_mcp, test_donnees_reelles, e2e/, fixtures/ (fictives)
├── packaging/                 spec PyInstaller, script Inno Setup, manifeste mcpb, icônes
├── scripts/                   construire_site.py, version_info.py, preparer_icones.py
├── docs/                      cette documentation (MkDocs), overrides/ (thème), assets/
├── assets/branding/           logo et icône de l'éditeur
├── .github/                   workflows, CODEOWNERS, Dependabot, modèles d'issue et de PR
├── mkdocs.yml · pyproject.toml · README.md · CONTRIBUTING.md · SECURITY.md · LICENSE
└── (ignorés par .gitignore) datas/ references/ .env* site/ dist/ build/   (aide/ : produit de build, à ignorer aussi)
```
