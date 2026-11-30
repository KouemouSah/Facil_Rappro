"""Génère l'icône Windows (.ico), les images de l'assistant Inno Setup et l'icône de l'extension depuis la charte."""
from pathlib import Path

from PIL import Image

R = Path(__file__).resolve().parent.parent
src = Image.open(R / "assets/branding/icon-512.png").convert("RGBA")
src.save(R / "packaging/facil_rappro.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
src.resize((256, 256)).save(R / "packaging/mcpb/icon.png")
for nom, taille, icone in (("assistant_grand.bmp", (164, 314), 120), ("assistant_petit.bmp", (55, 55), 48)):
    fond = Image.new("RGB", taille, (27, 74, 31) if nom.startswith("assistant_grand") else (255, 255, 255))
    ic = src.resize((icone, icone))
    fond.paste(ic, ((taille[0] - icone) // 2, (taille[1] - icone) // 2), ic)
    fond.save(R / "packaging" / nom)
print("Icônes générées")
