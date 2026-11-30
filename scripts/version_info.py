"""Écrit packaging/version_info.txt (ressource de version Windows) à partir de facil_rappro.__version__."""
import re
from pathlib import Path

R = Path(__file__).resolve().parent.parent
v = re.search(r'__version__ = "([^"]+)"', (R / "src/facil_rappro/__init__.py").read_text())[1]
n = tuple(int(x) for x in (v.split("-")[0].split(".") + ["0"] * 4)[:4])
(R / "packaging/version_info.txt").write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={n}, prodvers={n}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040C04B0', [
    StringStruct('CompanyName', 'FACIL - Emac SAH'), StringStruct('FileDescription', 'Facil_Rappro - rapprochement bancaire'),
    StringStruct('FileVersion', '{v}'), StringStruct('ProductName', 'Facil_Rappro'), StringStruct('ProductVersion', '{v}'),
    StringStruct('LegalCopyright', '(c) 2026 FACIL - Emac SAH')])]), VarFileInfo([VarStruct('Translation', [1036, 1200])])]
)
""", encoding="utf-8")
print(v)
