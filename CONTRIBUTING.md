# Contribuer

## Branches (GitFlow allégé)
- `main` : production, protégée, alimentée uniquement par Pull Request.
- `develop` : intégration.
- `feature/<ticket>-<sujet>`, `fix/<ticket>-<sujet>`, `release/x.y.z`, `hotfix/x.y.z`.

## Commits — Conventional Commits
`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `ci:`, `chore:` (ex. `feat(matching): rapprochement par montant et date`).

## Pull Requests
- CI verte obligatoire (garde-données, détection de secrets, tests).
- Fusion en *squash*. La branche est supprimée après fusion.
- Versionnement SemVer, tag `vX.Y.Z` = release.
