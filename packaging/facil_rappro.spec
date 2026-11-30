# -*- mode: python ; coding: utf-8 -*-
# PyInstaller : pyinstaller packaging/facil_rappro.spec --noconfirm   (depuis la racine du dépôt)
# Produit dist/Facil_Rappro/ (application) et dist/Facil_Rappro_MCP/ (serveur MCP de l'extension Claude).
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

RACINE = Path(SPECPATH).parent
ICONE = str(RACINE / "packaging" / "facil_rappro.ico")
donnees = [(str(RACINE / "src/facil_rappro/web"), "facil_rappro/web")]
if (RACINE / "aide").exists():  # site d'aide construit par MkDocs (documentation intégrée)
    donnees.append((str(RACINE / "aide"), "aide"))
donnees += collect_data_files("rapidocr_onnxruntime")  # modèles OCR embarqués (aucun téléchargement)
caches = collect_submodules("uvicorn") + ["facil_rappro.api", "facil_rappro.mcp_serveur"]

def construire(script, nom, console, extra_caches=()):
    a = Analysis([str(RACINE / "packaging" / script)], pathex=[str(RACINE / "src")], datas=donnees,
                 hiddenimports=caches + list(extra_caches), excludes=["tkinter", "matplotlib", "IPython"],
                 noarchive=False)
    pyz = PYZ(a.pure)
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=nom, console=console, icon=ICONE,
              version=str(RACINE / "packaging" / "version_info.txt"))
    return COLLECT(exe, a.binaries, a.datas, name=nom)

app = construire("point_entree_app.py", "Facil_Rappro", console=False)
mcp = construire("point_entree_mcp.py", "Facil_Rappro_MCP", console=True,
                 extra_caches=collect_submodules("mcp"))
