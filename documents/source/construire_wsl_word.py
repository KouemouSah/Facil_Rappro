"""Lance generer.py depuis WSL en déléguant l'export à Word (Windows) par powershell.exe."""
import os, shutil, subprocess, sys
from pathlib import Path
P = Path.home() / ".claude/facil-outils/plugins/documents-pro/scripts"
sys.path.insert(0, str(P))
from docpro import office  # noqa
WIN = Path("/mnt/c/Users/Public/docpro/travail")
PS1W = r"C:\Users\Public\docpro\office.ps1"
shutil.copy(P / "office.ps1", "/mnt/c/Users/Public/docpro/office.ps1")

def finir(fichier: Path, pdf: Path) -> dict:
    WIN.mkdir(parents=True, exist_ok=True)
    d = WIN / fichier.name; p = WIN / pdf.name
    shutil.copy(fichier, d)
    if p.exists(): p.unlink()
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", PS1W, "-Mode", "word",
                        "-Entree", r"C:\Users\Public\docpro\travail" + "\\" + d.name,
                        "-Pdf", r"C:\Users\Public\docpro\travail" + "\\" + p.name], capture_output=True, text=True, cwd="/mnt/c")
    if r.returncode != 0 or not p.exists():
        raise SystemExit("export Word en échec\n" + r.stdout[-800:] + r.stderr[-800:])
    print(r.stdout.strip(), file=sys.stderr)
    shutil.copy(d, fichier); shutil.copy(p, pdf)
    return {"moteur": "word", "fidele": True}

office.finir = finir
if os.environ.get("UNE_PAGE"):
    # Fiche d'une page : pas de couverture ; la section vide qu'elle laisserait est retirée après rendu.
    from docpro import docx_rendu as _dr
    _dr.RenduDocx.couverture = lambda self, m: None
    _c = _dr.RenduDocx.construire
    def _construire(self, sortie):
        out = _c(self, sortie)
        from docx import Document
        d = Document(out)
        body = d.element.body
        for p in list(body.iterchildren()):
            if p.tag.endswith('}p') and p.find('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}sectPr') is not None:
                if not ''.join(t.text or '' for t in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')).strip():
                    for q in list(body.iterchildren()):
                        if q is p: break
                        body.remove(q)
                    body.remove(p)
                break
        d.save(out)
        return out
    _dr.RenduDocx.construire = _construire
from docpro import docx_rendu  # noqa
_pc = docx_rendu.RenduDocx.petites_caps
LIB = {"Porteur du projet": "Éditeur", "Destinataire": "Pour"}
def petites_caps(self, cell, texte, *a, **k):
    return _pc(self, cell, LIB.get(texte, texte), *a, **k)
docx_rendu.RenduDocx.petites_caps = petites_caps
import os
_tp = docx_rendu.RenduDocx.titre_page
def titre_page(self, rub, titre, accent=None, *a, **k):
    if titre == "Ce que contient cette proposition":
        titre, accent = os.environ.get("SOMMAIRE_TITRE", "Ce que contient ce guide"), os.environ.get("SOMMAIRE_ACCENT", "ce guide")
    return _tp(self, rub, titre, accent, *a, **k)
docx_rendu.RenduDocx.titre_page = titre_page
sys.argv = ["generer.py"] + sys.argv[1:]
import runpy
runpy.run_path(str(P / "generer.py"), run_name="__main__")
