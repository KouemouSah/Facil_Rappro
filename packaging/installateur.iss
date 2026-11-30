; Installateur Windows de Facil_Rappro — Inno Setup 6
; Compilation : ISCC.exe /DVersion=1.0.0 packaging\installateur.iss   (après PyInstaller)
#ifndef Version
  #define Version "1.0.0"
#endif
#define Nom "Facil_Rappro"
#define Editeur "FACIL — Emac SAH"

[Setup]
AppId={{6C3F2B1E-8A4D-4F7B-9C21-3A5E7D9B1C02}
AppName={#Nom}
AppVersion={#Version}
AppVerName={#Nom} {#Version}
AppPublisher={#Editeur}
AppPublisherURL=https://github.com/KouemouSah/Facil_Rappro
AppSupportURL=https://kouemousah.github.io/Facil_Rappro/documentation/
AppUpdatesURL=https://github.com/KouemouSah/Facil_Rappro/releases
AppCopyright=© 2026 {#Editeur}
DefaultDirName={autopf}\{#Nom}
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
VersionInfoDescription=Rapprochement bancaire automatisé, 100 % local

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"

[Files]
Source: "..\dist\Facil_Rappro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\Facil_Rappro_MCP\*"; DestDir: "{app}\mcp"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#Nom}"; Filename: "{app}\Facil_Rappro.exe"; Comment: "Rapprochement bancaire automatisé"
Name: "{autoprograms}\{#Nom} — dossier de travail"; Filename: "{userdocs}\Facil_Rappro"
Name: "{autodesktop}\{#Nom}"; Filename: "{app}\Facil_Rappro.exe"; Tasks: bureau

[Dirs]
Name: "{userdocs}\Facil_Rappro\1_A_TRAITER\RELEVES_BANQUE"
Name: "{userdocs}\Facil_Rappro\1_A_TRAITER\EXTRAITS_COMPTABLES"
Name: "{userdocs}\Facil_Rappro\2_TRAITES"
Name: "{userdocs}\Facil_Rappro\3_PARAMETRES"

[Run]
Filename: "{app}\Facil_Rappro.exe"; Description: "Lancer Facil_Rappro"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM Facil_Rappro.exe /F"; Flags: runhidden; RunOnceId: "ArretApp"
