"""Construit le site GitHub Pages : accueil, documentation (MkDocs) et démonstration en ligne sur données FICTIVES.

    python scripts/construire_site.py [--sans-doc]   →  site/  (index.html, documentation/, demo/)

La démo réutilise l'interface réelle ; seules les réponses de l'API sont remplacées par un jeu calculé à l'avance
par le vrai moteur sur tests/fixtures (aucune donnée client).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "src"))
sys.path.insert(0, str(R))


def donnees_demo() -> dict:
    from tests.fixtures import generer

    from facil_rappro.importers import lire_fichier
    from facil_rappro.moteur import Compte, Parametres, nouvelle_session, vue_complete

    generer.main()
    fx = R / "tests" / "fixtures"
    (b,) = lire_fichier(fx / "demo_releve_banque.pdf", "banque")
    (c,) = lire_fichier(fx / "demo_grand_livre.xlsx", "compta")
    for r in (b, c):
        r.fichier = "C:/Users/demo/Documents/Facil_Rappro/1_A_TRAITER/" + Path(r.fichier).name
        for ligne in r.lignes:  # aucun chemin local dans le site public
            ligne.source = r.fichier
    p = Parametres()
    compte = Compte(id="demo", intitule="Banque Démo — compte courant", banque="Banque Démo SA",
                    numero_bancaire=b.numero_compte, compte_comptable="52110000", journal="BQ1", devise="XAF")
    s = nouvelle_session(compte, b, c, p)
    s.id = "demo"
    vue = vue_complete(s, p)
    entreprise = {"nom": "DEMO INDUSTRIES SARL", "adresse": "12, avenue de l'Exemple", "ville": "Douala",
                  "pays": "Cameroun", "logo": "demo", "couleur": "468C00", "utilisateur": "Service comptable"}
    vue["entreprise"] = entreprise
    suggestions = {"comptes": [{"compte": r.compte, "libelle": r.categorie} for r in p.regles] +
                   [{"compte": "4111", "libelle": "Clients"}, {"compte": "52110000", "libelle": "Banque Démo"}],
                   "categories": sorted({r.categorie for r in p.regles}), "libelles": sorted({r.libelle for r in p.regles}),
                   "journaux": ["BQ1"], "banques": ["Banque Démo SA"]}
    parametres = {"fenetre_jours": p.fenetre_jours, "tolerance_arrondi": float(p.tolerance_arrondi),
                  "taille_max_combinaison": p.taille_max_combinaison, "jours_suspens_ancien": p.jours_suspens_ancien,
                  "regles": [r.__dict__ for r in p.regles]}
    return {"vue": vue, "entreprise": entreprise, "suggestions": suggestions, "parametres": parametres,
            "comptes": [compte.__dict__]}


DEMO_JS = r"""/* Démonstration en ligne : API simulée, données fictives calculées par le vrai moteur. */
(function () {
  const D = __DONNEES__;
  const brouillon = { id: "demo", compte_id: "demo", intitule: D.vue.session.compte.intitule, debut: D.vue.session.debut,
    fin: D.vue.session.fin, statut: "brouillon", cree_le: D.vue.session.cree_le, fichiers: [D.vue.session.banque.fichier, D.vue.session.compta.fichier] };
  let valide = false;
  const etat = () => ({
    version: "1.0.0-demo", editeur: { nom: "FACIL", auteur: "Emac SAH" }, racine: "C:/Users/demo/Documents/Facil_Rappro",
    dossiers: { banque: "…/RELEVES_BANQUE", compta: "…/EXTRAITS_COMPTABLES", traites: "…/2_TRAITES" },
    fichiers: valide ? [] : [
      { chemin: D.vue.session.banque.fichier, nom: "demo_releve_banque.pdf", dossier: "banque", taille: 1, lu: true,
        documents: [{ cote: "banque", compte: D.vue.session.banque.numero_compte, debut: D.vue.session.debut, fin: D.vue.session.fin, lignes: D.vue.session.banque.lignes.length, methode: "pdf-texte" }] },
      { chemin: D.vue.session.compta.fichier, nom: "demo_grand_livre.xlsx", dossier: "compta", taille: 1, lu: true,
        documents: [{ cote: "compta", compte: "52110000", debut: D.vue.session.debut, fin: D.vue.session.fin, lignes: D.vue.session.compta.lignes.length, methode: "xlsx" }] }],
    brouillons: valide ? [] : [brouillon], valides: valide ? 1 : 0, entreprise: D.entreprise,
    tache: { en_cours: false, message: "", avance: 0, total: 0, erreur: "", resultat: {} } });
  const lecture = () => Promise.reject(new Error("Démo en lecture seule : installez l'application pour modifier."));
  window.FACIL_DEMO = { api(methode, url) {
    const u = url.split("?")[0];
    if (methode === "GET") {
      if (u === "/api/version") return Promise.resolve({ version: "1.0.0-demo" });
      if (u === "/api/etat") return Promise.resolve(etat());
      if (u === "/api/tache") return Promise.resolve(etat().tache);
      if (u.startsWith("/api/sessions/")) return Promise.resolve(D.vue);
      if (u === "/api/suggestions") return Promise.resolve(D.suggestions);
      if (u === "/api/entreprise") return Promise.resolve(D.entreprise);
      if (u === "/api/parametres") return Promise.resolve(D.parametres);
      if (u === "/api/comptes") return Promise.resolve(D.comptes);
      if (u === "/api/historique") return Promise.resolve(valide ? [{ ...brouillon, statut: "valide", valide_le: new Date().toISOString(), valide_par: "Visiteur", produits: {}, dossier: "" }] : []);
      if (u === "/api/mise-a-jour") return Promise.resolve({ disponible: false, message: "Démo en ligne." });
    }
    if (methode === "POST" && u.endsWith("/valider")) {
      valide = true; D.vue.session.statut = "valide"; D.vue.session.valide_le = new Date().toISOString();
      return Promise.resolve({ dossier: "C:/Users/demo/Documents/Facil_Rappro/2_TRAITES/Banque_Demo/2026-09-01_2026-09-30", produits: { pdf: "#", excel: "#", csv: "#" }, sources: [] });
    }
    if (methode === "POST" && u === "/api/analyser") return Promise.resolve({ en_cours: false });
    return lecture();
  } };
})();
"""

ACCUEIL = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Facil_Rappro</title><meta name="description" content="Rapprochement bancaire automatisé, 100 % local — FACIL">
<link rel="icon" href="demo/assets/icone.png"><style>
:root{--a:#468C00;--n:#1B4A1F;--t:#1F231C;--g:#5E645A;--f:#F6F7F4;--s:#fff;--l:#E2E6DD}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--t:#E8ECE4;--g:#A3AA9E;--f:#121511;--s:#1A1E18;--l:#2E352A;--a:#7DB83A}}
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI",system-ui,sans-serif;color:var(--t);background:var(--f);line-height:1.5}
header{background:linear-gradient(120deg,#0E3416,#105C2C);color:#fff;padding:56px 16px 64px}
.w{max-width:1040px;margin:0 auto;padding:0 16px}h1{font-size:clamp(30px,5vw,46px);margin:12px 0 8px;letter-spacing:-.02em}
header p{font-size:18px;opacity:.9;max-width:680px}.logo{background:#fff;border-radius:12px;padding:8px 14px;display:inline-block}
.logo img{height:34px;display:block}.btns{display:flex;gap:12px;flex-wrap:wrap;margin-top:24px}
.b{padding:12px 20px;border-radius:11px;font-weight:700;text-decoration:none;display:inline-block}
.b1{background:#9CCB5E;color:#0E3416}.b2{border:1px solid rgba(255,255,255,.5);color:#fff}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:-32px auto 32px}
.c{background:var(--s);border:1px solid var(--l);border-radius:14px;padding:20px}.c h3{margin:0 0 6px;color:var(--a)}
.c p{margin:0;color:var(--g)}h2{margin:36px 0 12px}footer{color:var(--g);font-size:13px;padding:32px 16px;text-align:center}
code{background:var(--s);border:1px solid var(--l);padding:2px 6px;border-radius:6px}
</style></head><body><header><div class="w"><span class="logo"><img src="demo/assets/logo-facil.png" alt="FACIL"></span>
<h1>Facil_Rappro</h1><p>Le rapprochement bancaire automatisé, 100 % local. Déposez le relevé de la banque et l'extrait comptable :
l'application lit (même les PDF scannés), contrôle, pointe, explique les écarts et prépare les écritures. Vous vérifiez, vous validez.</p>
<div class="btns"><a class="b b1" href="demo/">▶ Essayer la démo</a><a class="b b2" href="documentation/">Documentation</a>
<a class="b b2" href="https://github.com/KouemouSah/Facil_Rappro/releases/latest">⇩ Télécharger pour Windows</a></div></div></header>
<main class="w"><div class="g">
<div class="c"><h3>Confidentiel</h3><p>Aucune donnée ne quitte le poste : lecture, OCR et calculs sont locaux.</p></div>
<div class="c"><h3>Fiable</h3><p>Chaque ligne lue est confirmée par le solde courant ; 11 contrôles d'expert (C1–C11).</p></div>
<div class="c"><h3>Rapide</h3><p>Quelques minutes au lieu de plusieurs heures de pointage manuel.</p></div>
<div class="c"><h3>À votre image</h3><p>États PDF et classeurs Excel au nom, logo et adresse de votre entreprise.</p></div></div>
<h2>Extension Claude (v2)</h2><p>Installez <code>facil-rappro.mcpb</code> dans Claude Desktop et tapez « rapprochement » : Claude supervise le processus
et vérifie l'application des règles <b>sans jamais lire vos données</b> ; il ne reçoit que des indicateurs agrégés.</p></main>
<footer>© 2026 FACIL — Emac SAH · simplificarte la vida</footer></body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-doc", action="store_true")
    ap.add_argument("--sortie", default=str(R / "site"))
    args = ap.parse_args()
    sortie = Path(args.sortie)
    if sortie.exists():
        shutil.rmtree(sortie)
    sortie.mkdir(parents=True)
    (sortie / "index.html").write_text(ACCUEIL, encoding="utf-8")
    (sortie / ".nojekyll").write_text("")
    demo = sortie / "demo"
    shutil.copytree(R / "src/facil_rappro/web", demo)
    donnees = json.dumps(donnees_demo(), ensure_ascii=False, default=str)
    (demo / "demo.js").write_text(DEMO_JS.replace("__DONNEES__", donnees), encoding="utf-8")
    (demo / "assets/logo-client-demo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="48"><rect width="160" height="48" rx="8" fill="#1B4A1F"/>'
        '<text x="80" y="31" font-family="Segoe UI,Arial" font-size="17" font-weight="700" fill="#fff" text-anchor="middle">DEMO IND.</text></svg>',
        encoding="utf-8")
    if not args.sans_doc:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(R / "mkdocs.yml"), "-d", tmp],
                           check=True, cwd=R)
            shutil.copytree(tmp, sortie / "documentation")
    print("Site construit :", sortie)


if __name__ == "__main__":
    main()
