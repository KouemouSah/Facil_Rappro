; Installateur Windows d'Easy Rappro by Facil — Inno Setup 6
; Le nom technique (Facil_Rappro : exécutable, dossiers, AppId) ne change pas : les mises à jour restent en place.
; Compilation : ISCC.exe /DVersion=1.0.0 packaging\installateur.iss   (après PyInstaller)
#ifndef Version
  #define Version "1.1.1"
#endif
#define Nom "Easy Rappro"
#define NomComplet "Easy Rappro by Facil"
#define Technique "Facil_Rappro"
#define Editeur "Studio Facil par Emac SAH"

[Setup]
AppId={{6C3F2B1E-8A4D-4F7B-9C21-3A5E7D9B1C02}
AppName={#NomComplet}
AppVersion={#Version}
AppVerName={#NomComplet} {#Version}
AppPublisher={#Editeur}
AppPublisherURL=https://emacsah.com
AppSupportURL=https://kouemousah.github.io/Facil_Rappro/documentation/
AppContact=sah@emacsah.com
AppSupportPhone=+33 6 99 33 12 30
AppUpdatesURL=https://github.com/KouemouSah/Facil_Rappro/releases/latest
AppCopyright=© 2026 {#Editeur}
DefaultDirName={autopf}\{#Technique}
DefaultGroupName={#Nom}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=Facil_Rappro_Setup_{#Version}
SetupIconFile=facil_rappro.ico
UninstallDisplayIcon={app}\Facil_Rappro.exe
WizardStyle=modern
WizardImageFile=assistant_grand.bmp
WizardSmallImageFile=assistant_petit.bmp
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=yes
VersionInfoVersion={#Version}
VersionInfoCompany={#Editeur}
VersionInfoDescription={#NomComplet} — rapprochement bancaire automatisé, 100 % local
VersionInfoProductName={#NomComplet}

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"

[Files]
Source: "..\dist\Facil_Rappro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Guide utilisateur et fiche produit (PDF), aussi accessibles depuis le menu Aide de l'application
Source: "..\docs\assets\documents\*.pdf"; DestDir: "{app}\Documentation"; Flags: ignoreversion
Source: "..\docs\assets\video\easy-rappro-demo.mp4"; DestDir: "{app}\Documentation"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{autoprograms}\{#Nom}\{#Nom}"; Filename: "{app}\Facil_Rappro.exe"; Comment: "Rapprochement bancaire automatisé"
Name: "{autoprograms}\{#Nom}\Dossier de travail"; Filename: "{userdocs}\Facil_Rappro"
Name: "{autoprograms}\{#Nom}\Guide utilisateur (PDF)"; Filename: "{app}\Documentation\Easy_Rappro_Guide_utilisateur.pdf"
Name: "{autoprograms}\{#Nom}\Fiche produit (PDF)"; Filename: "{app}\Documentation\Easy_Rappro_Fiche_commerciale.pdf"
Name: "{autodesktop}\{#Nom}"; Filename: "{app}\Facil_Rappro.exe"; Tasks: bureau

[InstallDelete]
; Raccourcis de la version 1.0 (nom technique), remplacés par le groupe « Easy Rappro »
Type: files; Name: "{autoprograms}\Facil_Rappro.lnk"
Type: files; Name: "{autoprograms}\Facil_Rappro — dossier de travail.lnk"
Type: files; Name: "{autodesktop}\Facil_Rappro.lnk"

[Dirs]
Name: "{userdocs}\Facil_Rappro\1_A_TRAITER\RELEVES_BANQUE"
Name: "{userdocs}\Facil_Rappro\1_A_TRAITER\EXTRAITS_COMPTABLES"
Name: "{userdocs}\Facil_Rappro\2_TRAITES"
Name: "{userdocs}\Facil_Rappro\3_PARAMETRES"

[Run]
Filename: "{app}\Facil_Rappro.exe"; Description: "Lancer {#Nom}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM Facil_Rappro.exe /F"; Flags: runhidden; RunOnceId: "ArretApp"

[Code]
// L'application tourne en arrière-plan (serveur local sans fenêtre propre) : le gestionnaire de redémarrage
// de Windows ne sait pas la fermer et l'installation silencieuse (mise à jour automatique) était abandonnée.
// On l'arrête donc explicitement avant de copier les fichiers.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{cmd}'), '/C taskkill /IM Facil_Rappro.exe /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{cmd}'), '/C taskkill /IM Facil_Rappro_MCP.exe /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(800);
  Result := '';
end;
