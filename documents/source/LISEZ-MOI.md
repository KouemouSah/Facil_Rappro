# Sources des documents livrés avec Easy Rappro by Facil

Produits avec le plugin **documents-pro** (thème `facil`, surchargé par `theme.yaml`) :

| Livrable | Source | Pages |
|---|---|---|
| `../Easy_Rappro_Guide_utilisateur.pdf` | `guide-utilisateur.yaml` (d'après `docs/09-guide-utilisateur.md`) | 15 |
| `../Easy_Rappro_Fiche_commerciale.pdf` | `fiche-commerciale.yaml` (rendu `UNE_PAGE=1`) | 1 |

- `captures/` : captures de l'application sur le jeu **fictif** (DEMO INDUSTRIES SARL, `tests/fixtures`) ;
  `captures.yaml` les recadre dans `prepa/`.
- Les `.docx` sont les sources modifiables ; les PDF sont exportés par **Word** (polices incorporées).
- `construire_wsl_word.py` : lanceur utilisé sous WSL. Il délègue l'export PDF à Word sous Windows,
  renomme les libellés de couverture (« Éditeur », « Pour »), le titre du sommaire, et, avec `UNE_PAGE=1`,
  supprime couverture et page de fin pour la fiche d'une page. Sous Windows natif, `generer.py` suffit
  pour le guide.

```bash
python construire_wsl_word.py captures captures.yaml -o prepa
python construire_wsl_word.py construire guide-utilisateur.yaml -o sortie
UNE_PAGE=1 python construire_wsl_word.py construire fiche-commerciale.yaml -o sortie
cp sortie/*.pdf ..
```

> Les PDF publiés sont versionnés à un seul endroit : `docs/assets/documents/` (aide intégrée, site, installateur et extension `.mcpb` les prennent là). Après une reconstruction, copiez-y les deux PDF.
