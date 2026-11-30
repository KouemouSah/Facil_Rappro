# Pitch du projet — versions STAR et IMRAD

<span class="statut statut--valide">validé</span> · version 1.0 · novembre 2026

!!! abstract "En une phrase"
    **Facil_Rappro** est un expert-comptable du rapprochement bancaire installé sur le poste. Il lit les relevés, même scannés, pointe, explique et prépare les écritures en environ une minute, sans qu'aucune donnée ne quitte l'ordinateur.

## Version STAR

*Situation, Tâche, Action, Résultat.* C'est le format d'un entretien ou d'une présentation de réalisation.

### Situation

Chez notre client pilote, une société industrielle de la zone CEMAC équipée de Sage X3, le rapprochement bancaire se fait **à la main**. Le comptable imprime le relevé et le grand livre, pointe au surligneur, recopie un état dans un tableur, puis saisit les écritures. Pour un seul compte et un trimestre, cela représente 29 opérations bancaires, 17 écritures et **plusieurs heures** de travail. Les états produits contiennent des dates erronées et un petit écart d'arrondi absorbé sans trace. Le client refuse, par ailleurs, de confier ses données bancaires à un service en ligne.

### Tâche

Concevoir et livrer une application qui :

- automatise le rapprochement de bout en bout, **100 % en local** ;
- lit les pièces telles qu'elles arrivent, scans compris ;
- laisse le comptable vérifier et valider ;
- produit des états à l'identité de l'entreprise et classe les pièces ;
- s'installe sous Windows et se met à jour depuis GitHub.

Une version 2 doit permettre à Claude de **superviser** le processus sans jamais lire les données.

### Action

- **Lecture.** Les PDF texte sont lus directement, les scans par OCR local (RapidOCR) avec redressement et rotation. Les tableaux sont reconstruits par la géométrie. Chaque ligne est **vérifiée par la continuité du solde courant**, qui corrige les erreurs de lecture.
- **Moteur déterministe.**
    - Pointage en trois passes : exact, combinaisons 1↔n, arrondi.
    - Classement SYSCOHADA : frais en 6318, agios en 6745, compte d'attente 4711.
    - Garde anti-doublon et onze contrôles.
    - Explication rédigée et écritures équilibrées.
- **Produit.**
    - Interface web locale en trois actions, dans une fenêtre Edge.
    - Rapports Excel (8 onglets), PDF signable et CSV d'import.
    - Archivage `2_TRAITES` avec journal d'audit et empreintes SHA-256.
    - Report automatique des suspens d'une période à l'autre.
- **Industrialisation.**
    - CI : garde-données, gitleaks, ruff, tests Ubuntu et Windows.
    - Release sur tag : PyInstaller et Inno Setup ; extension `.mcpb`.
    - Documentation et démo publiées sur GitHub Pages.

### Résultat

Sur les pièces réelles du pilote :

- **17 correspondances sur 17** établies automatiquement ;
- les **12 opérations** bancaires non comptabilisées sont classées en frais (6318) et agios (6745), comme l'avait fait le comptable ;
- **100 %** des lignes lues par OCR sont confirmées par le solde courant ;
- le solde rapproché est **identique** à celui de l'état final du comptable ;
- l'écart résiduel, inférieur à 1 XAF, est cette fois **tracé et expliqué** : il est hérité de l'ouverture.

Le temps d'analyse passe de **plusieurs heures à environ une minute**. Le comptable ne garde que la revue et la validation.

## Version IMRAD

*Introduction, Méthodes, Résultats, Discussion.* C'est le format d'un article ou d'un rapport technique.

### Introduction

Le rapprochement bancaire est un contrôle fondamental de la trésorerie. Il est encore largement manuel dans les PME et ETI d'Afrique centrale. Les outils existants sont de deux sortes :

- les modules d'ERP, qui exigent des relevés électroniques normalisés, rarement fournis par les banques de la zone ;
- les services en ligne, qui exigent de transférer des données sensibles.

