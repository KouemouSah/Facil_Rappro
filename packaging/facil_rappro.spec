# -*- mode: python ; coding: utf-8 -*-
# PyInstaller : pyinstaller packaging/facil_rappro.spec --noconfirm   (depuis la racine du dépôt)
# Produit dist/Facil_Rappro/ : Facil_Rappro.exe (application) et Facil_Rappro_MCP.exe (serveur MCP de l'extension Claude).
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

RACINE = Path(SPECPATH).parent
ICONE = str(RACINE / "packaging" / "facil_rappro.ico")
donnees = [(str(RACINE / "src/facil_rappro/web"), "facil_rappro/web")]
if (RACINE / "aide").exists():  # site d'aide construit par MkDocs (documentation intégrée)
    donnees.append((str(RACINE / "aide"), "aide"))
donnees += collect_data_files("rapidocr_onnxruntime")  # modèles OCR embarqués (aucun téléchargement)
caches = (collect_submodules("uvicorn") + collect_submodules("rapidocr_onnxruntime")  # modules OCR chargés dynamiquement
          + ["facil_rappro.api", "facil_rappro.mcp_serveur"])


def analyser(script, extra=()):
    return Analysis([str(RACINE / "packaging" / script)], pathex=[str(RACINE / "src")], datas=donnees,
                    hiddenimports=caches + list(extra), excludes=["tkinter", "matplotlib", "IPython", "typer"],
                    noarchive=False)


def executable(a, nom, console):
    return EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=nom, console=console, icon=ICONE,
               version=str(RACINE / "packaging" / "version_info.txt"))


a_app = analyser("point_entree_app.py")
a_mcp = analyser("point_entree_mcp.py", collect_submodules("mcp", filter=lambda n: not n.startswith("mcp.cli")))
# Un seul dossier pour les deux exécutables : les bibliothèques communes ne sont embarquées qu'une fois.
COLLECT(executable(a_app, "Facil_Rappro", console=False), a_app.binaries, a_app.datas,
        executable(a_mcp, "Facil_Rappro_MCP", console=True), a_mcp.binaries, a_mcp.datas,
        name="Facil_Rappro")
