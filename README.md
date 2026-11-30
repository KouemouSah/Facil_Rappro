<p align="center"><img src="assets/branding/logo-editeur.png" alt="FACIL" width="300"></p>

<h1 align="center">Facil_Rappro</h1>
<p align="center"><b>Le rapprochement bancaire automatisé, 100 % local.</b><br>
Lecture des relevés (même scannés) · pointage · explication des écarts · écritures · états PDF et Excel à votre image.</p>

<p align="center">
  <a href="https://github.com/KouemouSah/Facil_Rappro/actions/workflows/ci.yml"><img src="https://github.com/KouemouSah/Facil_Rappro/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/KouemouSah/Facil_Rappro/actions/workflows/codeql.yml"><img src="https://github.com/KouemouSah/Facil_Rappro/actions/workflows/codeql.yml/badge.svg?branch=main" alt="CodeQL"></a>
  <a href="https://github.com/KouemouSah/Facil_Rappro/releases/latest"><img src="https://img.shields.io/github/v/release/KouemouSah/Facil_Rappro?label=version" alt="Version"></a>
</p>

<p align="center">
  <a href="https://kouemousah.github.io/Facil_Rappro/demo/">▶ Démo en ligne</a> ·
  <a href="https://kouemousah.github.io/Facil_Rappro/documentation/">Documentation</a> ·
  <a href="https://github.com/KouemouSah/Facil_Rappro/releases/latest">Télécharger pour Windows</a>
</p>

## Ce que fait Facil_Rappro

| Étape | Automatique | L'utilisateur |
|---|---|---|
| **Déposer** | Crée l'espace `Documents\Facil_Rappro` et ses dossiers ; détecte les nouveaux fichiers | dépose le relevé bancaire et l'extrait comptable (PDF, PDF scanné, Excel, CSV, OFX) |
| **Analyser** | OCR local, reconstruction des tableaux, contrôle de chaque ligne par le solde courant, appariement banque ↔ comptabilité, pointage (1↔1, n↔1, arrondis), classement des écarts (SYSCOHADA), 11 contrôles d'expert | — |
| **Vérifier** | Synthèse expliquée, état de rapprochement, écritures proposées | ajuste si besoin : pointer/dépointer, reclasser, compte (autocomplétion) |
| **Valider** | PDF signable + Excel + CSV d'import, archivage dans `2_TRAITES\<compte>\<période>` avec journal d'audit et empreintes SHA-256 | un clic |

**Confidentialité** : aucune donnée ne quitte le poste. Serveur sur `127.0.0.1` uniquement, OCR embarqué, aucune télémétrie. Seule la vérification des mises à jour interroge l'API publique des releases GitHub.

**v2 — extension Claude (`.mcpb`)** : la commande « rapprochement » dans Claude Desktop pilote l'outil ; Claude supervise le processus et l'application des règles **sans jamais lire les données** — ses outils ne renvoient que des indicateurs agrégés (testé : `tests/test_mcp.py`).

## Installation (utilisateur)
Télécharger `Facil_Rappro_Setup_x.y.z.exe` depuis les [releases](https://github.com/KouemouSah/Facil_Rappro/releases/latest) et l'exécuter (aucun droit administrateur requis). Les mises à jour sont proposées automatiquement.

## Développement
```bash
python -m venv .venv && . .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -e ".[dev,ocr,mcp]"
python tests/fixtures/generer.py                  # jeu de données FICTIF
pytest                                            # unitaires, API, OCR, MCP, E2E Playwright
facil-rappro --espace ./espace_dev                # lance l'application
```
Construction de l'installateur : voir [docs/07-configuration-environnement.md](docs/07-configuration-environnement.md). Politique de contribution : [CONTRIBUTING.md](CONTRIBUTING.md).

## Structure
```
src/facil_rappro/   importers/ (PDF, OCR, CSV, Excel, OFX) · moteur.py · rapports.py · api.py · web/ · mcp_serveur.py
tests/              unitaires, API, MCP, E2E ; fixtures/ = données fictives uniquement
packaging/          PyInstaller, Inno Setup, manifeste .mcpb
docs/               cadrage, PRD, BPMN, business case, spécifications, CI/CD, guides, pitch
```

## Éditeur
© 2026 **FACIL — Emac SAH**, AI Solutions Architect. Tous droits réservés — voir [LICENSE](LICENSE).