**Question de recherche appliquée** : peut-on automatiser le rapprochement à partir des pièces telles qu'elles sont réellement reçues (PDF scannés compris), sans aucun traitement distant, avec une fiabilité suffisante pour que le comptable n'ait plus qu'à valider ?

### Méthodes

- **Corpus.** Un cas pilote réel (un compte, un trimestre ; relevé scanné et grand livre Sage X3 dans un même PDF), complété par un jeu **fictif** généré (CSV, XLSX, PDF texte et PDF scanné). Le jeu fictif couvre les cas types : correspondances exactes, remise n↔1, frais, agios, chèque en suspens, virement non identifié.
- **Lecture.** Extraction des mots positionnés (PyMuPDF), ou OCR RapidOCR à 200 DPI avec correction d'inclinaison et d'orientation. Reconstruction du tableau par détection d'en-tête et affectation géométrique. Puis **réparation par contrainte** : `solde(i) = solde(i−1) + flux(i)`, à 0,01 près.
- **Appariement.** Convention de signe unique (« flux »). Trois passes :
    1. 1↔1 exact, glouton sur un score combinant écart de dates, références communes et similarité de libellés ;
    2. sommes de sous-ensembles bornées (pool de 16, taille 4) ;
    3. 1↔1 à la tolérance d'arrondi.
- **Classement et contrôle.** Règles ordonnées par expressions régulières (SYSCOHADA). Garde anti-doublon pour les montants égaux hors fenêtre. Contrôles de continuité, de cohérence, de période, de doublons, d'équilibre, d'ancienneté et d'imputation.
- **Évaluation.** Comparaison avec le rapprochement établi à la main par le comptable : correspondances, écritures, solde rapproché. Les critères sont automatisés dans un test, exécuté hors CI parce que les pièces sont confidentielles.

### Résultats

| Indicateur | Résultat |
|---|---|
| Lignes reconnues (banque / comptabilité) | 29 / 17, conformes aux pièces |
| Lignes OCR confirmées par le solde courant | 100 % |
| Correspondances automatiques | 17 (toutes les écritures comptables) |
| Opérations bancaires non comptabilisées | 12, classées en 6318 et 6745 comme par le comptable |
| Solde rapproché | Identique à l'état final du comptable |
| Écart résiduel | < 1 XAF, hérité de l'ouverture (décimales en devise sans décimales), tracé |
| Temps d'analyse | ~1 min, contre plusieurs heures à la main |
| Données transmises hors du poste | Aucune |

Sur le jeu fictif, le rapprochement est équilibré à zéro, et le prototype MCP ne laisse fuiter **aucun** libellé, montant ni numéro de compte vers le modèle (test automatisé).

### Discussion

La **redondance du relevé** (le solde courant) transforme l'OCR, intrinsèquement faillible, en lecture vérifiée. C'est l'apport principal : la fiabilité ne dépend plus de la qualité perçue du scan, mais d'une contrainte comptable vérifiable.

L'approche déterministe rend chaque décision explicable : motif de pointage, règle appliquée, contrôle. C'est une condition de l'acceptation par un auditeur.

**Limites.**

- La validation porte sur **un seul** cas réel. Les gabarits d'autres banques restent à éprouver.
- Un relevé sans solde courant n'est contrôlé que globalement.
- Une seule tolérance d'arrondi s'applique à toutes les devises.
- Le format XLS ancien n'est pas lu.
- Certains verrous (confirmation des anomalies, immuabilité d'un état validé, protection CSRF) restent à appliquer côté serveur.

**Perspectives.**

- Pilote sur deux clôtures successives, pour valider le report des suspens.
- Formats bancaires structurés (MT940, CAMT.053).
- Signature de l'installateur.
- Diffusion de l'extension Claude, où l'IA joue un rôle de **superviseur sans accès aux données**, un modèle transposable à d'autres processus comptables sensibles.
