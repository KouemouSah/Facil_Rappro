#Notes 

En pièces jointes, les éléments et étapes pour le rapprochement d'un de nos compte du 01/08/2026   au  31/10/2026....

1- le Doc  1 sur 3  montre les états bruts donc j'ai besoin pour m'assurer que les soldes sont correcte dans le dernier état de rapprochement du 31/07/2026

2- le Doc 2 sur 3 montre le pointage que j'ai fait (Relévé bancaire de la banque et notre compte banque dans nos livres ). Après pointage, les écritures non passés dans ma comptabilité sont surlignées en orange  (agios bancaire ) et en vert (autres frais de transfert). Tu verras l'état de rapprochement fait avec les 02 écritures à passer ( car passées à la banque , mais pas encore dans ma comptabilité : Agios et Autres frais de transfert ).

3 - le Doc 3 sur 3 : Etat de rapprochement final , solde sur le relévé bancaire de la banque = solde de la banque chez nous après passation des deux écritures Agios et Autres frais de transfert

PROBLEMATIQUE :
developper une api web automatisé pour analyser et traiter les rapprochements. A la base les rapprochement sont fait manuellement
- l'application installé doit créer automatiquement et dynamiquement un dossier dans lequel il y aura des sous dossiers pour deposer les releves de banques et les releves extraits depuis le système comptables
- elle doit analyser les fichiers correspondant au dates correspondantes pour effectuer les rapprochement comptable et genrer un rapport detailler de rapprochement que l'utilisateur va utiliser pour valider dans son système comptable
- elle va generer un rapport detaillé explicatif du resultat de rapprochement obtenu

tout cela doit etre entièrement automatisé et dynamique, une fois le travail effectué, elle va présenter via son interface le reultat a l'utilisateur en lui donnant les options de modifier ou ajuster puis valider, une
fois qu'il aura valider elle va produire le fichier excel et pdf de ce qui a été valider puis classer automatiquement les fichiers sources et le fichier de rapprochement dans un dossier traités qu'elle aura crée dynamique pour ainsi laisser dans les dossiers 
sources des fichiers à traiter uniquement ce encore a traiter.

- l'application doit travailler en mode local exclusivement, installable sur pc avec un logo, conçu avec innosetup depuis github
- la version 2 sera un mcpb (extension claude) installable depuis claude desktop ou web paramétrer tel que l'utilisateur va juste lancer la commande rapprochement et l'application va se deployer, créer les dossiers necessaires en local
travailler avec des mcp composer de skills tout en gardant la confidentialités des données sans que ceux-ci ne soient jamais traités par le modèle sur le web, mais le model peut servir en tant qu'agent surperviseur pour s'assurer sans jamais lire les données que le systèmeet l'automatisation fonctionne correctement et que le processus de traiteemnt est correctement appiqué avec les règles
- cela doit travailler comme un super Agent expert comptable dans le domaine de rapprochement et comptabilité d'entreprise.
- l'application doit generer des rapport en application au plugin document pro, on doit povoir personnaliser le nom,logo et adresse de l'entrerpise pour que les rapports portent l'identidié de l'entreprise cliente
- l'identidé de l'editeur doit toujours etre présent dans l'application avec le logo de la marque de l'editeur,elle doit pouvoir faire les mise a automatiquement depuis le repro gthub lorsque la machine sur laquelle elle sera installée est connectée et si il y a des mise a jour


#NOTICE
- les fichiers datas qui vont servir de valider l'application sont dans le dossier datas
- avant de commencer reformule correctement et corrige les Notes puis reecris et réorganise la problématique, ressort les objectifs, les resultats attendus
- Corrige ce qui a été mal formulé ou mal expliqué, complète les élements manquants pour que l'application soit complète
- mon compte github sera connecter, tu vas créer automatiquement le repo puis le configurer au normes d'entreprise avec les workflows CI/CD des pipelines d'entrerpises d'intégration et dpeploiement des grand cabinets d'ingienierie
- Tu vas travailler avec les normes utilises dans le mode d'ingienierie logiciel 
- rediger les documents suivants :
  . PRD
  . BPMN
  . Business Case
  . Specifications workflows process BU
  . Politique Github et Workflows CI/CD
  . Docuemnt de configuration d'environnement
  . Plan d'implementation
  . Documentation utilisateur - Documentation technique developpeur
  . Dossier de compétences concepts et acquis sur le projets
  . pitch de projet version STAR et IMRAD
tu vas creer ses fichiers sous format markdown en ensuite sous format web tel un site web qui sera publié sur github pages, l'idée et la documentation utilisateur doit être intégrée dans l'application comme aide.
- dans le dossier references il y a des plugins personnalisés et un mcpb deja monté.

https://kouemousah.github.io/Facil_Finance/documentation/index.html
https://github.com/KouemouSah/Facil_Finance

installe et configure le plugin document-pro, doc-projet comme source et modèle a utiliser par defaut par claude dans tout les projets, sauf precision speciale de l'utilisateur.

Sois critique, rigoureux, challenge toujours emes suggestions, challenge tes decisions, verifie et passe en revue ton implementation,autocorrige , auto ameliore. 
l'utilisateur doit faire le moins d'action possible, l'interface doit etre moderne et conviviale aisée et facile a prise de main,les données doivent être autocompletion,factorise les fonctionnalités,evites la ressaisie des données.