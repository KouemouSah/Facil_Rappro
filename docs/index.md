---
icon: lucide/house
hide:
  - toc
---

<div class="facil-banniere" markdown>
<span class="facil-badge">:lucide-file-check: Documentation · version 1.1.1</span>

# Easy Rappro

<p class="facil-banniere__chapo">Le rapprochement bancaire automatisé, 100 % local. Déposez le relevé de la banque et l'extrait du compte banque de votre comptabilité. Easy Rappro lit les fichiers, même scannés, contrôle les soldes et pointe les opérations. Il explique les écarts et prépare les écritures à passer. Vous vérifiez, vous validez, et les pièces sont classées automatiquement.</p>
</div>

<div class="facil-chiffres">
  <div class="facil-chiffre"><span class="facil-chiffre__icone">:lucide-hourglass:</span><span class="facil-chiffre__valeur">~1 min</span><span class="facil-chiffre__libelle">d'analyse sur le cas pilote, contre plusieurs heures à la main</span></div>
  <div class="facil-chiffre"><span class="facil-chiffre__icone">:lucide-check-check:</span><span class="facil-chiffre__valeur">17 / 17</span><span class="facil-chiffre__libelle">écritures comptables pointées automatiquement</span></div>
  <div class="facil-chiffre"><span class="facil-chiffre__icone">:lucide-search-check:</span><span class="facil-chiffre__valeur">100 %</span><span class="facil-chiffre__libelle">des lignes lues par OCR confirmées par le solde courant</span></div>
  <div class="facil-chiffre"><span class="facil-chiffre__icone">:lucide-shield-check:</span><span class="facil-chiffre__valeur">0</span><span class="facil-chiffre__libelle">donnée comptable envoyée sur Internet</span></div>
</div>

## Accès rapides

<div class="facil-cartes">
  <a class="facil-carte" href="09-guide-utilisateur.html"><span class="facil-carte__icone">:lucide-book-open:</span><span class="facil-carte__titre">Guide utilisateur</span><span class="facil-carte__texte">Installer, déposer, vérifier, valider : le pas à pas, la FAQ et le dépannage.</span><span class="facil-carte__action">Lire :lucide-arrow-right:</span></a>
  <a class="facil-carte facil-carte--nuit" href="../demo/index.html"><span class="facil-carte__icone">:lucide-eye:</span><span class="facil-carte__titre">Démonstration en ligne</span><span class="facil-carte__texte">L'interface réelle sur des données fictives, sans rien installer.</span><span class="facil-carte__action">Essayer :lucide-arrow-right:</span></a>
  <a class="facil-carte facil-carte--clair" href="https://github.com/KouemouSah/Facil_Rappro/releases/latest"><span class="facil-carte__icone">:lucide-download:</span><span class="facil-carte__titre">Télécharger</span><span class="facil-carte__texte">L'installateur Windows de la dernière version publiée (GitHub Releases).</span><span class="facil-carte__action">Télécharger :lucide-arrow-right:</span></a>
  <a class="facil-carte" href="10-documentation-technique.html"><span class="facil-carte__icone">:lucide-code-xml:</span><span class="facil-carte__titre">Documentation technique</span><span class="facil-carte__texte">Architecture, modèle de données, algorithmes, API REST, sécurité, tests.</span><span class="facil-carte__action">Explorer :lucide-arrow-right:</span></a>
</div>

## Le processus en trois actions

