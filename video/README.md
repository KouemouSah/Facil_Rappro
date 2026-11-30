# Vidéo de démonstration — Easy Rappro by Facil

Projet [Remotion](https://www.remotion.dev) (React) qui produit `docs/assets/video/easy-rappro-demo.mp4`
(1920 × 1080, 30 i/s, ~50 s, H.264, sans son) et son affiche `easy-rappro-demo.jpg`, intégrées à l'aide.

| Scène | Durée | Contenu |
|---|---|---|
| TitleCard | 4 s | Logo, « Easy Rappro by Facil », promesse |
| Deposer | 7 s | Étape 1 : dépôt des fichiers, analyse automatique |
| Verifier | 13 s | Étape 2 : synthèse équilibrée, écarts classés, écritures proposées |
| Valider | 9 s | Étape 3 : validation, livrables et archivage |
| IconStrike | 6,7 s | Les cinq atouts (pictogrammes Lucide) |
| ReelFeed | 5,7 s | Fil des livrables : PDF, Excel, CSV |
| Preuves | 3,7 s | Chiffres du cas pilote (seuls chiffres publiés) |
| CarteFin | 5 s | Éditeur : Studio Facil par Emac SAH |

Les transitions (15 images) se chevauchent : durée totale 1 515 images.

## Captures

Regénérer : `.venv/bin/python video/scripts/captures.py /tmp/espace_demo` depuis la racine du dépôt (écrit des PNG, à convertir en JPG).

`public/captures/` contient des captures de l'application sur le jeu de données **fictif**
(`tests/fixtures/`, société « DEMO INDUSTRIES SARL »), en 1440 × 900 ×2. Le chemin de l'espace de
travail y est remplacé à l'affichage par un chemin Windows type. Les refaire après un changement
d'interface, puis re-rendre.

## Rendre

```bash
cd video
npm ci
npm run render    # MP4 + faststart dans docs/assets/video/
npm run poster    # affiche JPG
npx remotion studio   # prévisualisation interactive
```

Sous WSL, le navigateur headless de Remotion a besoin de bibliothèques système (libnspr4, libnss3…) :
installez-les (`sudo apt install libnss3`) ou exportez `LD_LIBRARY_PATH` vers des bibliothèques extraites.
