"""Test de bout en bout de l'interface (Playwright). Lance l'application réelle sur un espace temporaire.

Par défaut : serveur lancé depuis les sources. Avec FACIL_RAPPRO_URL=http://127.0.0.1:PORT, cible une
application déjà installée (ex. version Windows installée par Inno Setup).
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

# Bibliothèque des tests de navigateur : absente de la construction de l'installateur, qui ne lance pas ces tests.
PlaywrightTimeout = pytest.importorskip("playwright.sync_api").TimeoutError

pytestmark = pytest.mark.e2e
FIX = Path(__file__).parent.parent / "fixtures"


def _port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    externe = os.environ.get("FACIL_RAPPRO_URL")
    if externe:
        yield externe.rstrip("/")
        return
    esp = tmp_path_factory.mktemp("espace")
    port = _port()
    env = {**os.environ, "FACIL_RAPPRO_SANS_MAJ": "1"}
    proc = subprocess.Popen([sys.executable, "-m", "facil_rappro.launcher", "--sans-fenetre", "--espace", str(esp),
                             "--port", str(port)], env=env)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/version", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    yield base
    proc.terminate()
    proc.wait(10)


def test_parcours_utilisateur(page, url):
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    page.goto(url + "/#parametres")
    page.fill("#e-nom", "DEMO INDUSTRIES SARL")
    page.fill("#e-ville", "Douala")
    page.click("#f-ent button[type=submit]")
    page.wait_for_selector(".client-nom:has-text('DEMO INDUSTRIES SARL')")

    page.goto(url + "/#accueil")
    page.wait_for_selector(".depot[data-cote=banque]")
    page.set_input_files("input[data-depot=banque]", str(FIX / "demo_releve_banque.pdf"))
    page.wait_for_selector(".fichier-nom:has-text('demo_releve_banque.pdf')")
    page.set_input_files("input[data-depot=compta]", str(FIX / "demo_grand_livre.xlsx"))
    # Analyse automatique dès le dépôt, puis ouverture directe du rapprochement.
    page.wait_for_function("location.hash.startsWith('#rapprochement/')", timeout=120_000)
    page.wait_for_selector(".statut-bandeau")
    assert "Équilibré" in page.inner_text(".kpi-val + .badge, .badge.ok")

    # Sélecteur de rapprochements dans l'en-tête, disponible depuis toutes les pages.
    page.click("#sel-ouvrir")
    page.wait_for_selector(".sel-item.actif")
    page.keyboard.press("Escape")
    page.click("[data-onglet=ecarts]")
    page.wait_for_selector("text=D'où vient l'écart ?")
    if page.locator("[data-aller]").count():  # « Voir » ouvre l'onglet concerné
        page.locator("[data-aller]").first.click()
        page.wait_for_selector(".onglet.actif:not([data-onglet=ecarts])")
        page.click("[data-onglet=ecarts]")
    page.click("[data-fe='cote:compta']")
    assert page.locator("tr", has_text="ORDRE INCONNU").count() == 0  # opération bancaire filtrée
    page.click("[data-fe='cote:tout']")
    page.click("[data-fe='affichage:liste']")
    page.wait_for_selector("text=Toutes les opérations non rapprochées")
    page.click("[data-fe='affichage:groupes']")
    ligne = page.locator("tr", has_text="ORDRE INCONNU")
    ligne.locator("[data-champ=compte]").fill("4111")
    ligne.locator("[data-champ=compte]").dispatch_event("change")
    page.wait_for_selector("text=Enregistré")

    page.click("[data-onglet=ecritures]")
    page.wait_for_selector("td:has-text('6318')")
    page.click("[data-onglet=pointage]")
    page.click("[data-vue-pt=ensembles]")
    page.wait_for_selector("#listes td b:has-text('AA')")
    page.click("[data-vue-pt=listes]")
    # Recherche par code de lettrage : l'ensemble AA, des deux côtés.
    page.fill("#recherche", "AA")
    page.wait_for_selector("#nb-trouves:has-text('trouvée')")
    assert page.locator("#listes [data-code='AA']").count() >= 2
    page.fill("#recherche", "")
    page.wait_for_selector(".puce[data-filtre='banque:pointees']")
    page.click(".puce[data-filtre='banque:pointees']")
    page.on("dialog", lambda d: (_ for _ in ()).throw(AssertionError("boîte native du navigateur")))
    page.locator("[data-depointer]").first.click()
    page.wait_for_selector("#c-ok.btn-danger-plein")  # confirmation à la charte, bouton rouge
    page.click("#c-annuler")
    page.locator("[data-depointer]").first.click()
    page.click("#c-ok")
    page.wait_for_selector("text=Dépointé")

    # Aperçu PDF dans l'application, pas dans une autre fenêtre.
    page.click("#apercu")
    page.wait_for_selector(".modale-boite.large iframe[src*='apercu.pdf']")
    page.click(".modale-fermer")

    # Programme injoignable : un bandeau, jamais une page blanche ; Réessayer rétablit.
    page.route("**/api/**", lambda r: r.abort())
    page.click("#actualiser")
    page.wait_for_selector("#connexion:not([hidden])")
    page.unroute("**/api/**")
    # Le premier rafraîchissement réussi retire le bandeau de lui-même ; sinon, « Réessayer » le fait.
    try:
        page.click("#reessayer", timeout=3000)
    except PlaywrightTimeout:
        pass  # bandeau déjà retiré par la reprise automatique : rien à cliquer
    page.wait_for_selector("#connexion", state="hidden")
    page.wait_for_selector(".onglets")

    # Correction d'une ligne lue : tracée dans le journal d'audit.
    page.click("[data-onglet=sources]")
    page.locator("[data-modifier]").first.click()
    page.fill("#l-libelle", "LIBELLE CORRIGE E2E")
    page.click("#l-ok")
    page.wait_for_selector("text=Ligne corrigée")
    page.wait_for_selector("td:has-text('LIBELLE CORRIGE E2E')")
    page.click("[data-onglet=journal]")
    page.wait_for_selector("td:has-text('correction de ligne')")

    # Analyse : graphiques, infobulle au survol, tableau croisé.
    page.goto(url + "/#analyse")
    page.wait_for_selector("#g-frais svg")
    page.locator("#g-flux .cible").first.hover()
    page.wait_for_selector("#g-flux .infobulle:not([hidden])")
    page.locator("[data-conc]").first.click()
    page.wait_for_selector("[data-conc-detail='0']:not([hidden])")
    page.select_option("#tcd-l", "categorie")
    page.wait_for_selector("#tcd tr.total")
    page.go_back()
    page.wait_for_selector(".onglets")

    page.click("#valider")
    page.fill("#v-user", "Testeur E2E")
    if page.locator("#v-force").count():
        page.check("#v-force")
    page.click("#v-ok")
    page.wait_for_selector("text=Rapprochement validé", timeout=60_000)
    page.click("a:has-text('Retour au tableau de bord')")
    page.goto(url + "/#historique")
    page.wait_for_selector("td:has-text('Testeur E2E')")
    assert not erreurs, erreurs


def test_a_propos_et_aide(page, url):
    """Bloc « À propos » (logo | texte, bouton en bas à droite) et aide intégrée réduite (si construite)."""
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(url + "/#parametres")
    page.wait_for_selector(".a-propos")
    assert "Easy Rappro" in page.inner_text(".a-propos-nom")
    assert "Studio Facil par Emac SAH" in page.inner_text(".a-propos-texte")
    carte = page.locator(".a-propos").bounding_box()
    bouton = page.locator("#verif-maj").bounding_box()
    assert carte["x"] + carte["width"] - (bouton["x"] + bouton["width"]) < 40  # aligné à droite
    assert bouton["y"] > page.locator(".a-propos-texte").bounding_box()["y"]  # sous le texte
    assert page.inner_text(".a-propos-sep").strip() == "|"

    page.goto(url + "/#aide")
    page.wait_for_selector("#vue h1, #vue iframe.aide")
    if page.locator("iframe.aide").count():
        cadre = page.frame_locator("iframe.aide")
        cadre.locator("h1:has-text('Easy Rappro')").wait_for()
        assert cadre.locator("video").count() == 1
        menu = cadre.locator(".md-nav").first.inner_text()
        assert "Guide utilisateur" in menu and "Documentation technique" in menu
        assert "Business case" not in menu and "PRD" not in menu
    assert not erreurs, erreurs