<div class="facil-etapes">
  <div class="facil-etape"><span class="facil-etape__icone">:lucide-file-text:</span><span class="facil-etape__titre">1. Déposer</span><span class="facil-etape__texte">Le relevé bancaire et le grand livre du compte banque : PDF (même scanné), Excel, CSV ou OFX.</span><span class="facil-etape__meta">Utilisateur</span></div>
  <span class="facil-etape__fleche" aria-hidden="true">:lucide-arrow-right:</span>
  <div class="facil-etape"><span class="facil-etape__icone">:lucide-bot:</span><span class="facil-etape__titre">Analyse automatique</span><span class="facil-etape__texte">Lecture et OCR, réparation par le solde, contrôles, pointage, classement SYSCOHADA, écritures.</span><span class="facil-etape__meta">Easy Rappro</span></div>
  <span class="facil-etape__fleche" aria-hidden="true">:lucide-arrow-right:</span>
  <div class="facil-etape"><span class="facil-etape__icone">:lucide-user-check:</span><span class="facil-etape__titre">2. Vérifier</span><span class="facil-etape__texte">Synthèse, écarts à traiter, pointage manuel si besoin.</span><span class="facil-etape__meta">Utilisateur</span></div>
  <span class="facil-etape__fleche" aria-hidden="true">:lucide-arrow-right:</span>
  <div class="facil-etape"><span class="facil-etape__icone">:lucide-file-check:</span><span class="facil-etape__titre">3. Valider</span><span class="facil-etape__texte">Excel, PDF signable, CSV d'import ; pièces rangées dans 2_TRAITES.</span><span class="facil-etape__meta">Utilisateur</span></div>
</div>

## Les documents

| # | Document | Contenu |
|---|---|---|
| 00 | [Brief initial](00-brief-initial.md) | La demande du client, telle que formulée |
| 01 | [Cadrage](01-cadrage.md) | Reformulation, objectifs, livrables, décisions : **le document de référence** |
| 02 | [PRD](02-prd.md) | Problème, personas, user stories, exigences numérotées, hors périmètre, métriques |
| 03 | [Processus BPMN](03-bpmn.md) | Processus AS-IS (manuel) et TO-BE (automatisé), couloirs, événements, passerelles |
| 04 | [Business case](04-business-case.md) | Coûts, gains de temps (hypothèses explicites), ROI, risques, options, recommandation |
| 05 | [Spécifications des workflows](05-specifications-workflows.md) | Règles de gestion RG-xx, contrôles C1–C11, pointage, classement, cycle de vie, archivage |
| 06 | [Politique GitHub et CI/CD](06-politique-github-cicd.md) | Branches, protections, conventions, pipelines CI, CodeQL, release, Pages |
| 07 | [Configuration de l'environnement](07-configuration-environnement.md) | Poste développeur, variables d'environnement, build de l'installateur, poste utilisateur |
| 08 | [Plan d'implémentation](08-plan-implementation.md) | Lots, jalons, sprints, critères de fin, RACI, risques — v1 puis v2 (extension Claude) |
| 09 | [Guide utilisateur](09-guide-utilisateur.md) | Le pas à pas complet, aussi intégré à l'application (menu Aide) |
| 10 | [Documentation technique](10-documentation-technique.md) | Architecture, modèle de données, import, moteur, API, sécurité, tests, MCP v2 |
| 11 | [Dossier de compétences](11-dossier-competences.md) | Concepts mobilisés et acquis du projet |
| 12 | [Pitch STAR et IMRAD](12-pitch.md) | Le projet raconté en deux formats |

!!! note "Règles de cette documentation"
    - **Une seule source par fait.** Un document renvoie à un autre ; il ne le recopie pas. Les règles de gestion sont définies dans les [spécifications](05-specifications-workflows.md), l'API dans la [documentation technique](10-documentation-technique.md).
    - **Ce qui est affirmé sur le fonctionnement est vérifié dans le code** (`src/facil_rappro/`, version 1.0.0). Les écarts entre le cadrage et le code sont signalés là où ils se trouvent.
    - **Ce qui n'est pas mesuré est marqué *hypothèse*.** C'est le cas, en particulier, des gains de temps du business case hors cas pilote.
    - **Confidentialité.** Le dépôt est public : aucune pièce du client n'y figure. Les seuls chiffres cités sont les totaux du cas pilote, validés par l'application.

<p class="muet">Éditeur : <b>Studio Facil par Emac SAH</b> · © 2026 · emacsah.com · sah@emacsah.com · +33 6 99 33 12 30. Code source : <a href="https://github.com/KouemouSah/Facil_Rappro">github.com/KouemouSah/Facil_Rappro</a>.</p>
