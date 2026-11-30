"""Captures de l'interface pour la vidéo (données fictives). Usage : .venv/bin/python video/scripts/captures.py <espace_temporaire>"""
import os, subprocess, sys, time, urllib.request, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
JS = r"""(pre) => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { if (n.nodeValue.includes(pre)) n.nodeValue = n.nodeValue.split(pre).join('C:/Users/Marie/Documents/Facil_Rappro').replace(/\//g, String.fromCharCode(92)); } }"""
R = Path(__file__).resolve().parents[2]; FIX = R/"tests/fixtures"
OUT = R/"video/public/captures"; OUT.mkdir(parents=True, exist_ok=True)
esp = Path(sys.argv[1]); shutil.rmtree(esp, ignore_errors=True)
import socket
_s = socket.socket(); _s.bind(("127.0.0.1", 0)); port = _s.getsockname()[1]; _s.close()
base = f"http://127.0.0.1:{port}"
env = {**os.environ, "FACIL_RAPPRO_SANS_MAJ": "1", "PYTHONPATH": str(R/"src")}
proc = subprocess.Popen([str(R/".venv/bin/python"), "-m", "facil_rappro.launcher", "--sans-fenetre", "--permanent", "--espace", str(esp), "--port", str(port)], env=env)
try:
    for _ in range(600):
        try: urllib.request.urlopen(base+"/api/version", timeout=1); break
        except Exception: time.sleep(0.2)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width":1440,"height":900}, device_scale_factor=2, color_scheme="light")
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        def shot(n):
            pg.add_style_tag(content=".toasts{display:none!important}")
            pg.evaluate(JS, str(esp))
            pg.screenshot(path=str(OUT/f"{n}.png"))
        pg.goto(base+"/#parametres")
        pg.fill("#e-nom","DEMO INDUSTRIES SARL"); pg.fill("#e-ville","Douala"); pg.fill("#e-pays","Cameroun")
        pg.click("#f-ent button[type=submit]"); pg.wait_for_selector(".client-nom:has-text('DEMO INDUSTRIES SARL')")
        pg.goto(base+"/#accueil"); pg.wait_for_selector(".depot[data-cote=banque]"); time.sleep(0.5)
        shot("01-accueil-vide")
        pg.set_input_files("input[data-depot=banque]", str(FIX/"demo_releve_banque.pdf"))
        pg.wait_for_selector(".fichier-nom:has-text('demo_releve_banque.pdf')"); time.sleep(0.8)
        shot("02-accueil-depot")
        pg.set_input_files("input[data-depot=compta]", str(FIX/"demo_grand_livre.xlsx"))
        try:
            pg.wait_for_selector(".progression", timeout=8000); time.sleep(0.6); shot("03-analyse")
        except Exception as e: print("pas de progression", e)
        pg.wait_for_function("location.hash.startsWith('#rapprochement/')", timeout=180_000)
        pg.wait_for_selector(".statut-bandeau"); time.sleep(1)
        shot("04-synthese")
        pg.click("[data-onglet=ecarts]"); time.sleep(0.8); shot("05-ecarts")
        ligne = pg.locator("tr", has_text="ORDRE INCONNU")
        ligne.locator("[data-champ=compte]").fill("4111"); ligne.locator("[data-champ=compte]").dispatch_event("change")
        pg.wait_for_selector("text=Enregistré"); time.sleep(2.5)
        pg.click("[data-onglet=ecritures]"); pg.wait_for_selector("td:has-text('6318')"); time.sleep(0.8); shot("06-ecritures")
        pg.click("[data-onglet=pointage]"); time.sleep(0.8); shot("07-pointage")
        pg.click("[data-onglet=synthese]"); time.sleep(0.5)
        pg.click("#valider"); pg.fill("#v-user","Marie Comptable"); time.sleep(0.6); shot("08-validation")
        if pg.locator("#v-force").count(): pg.check("#v-force")
        pg.click("#v-ok"); pg.wait_for_selector("text=Rapprochement validé", timeout=90_000); time.sleep(1); shot("09-valide")
        pg.goto(base+"/#parametres"); pg.wait_for_selector("#verif-maj"); pg.locator(".a-propos").scroll_into_view_if_needed(); time.sleep(0.5)
        pg.locator(".a-propos").screenshot(path=str(OUT/"10-a-propos.png"))
        print("erreurs JS:", err)
        b.close()
    for f in sorted((esp/"2_TRAITES").rglob("*")): print(f.relative_to(esp))
finally:
    proc.terminate(); proc.wait(10)
