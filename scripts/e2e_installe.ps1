<#
.SYNOPSIS
  Test de bout en bout de l'application INSTALLÉE sous Windows (installateur Inno Setup + Playwright/Edge).

.DESCRIPTION
  1. Installe Facil_Rappro en mode silencieux (installation par utilisateur, sans droits administrateur).
  2. Lance l'exécutable installé sur un espace de travail temporaire.
  3. Exécute tests/e2e avec Playwright en pilotant Microsoft Edge (canal « msedge », aucun navigateur à télécharger).
  4. Arrête l'application. Option -Desinstaller pour tout retirer ensuite.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\e2e_installe.ps1 -Installateur dist\Facil_Rappro_Setup_1.0.0.exe
#>
param(
  [Parameter(Mandatory = $true)][string]$Installateur,
  [string]$Python = "python",
  [int]$Port = 8790,
  [switch]$Desinstaller
)
$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot
$dossierApp = Join-Path $env:LOCALAPPDATA "Programs\Facil_Rappro"
$espace = Join-Path $env:TEMP "Facil_Rappro_E2E"

Write-Host "1/4 Installation silencieuse de $Installateur"
$p = Start-Process -FilePath $Installateur -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/CURRENTUSER", "/LOG=`"$env:TEMP\Facil_Rappro_install.log`"", "/DIR=`"$dossierApp`"", "/TASKS=" -PassThru -Wait
if ($p.ExitCode -ne 0) { throw "Installation en échec (code $($p.ExitCode))" }
$exe = Join-Path $dossierApp "Facil_Rappro.exe"
if (-not (Test-Path $exe)) { throw "Exécutable introuvable : $exe" }
Write-Host "    installé dans $dossierApp"

Write-Host "2/4 Lancement de l'application installée (port $Port)"
if (Test-Path $espace) { Remove-Item -Recurse -Force $espace }
$env:FACIL_RAPPRO_SANS_MAJ = "1"
$app = Start-Process -FilePath $exe -ArgumentList "--sans-fenetre", "--permanent", "--port", "$Port", "--espace", "`"$espace`"" -PassThru
$pret = $false
for ($i = 0; $i -lt 90; $i++) {
  Start-Sleep -Seconds 1
  try { $v = Invoke-RestMethod "http://127.0.0.1:$Port/api/version"; $pret = $true; break } catch {}
}
if (-not $pret) { Stop-Process $app -Force; throw "L'application ne répond pas" }
Write-Host "    version $($v.version) prête"

try {
  Write-Host "3/4 Tests de bout en bout (Playwright + Edge)"
  & $Python -m pip install --quiet pytest pytest-playwright playwright
  $env:FACIL_RAPPRO_URL = "http://127.0.0.1:$Port"
  & $Python -m pytest (Join-Path $racine "tests\e2e") --browser-channel msedge -p no:cacheprovider -q
  $code = $LASTEXITCODE
  Write-Host "    espace de travail créé :"; Get-ChildItem $espace | ForEach-Object { "      $($_.Name)" }
} finally {
  Write-Host "4/4 Arrêt de l'application"
  Stop-Process $app -Force -ErrorAction SilentlyContinue
  if ($Desinstaller) {
    $unins = Join-Path $dossierApp "unins000.exe"
    if (Test-Path $unins) { Start-Process $unins -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES" -Wait }
  }
}
exit $code
