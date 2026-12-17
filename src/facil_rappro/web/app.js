/* Facil_Rappro — interface. JavaScript sans dépendance ni étape de build, fonctionne hors ligne. */
"use strict";

const DEMO = !!window.FACIL_DEMO;
const S = { info: null, vue: null, sid: null, onglet: "synthese", selB: new Set(), selC: new Set(),
  filtre: { banque: "libres", compta: "libres" }, sugg: null, sondage: null, autoLance: false, selEcarts: new Set(), recherche: "" };

/* ── Utilitaires ─────────────────────────────────────────────────────────── */
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function fmt(n, dec) {
  if (n === null || n === undefined || n === "") return "";
  const v = Number(n);
  const d = dec ?? (S.vue ? S.vue.etat.decimales : 0);
  const reel = d === 0 && Math.round(v) !== v ? 2 : d;
  return v.toLocaleString("fr-FR", { minimumFractionDigits: reel, maximumFractionDigits: reel });
}
const fdate = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const devise = () => (S.vue ? (S.vue.session.compte.devise || S.vue.session.banque.devise || "") : "");

async function api(methode, url, corps, brut) {
  if (DEMO) return window.FACIL_DEMO.api(methode, url, corps);
  const opts = { method: methode, headers: {} };
  if (corps instanceof FormData) opts.body = corps;
  else if (corps !== undefined) { opts.body = JSON.stringify(corps); opts.headers["Content-Type"] = "application/json"; }
  if (!/^\/api\//.test(url)) throw new Error("Requête refusée"); // l'interface n'appelle que sa propre API locale
  let r;
  try { r = await fetch(url, opts); } catch (_) {
    connexionPerdue();
    throw new Error("Connexion perdue avec Easy Rappro");
  }
  connexionRetrouvee();
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) { /* ignoré */ }
    throw new Error(msg);
  }
  return brut ? r : r.json();
}

function toast(msg, type = "") {
  const t = document.createElement("div");
  t.className = `toast ${type}`;
  t.textContent = msg;
  $("#toasts").append(t);
  setTimeout(() => t.remove(), type === "erreur" ? 7000 : 3500);
}
async function action(fn, okMsg) {
  try { const r = await fn(); if (okMsg) toast(okMsg, "ok"); return r; } catch (e) { toast(e.message, "erreur"); throw e; }
}
function modale(html, apres) {
  $("#modale-corps").innerHTML = html;
  $("#modale").hidden = false;
  const premier = $("#modale-corps input, #modale-corps button");
  if (premier) premier.focus();
  if (apres) apres($("#modale-corps"));
}
/* Aperçu de l'état de rapprochement dans l'application (lecteur PDF intégré d'Edge : zoom, impression, téléchargement). */
function voirApercu(sid) {
  const url = `/api/sessions/${sid}/apercu.pdf?t=${Date.now()}`;
  modale(`<div class="ligne espace" style="margin-right:32px"><h2 id="modale-titre" style="margin:0">Aperçu de l'état de rapprochement</h2>
      <a class="btn btn-petit" href="${url}" target="_blank" rel="noopener" title="Ouvrir dans le lecteur PDF de Windows">Ouvrir à l'extérieur</a></div>
    <p class="muet petit">Document provisoire, tant que le rapprochement n'est pas validé. Imprimez ou téléchargez-le avec la barre du lecteur.</p>
    <div class="apercu-cadre"><div class="apercu-attente"><span class="chargement"></span> Génération du PDF…</div>
      <iframe title="Aperçu PDF de l'état de rapprochement" src="${url}"></iframe></div>`, (m) => {
    $(".modale-boite").classList.add("large");
    const cadre = $("iframe", m);
    cadre.addEventListener("load", () => { const a = $(".apercu-attente", m); if (a) a.remove(); });
  });
}

function fermerModale() {
  $("#modale").hidden = true;
  $(".modale-boite")?.classList.remove("large");
  const rappel = S.surFermeture; S.surFermeture = null;
  if (rappel) rappel(false); // une confirmation fermée sans réponse vaut « Annuler »
}
/* Boîte de confirmation à la charte (remplace confirm() du navigateur). Résout true si l'utilisateur confirme. */
function confirmer({ titre, message, ok = "Confirmer", danger = false }) {
  return new Promise((resoudre) => {
    modale(`<h2 id="modale-titre">${esc(titre)}</h2><p class="muet">${esc(message)}</p>
      <div class="ligne mt" style="justify-content:flex-end">
        <button class="btn" id="c-annuler" type="button">Annuler</button>
        <button class="btn ${danger ? "btn-danger-plein" : "btn-principal"}" id="c-ok" type="button">${esc(ok)}</button></div>`, (m) => {
      S.surFermeture = resoudre;
      $("#c-annuler", m).addEventListener("click", () => fermerModale());
      $("#c-ok", m).addEventListener("click", () => { S.surFermeture = null; $("#modale").hidden = true; resoudre(true); });
      (danger ? $("#c-annuler", m) : $("#c-ok", m)).focus(); // action risquée : le focus reste sur Annuler
    });
  });
}
$("#modale").addEventListener("click", (e) => { if (e.target.id === "modale" || e.target.hasAttribute("data-fermer")) fermerModale(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") fermerModale(); });

function ouvrirChemin(chemin) {
  if (DEMO) return toast("Démo : ouverture simulée.");
  return action(() => api("POST", "/api/ouvrir", { chemin }), "Dossier ouvert dans l'Explorateur");
}
/* Liens externes : toujours dans le navigateur par défaut, jamais dans la fenêtre de l'application
   (GitHub refuse d'y être affiché et la fenêtre n'a pas de bouton « Retour »). */
function ouvrirLien(url) {
  if (DEMO) { window.open(url, "_blank", "noopener"); return; }
  action(() => api("POST", "/api/ouvrir-lien", { url }));
}
function brancherLiensExternes(doc) {
  doc.addEventListener("click", (e) => {
    const a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || (a.getAttribute("href") || "").startsWith("#")) return;
    let u;
    try { u = new URL(a.getAttribute("href"), doc.baseURI); } catch (_) { return; }
    if (u.origin === location.origin) {
      if (/\.pdf$/i.test(u.pathname)) { e.preventDefault(); window.open(u.href, "_blank"); }
      return;
    }
    e.preventDefault();
    if (["https:", "http:", "mailto:"].includes(u.protocol)) ouvrirLien(u.href); // tout autre schéma est ignoré
  }, true);
}
brancherLiensExternes(document);
function lienFichier(chemin, libelle) {
  return `<a class="btn btn-petit" href="/api/telecharger?chemin=${encodeURIComponent(chemin)}" target="_blank" rel="noopener">${esc(libelle)}</a>`;
}

/* ── Thème ───────────────────────────────────────────────────────────────── */
function appliquerTheme(t) { if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; }
try { appliquerTheme(localStorage.getItem("theme")); } catch (_) { /* stockage indisponible */ }
$("#bouton-theme").addEventListener("click", () => {
  const sombre = document.documentElement.dataset.theme === "dark" ||
    (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
  const t = sombre ? "light" : "dark";
  appliquerTheme(t);
  try { localStorage.setItem("theme", t); } catch (_) { /* ignoré */ }
});

/* ── Connexion avec le programme ─────────────────────────────────────────────
   La fenêtre ne reste jamais blanche : si le programme ne répond plus, un bandeau le dit et propose de réessayer. */
function connexionPerdue() {
  const b = $("#connexion");
  if (!b || !b.hidden) return;
  b.innerHTML = `<b>La connexion avec Easy Rappro est interrompue.</b> <span>Vos rapprochements en cours sont enregistrés.</span>
    <button class="btn btn-petit" id="reessayer" type="button">↻ Réessayer</button>`;
  b.hidden = false;
  $("#reessayer").addEventListener("click", reessayer);
}
// Les rafraîchissements de fond (dossiers, suggestions, suivi d'analyse) échouent pendant une coupure : le bandeau
// l'explique déjà, ces échecs attendus ne doivent pas remonter comme erreurs non traitées.
window.addEventListener("unhandledrejection", (e) => { if (/Connexion perdue/.test(e.reason?.message || "")) e.preventDefault(); });
function connexionRetrouvee() { const b = $("#connexion"); if (b && !b.hidden) { b.hidden = true; b.innerHTML = ""; } }
async function reessayer() {
  try {
    const r = await fetch("/api/version", { cache: "no-store" });
    if (!r.ok) throw new Error();
    connexionRetrouvee();
    route();
  } catch (_) {
    const b = $("#connexion");
    b.innerHTML = `<b>Easy Rappro ne répond plus.</b> <span>Fermez cette fenêtre et rouvrez Easy Rappro depuis le menu Démarrer : vos rapprochements en cours sont conservés.</span>
      <button class="btn btn-petit" id="reessayer" type="button">↻ Réessayer</button>`;
    $("#reessayer").addEventListener("click", reessayer);
  }
}

/* ── Sélecteur de rapprochements (en-tête de toutes les pages) ───────────────
   Passer d'un dossier à l'autre en un clic, sans repasser par le tableau de bord. */
const resumeRappro = (x) => {
  if (!x.statut_ecart) return "";
  if (x.statut_ecart === "ecart") return `<span class="badge alerte">Écart ${fmt(x.ecart, 2)}</span>`;
  return `<span class="badge ok">${x.statut_ecart === "equilibre" ? "Équilibré" : "Arrondi"}</span>${x.a_traiter ? ` <span class="badge">${x.a_traiter} à traiter</span>` : ""}`;
};
async function majSelecteur() {
  const zone = $("#selecteur");
  if (!zone || DEMO) return;
  try { S.rappros = await api("GET", "/api/rapprochements"); } catch (_) { return; }
  const enCours = S.rappros.filter((x) => x.statut !== "valide");
  zone.innerHTML = `<button class="btn btn-petit" id="sel-ouvrir" type="button" aria-haspopup="true" aria-expanded="false" title="Ouvrir un autre rapprochement">⇄ Rapprochements <span class="badge">${enCours.length}</span> ▾</button>
    <div class="sel-panneau" id="sel-panneau" hidden role="menu"></div>`;
  $("#sel-ouvrir").addEventListener("click", (ev) => { ev.stopPropagation(); basculerSelecteur(); });
  majNavRappro();
}
function basculerSelecteur(forcer) {
  const pan = $("#sel-panneau"), bouton = $("#sel-ouvrir");
  if (!pan) return;
  const ouvrir = forcer ?? pan.hidden;
  pan.hidden = !ouvrir;
  bouton.setAttribute("aria-expanded", String(ouvrir));
  if (!ouvrir) return;
  const item = (x) => `<button class="sel-item ${x.id === S.sid && location.hash.startsWith("#rapprochement/") ? "actif" : ""}" data-rappro="${esc(x.id)}" type="button" role="menuitem">
      <span><b>${esc(x.intitule || "Compte")}</b><span class="muet petit"> · ${fdate(x.debut)} → ${fdate(x.fin)}</span></span>
      <span>${x.statut === "valide" ? `<span class="badge ok">Validé le ${fdate(x.valide_le)}</span>` : resumeRappro(x)}</span></button>`;
  const rendre = (q) => {
    const t = sansAccent(q || "");
    const garde = (x) => !t || sansAccent(`${x.intitule} ${fdate(x.debut)} ${fdate(x.fin)}`).includes(t);
    const enCours = S.rappros.filter((x) => x.statut !== "valide" && garde(x));
    const valides = S.rappros.filter((x) => x.statut === "valide" && garde(x));
    $("#sel-liste").innerHTML = `<div class="sel-titre">En cours (${enCours.length})</div>${enCours.map(item).join("") || `<div class="muet petit sel-vide">Aucun rapprochement en cours.</div>`}
      ${valides.length ? `<div class="sel-titre">Validés récemment</div>${valides.map(item).join("")}` : ""}`;
    $$("[data-rappro]", $("#sel-liste")).forEach((b) => b.addEventListener("click", () => { basculerSelecteur(false); location.hash = "#rapprochement/" + b.dataset.rappro; }));
  };
  pan.innerHTML = `${S.rappros.length > 5 ? `<input id="sel-q" type="search" placeholder="Filtrer : compte, période…" aria-label="Filtrer les rapprochements">` : ""}
    <div id="sel-liste"></div>
    <div class="sel-pied"><a href="#accueil">+ Nouveau rapprochement</a><a href="#historique">Tout l'historique</a></div>`;
  rendre("");
  $("#sel-q")?.addEventListener("input", (e) => rendre(e.target.value));
  ($("#sel-q") || $(".sel-item", pan))?.focus();
  $$(".sel-pied a", pan).forEach((a) => a.addEventListener("click", () => basculerSelecteur(false)));
}
document.addEventListener("click", (e) => { if (!e.target.closest?.("#selecteur")) basculerSelecteur(false); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") basculerSelecteur(false); });
/* Dans un rapprochement : précédent / suivant parmi les rapprochements en cours. */
function majNavRappro() {
  const zone = $("#nav-rappro");
  if (!zone || !S.rappros) return;
  const enCours = S.rappros.filter((x) => x.statut !== "valide");
  const i = enCours.findIndex((x) => x.id === S.sid);
  if (enCours.length < 2 || i < 0) { zone.innerHTML = ""; return; }
  const prec = enCours[(i - 1 + enCours.length) % enCours.length], suiv = enCours[(i + 1) % enCours.length];
  zone.innerHTML = `<button class="btn btn-petit" data-nav="${esc(prec.id)}" type="button" title="Précédent : ${esc(prec.intitule)} ${fdate(prec.debut)} → ${fdate(prec.fin)}">◀</button>
    <span class="muet petit">${i + 1} / ${enCours.length}</span>
    <button class="btn btn-petit" data-nav="${esc(suiv.id)}" type="button" title="Suivant : ${esc(suiv.intitule)} ${fdate(suiv.debut)} → ${fdate(suiv.fin)}">▶</button>`;
  $$("[data-nav]", zone).forEach((b) => b.addEventListener("click", () => { location.hash = "#rapprochement/" + b.dataset.nav; }));
}

/* ── Navigation ──────────────────────────────────────────────────────────── */
async function route() {
  majSelecteur();
  fermerModale(); // une modale ne survit pas à un changement de vue
  const [vue, brut] = (location.hash.slice(1) || "accueil").split("/");
  // L'identifiant vient de l'adresse : même règle que le serveur, puis encodé avant d'entrer dans une URL d'API.
  const id = brut && /^[0-9a-z]{4,32}$/.test(brut) ? encodeURIComponent(brut) : "";
  if (brut && !id) { location.hash = "#accueil"; return; }
  $$(".nav-lien").forEach((a) => a.classList.toggle("actif", a.dataset.vue === vue));
  clearInterval(S.sondage);
  try {
    if (vue === "rapprochement") return await (id ? vueSession(id) : vueChoixSession());
    if (vue === "historique") return await vueHistorique();
    if (vue === "parametres") return await vueParametres();
    if (vue === "aide") return await vueAide();
    if (vue === "analyse") return await vueAnalyse();
    return await vueAccueil();
  } catch (e) {
    // Jamais de page blanche : on dit ce qui s'est passé et on propose de recharger.
    $("#vue").innerHTML = `<div class="vide carte"><div class="gros">⚠</div>Cette page n'a pas pu s'afficher.<div class="muet petit mt">${esc(e.message || e)}</div>
      <button class="btn btn-principal mt" id="recharger-vue" type="button">↻ Réessayer</button></div>`;
    $("#recharger-vue").addEventListener("click", route);
  }
}
window.addEventListener("hashchange", route);
$("#actualiser").addEventListener("click", () => { S.info = null; route(); });
// Retour sur une fenêtre restée longtemps en arrière-plan : on vérifie la connexion et on rafraîchit.
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && !DEMO) {
    fetch("/api/version", { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(); connexionRetrouvee(); if (!$("#vue").children.length) route(); })
      .catch(connexionPerdue);
  }
});
// Fermeture de la fenêtre : le programme s'arrête peu après (un rechargement annule l'arrêt).
window.addEventListener("pagehide", () => { if (!DEMO && navigator.sendBeacon) navigator.sendBeacon("/api/au-revoir"); });

async function chargerSuggestions() {
  S.sugg = await api("GET", "/api/suggestions");
  const remplir = (id, items) => { $(id).innerHTML = items.map((x) => `<option value="${esc(x.v)}">${esc(x.l || "")}</option>`).join(""); };
  remplir("#dl-comptes", S.sugg.comptes.map((c) => ({ v: c.compte, l: c.libelle })));
  remplir("#dl-categories", S.sugg.categories.map((v) => ({ v })));
  remplir("#dl-libelles", S.sugg.libelles.map((v) => ({ v })));
  remplir("#dl-journaux", S.sugg.journaux.map((v) => ({ v })));
  remplir("#dl-banques", S.sugg.banques.map((v) => ({ v })));
}

function bandeauClient(ent) {
  const logo = ent.logo ? `<img src="${DEMO ? "assets/logo-client-demo.svg" : "/api/entreprise/logo?t=" + Date.now()}" alt="">` : "";
  $("#client").innerHTML = ent.nom
    ? `${logo}<div><div class="client-nom">${esc(ent.nom)}</div><div class="muet petit">${esc([ent.ville, ent.pays].filter(Boolean).join(", "))}</div></div>`
    : `<a href="#parametres" class="btn btn-petit">+ Personnaliser avec l'identité de votre entreprise</a>`;
}

/* ── Tableau de bord ─────────────────────────────────────────────────────── */
/* Ce que la lecture a décidé pour ce fichier : pages ignorées, pages sans opération, avertissements. */
function diagnosticFichier(f) {
  if (!f.lu) return "";
  const alertes = [...new Set(f.documents.flatMap((d) => d.alertes || []))];
  const notes = [...new Set(f.documents.flatMap((d) => d.notes || []))];
  if (!alertes.length && !notes.length) return "";
  return `<details class="petit"><summary class="${alertes.length ? "" : "muet"}">${alertes.length ? `⚠ ${alertes.length} avertissement(s)` : "Détail de la lecture"}${notes.length ? ` · ${notes.length} note(s) de lecture` : ""}</summary>
    <ul>${alertes.map((a) => `<li>${esc(a)}</li>`).join("")}${notes.map((n) => `<li class="muet">${esc(n)}</li>`).join("")}</ul></details>`;
}

async function vueAccueil() {
  const info = await api("GET", "/api/etat");
  S.info = info;
  if (S.nbBrouillons !== info.brouillons.length) { S.nbBrouillons = info.brouillons.length; majSelecteur(); } // analyse finie, abandon…
  $("#version").textContent = "v" + info.version;
  bandeauClient(info.entreprise);
  const t = info.tache;
  const parDossier = (d) => info.fichiers.filter((f) => f.dossier === d);
  const zone = (cote, titre, ico, chemin) => {
    const fs = parDossier(cote);
    return `<section class="depot" data-cote="${cote}" aria-label="${esc(titre)}">
      <div class="depot-tete"><div class="depot-titre">${ico} ${esc(titre)} <span class="badge">${fs.length}</span></div>
        <div class="ligne"><label class="btn btn-petit">+ Ajouter<input type="file" multiple hidden data-depot="${cote}" accept=".pdf,.csv,.xlsx,.xlsm,.ofx,.txt,.sta,.mt940,.940,.xml"></label>
        <button class="btn btn-petit" data-ouvrir="${esc(chemin)}" type="button">Ouvrir le dossier</button></div></div>
      ${fs.length ? fs.map((f) => `<div class="fichier"><span class="badge">${esc(f.nom.split(".").pop().toUpperCase())}</span><div>
          <div class="fichier-nom" title="${esc(f.nom)}">${esc(f.nom)}</div>
          <div class="fichier-info">${f.lu ? f.documents.map((d) => `${d.cote === "banque" ? "Relevé" : "Extrait comptable"} ${esc(d.compte)} · ${fdate(d.debut)} → ${fdate(d.fin)} · ${d.lignes} lignes${d.methode === "pdf-ocr" ? " · OCR" : ""}${d.a_verifier ? ` · <span class="badge alerte">${d.a_verifier} à vérifier</span>` : ""}`).join(" — ") || "Aucun tableau reconnu" : "Pas encore lu"}</div>
          ${diagnosticFichier(f)}</div>
          <button class="btn btn-petit btn-danger" title="Retirer ce fichier" data-retirer="${esc(f.chemin)}" type="button">✕</button></div>`).join("")
        : `<div class="depot-vide">Glissez-déposez vos fichiers ici<br><span class="petit">PDF (même scanné), Excel, CSV, OFX</span></div>`}
    </section>`;
  };
  const enCours = t.en_cours;
  const pct = t.total ? Math.round((100 * t.avance) / t.total) : 8;
  $("#vue").innerHTML = `
    ${DEMO ? `<div class="demo-bandeau">Démonstration en ligne sur données fictives — l'application réelle s'installe sur votre poste et ne transmet aucune donnée.</div>` : ""}
    <div class="hero">
      <div><h1>Rapprochement bancaire automatique</h1>
        <p>Déposez le relevé de la banque et l'extrait du compte banque de votre comptabilité : Easy Rappro lit, contrôle, pointe, explique les écarts et prépare les écritures. Vous vérifiez, vous validez.</p>
        <div class="etapes"><span><b>1</b>Déposer</span><span><b>2</b>Vérifier</span><span><b>3</b>Valider</span></div></div>
      <div>
        <button class="btn btn-principal btn-grand" id="lancer" type="button" ${enCours || !info.fichiers.length ? "disabled" : ""}>
          ${enCours ? `<span class="chargement"></span> Analyse en cours…` : "▶ Lancer le rapprochement"}</button>
        ${enCours ? `<div class="petit" style="margin-top:8px">${esc(t.message)}</div><div class="progression"><div style="width:${pct}%"></div></div>
          <button class="btn btn-petit" id="annuler" type="button" style="margin-top:8px" title="Arrête l'analyse à la fin de la page en cours">✕ Annuler l'analyse</button>` : ""}
        ${t.erreur ? `<div class="petit" style="margin-top:8px;color:#FECDCA">Erreur : ${esc(t.erreur)}</div>` : ""}
      </div>
    </div>
    ${!enCours && info.fichiers.length && t.resultat?.bilan ? `<div class="statut-bandeau alerte mt" role="alert"><b>Aucun rapprochement possible.</b> ${esc(t.resultat.bilan)}</div>` : ""}
    <div class="grille g2">
      ${zone("banque", "Relevés bancaires", "", info.dossiers.banque)}
      ${zone("compta", "Extraits comptables", "", info.dossiers.compta)}
    </div>
    <div class="carte mt">
      <div class="ligne espace"><h2 style="margin:0">Rapprochements en cours</h2><span class="muet petit">${info.valides} rapprochement(s) validé(s) · <a href="#historique">historique</a></span></div>
      ${info.brouillons.length ? `<div class="tableau-cadre mt"><table><thead><tr><th>Compte</th><th>Période</th><th>Fichiers</th><th>Créé le</th><th></th></tr></thead><tbody>
        ${info.brouillons.map((b) => `<tr><td><b>${esc(b.intitule)}</b></td><td>${fdate(b.debut)} → ${fdate(b.fin)}</td>
          <td class="petit muet">${b.fichiers.map((f) => esc(f.split(/[\\/]/).pop())).join("<br>")}</td><td>${fdate(b.cree_le)}</td>
          <td class="num"><a class="btn btn-principal btn-petit" href="#rapprochement/${b.id}">Ouvrir</a>
          <button class="btn btn-petit btn-danger" data-suppr="${b.id}" type="button" title="Abandonner ce brouillon">✕</button></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="vide"><div class="gros">⇣</div>Aucun rapprochement en attente. Déposez vos fichiers puis lancez le rapprochement.</div>`}
    </div>
    <p class="muet petit mt">Espace de travail : <a href="#" data-ouvrir="${esc(info.racine)}">${esc(info.racine)}</a></p>`;

  $("#lancer").addEventListener("click", lancerAnalyse);
  $("#annuler")?.addEventListener("click", annulerAnalyse);
  $$("[data-ouvrir]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); ouvrirChemin(b.dataset.ouvrir); }));
  $$("[data-retirer]").forEach((b) => b.addEventListener("click", async () => {
    const question = enCours
      ? "Une analyse est en cours : elle sera arrêtée (à la fin de la page lue) pour retirer ce fichier. Continuer ?"
      : "Retirer ce fichier du dossier à traiter ?";
    if (!await confirmer({ titre: "Retirer le fichier", message: question, ok: "Retirer", danger: true })) return;
    b.disabled = true;
    if (enCours) toast("Arrêt de l'analyse en cours…");
    try {
      await action(() => api("DELETE", "/api/fichiers?chemin=" + encodeURIComponent(b.dataset.retirer)), "Fichier retiré");
    } catch (_) { /* message déjà affiché ; l'écran est rafraîchi */ }
    clearInterval(S.sondage);
    S.autoLance = false; // les fichiers restants (ou un nouveau dépôt) sont relus automatiquement
    vueAccueil();
  }));
  $$("[data-suppr]").forEach((b) => b.addEventListener("click", async () => {
    if (!await confirmer({ titre: "Abandonner le rapprochement", message: "Le rapprochement en cours et vos ajustements seront supprimés. Les fichiers restent dans les dossiers : vous pourrez relancer l'analyse.", ok: "Abandonner", danger: true })) return;
    await action(() => api("DELETE", "/api/sessions/" + b.dataset.suppr));
    vueAccueil();
  }));
  $$("[data-depot]").forEach((inp) => inp.addEventListener("change", () => deposer(inp.dataset.depot, inp.files)));
  $$(".depot").forEach((z) => {
    z.addEventListener("dragover", (e) => { e.preventDefault(); z.classList.add("survol"); });
    z.addEventListener("dragleave", () => z.classList.remove("survol"));
    z.addEventListener("drop", (e) => { e.preventDefault(); z.classList.remove("survol"); deposer(z.dataset.cote, e.dataTransfer.files); });
  });

  // Automatique : de nouveaux fichiers non lus déclenchent l'analyse sans clic.
  const nonLus = info.fichiers.some((f) => !f.lu);
  if (!enCours && nonLus && !S.autoLance && !DEMO) { S.autoLance = true; return lancerAnalyse(); }
  if (enCours) { S.sondage = setInterval(() => suivreTache().catch(() => {}), 1200); }
  else { S.sondage = setInterval(() => surveillerDossiers().catch(() => {}), 5000); }
}

async function deposer(cote, fichiers) {
  if (!fichiers || !fichiers.length) return;
  const fd = new FormData();
  fd.append("cote", cote);
  [...fichiers].forEach((f) => fd.append("fichiers", f));
  await action(() => api("POST", "/api/depot", fd), `${fichiers.length} fichier(s) déposé(s)`);
  S.autoLance = false;
  vueAccueil();
}

async function surveillerDossiers() {
  if (!location.hash.startsWith("#accueil") && location.hash) return;
  const info = await api("GET", "/api/etat");
  const signature = (i) => i.fichiers.map((f) => f.chemin + f.taille).join("|");
  if (S.info && signature(info) !== signature(S.info)) { S.autoLance = false; vueAccueil(); }
}

async function lancerAnalyse() {
  await action(() => api("POST", "/api/analyser"));
  S.avantAnalyse = new Set((S.info?.brouillons || []).map((b) => b.id));
  vueAccueil();
}

async function annulerAnalyse() {
  const b = $("#annuler");
  if (b) { b.disabled = true; b.textContent = "Annulation…"; }
  S.autoLance = true; // annulation volontaire : pas de relance automatique, l'utilisateur relance quand il veut
  try { await action(() => api("POST", "/api/analyser/annuler"), "Annulation demandée : arrêt à la fin de la page en cours"); }
  catch (_) { /* message déjà affiché */ }
}

async function suivreTache() {
  const t = await api("GET", "/api/tache");
  if (t.en_cours) {
    const bar = $(".progression > div");
    if (bar && t.total) bar.style.width = Math.round((100 * t.avance) / t.total) + "%";
    const msg = $(".hero .petit");
    if (msg) msg.textContent = t.message;
    return;
  }
  clearInterval(S.sondage);
  if (t.annulee) { toast("Analyse annulée. Retirez ou ajoutez des fichiers, puis relancez."); vueAccueil(); return; }
  if (t.erreur) toast("Analyse : " + t.erreur, "erreur");
  const r = t.resultat || {};
  (r.erreurs || []).forEach((e) => toast(`${e.fichier} : ${e.erreur}`, "erreur"));
  if ((r.brouillons_anciens || []).length) toast(`${r.brouillons_anciens.length} rapprochement(s) en cours, créé(s) par une version précédente et déjà modifié(s), ont été conservés. Abandonnez-les (✕) pour les refaire avec la version actuelle.`, "erreur");
  (r.orphelins || []).forEach((o) => toast(`${o.fichier} : ${o.cote === "banque" ? "relevé sans extrait comptable correspondant" : "extrait comptable sans relevé correspondant"}`));
  const nouvelles = (r.sessions || []).filter((id) => !(S.avantAnalyse || new Set()).has(id));
  if ((r.sessions || []).length === 1) { location.hash = "#rapprochement/" + r.sessions[0]; return; }
  if (nouvelles.length) toast(`${nouvelles.length} rapprochement(s) prêt(s) à vérifier`, "ok");
  vueAccueil();
}

async function vueChoixSession() {
  const info = await api("GET", "/api/etat");
  if (info.brouillons.length === 1) { location.hash = "#rapprochement/" + info.brouillons[0].id; return; }
  if (!info.brouillons.length) {
    $("#vue").innerHTML = `<div class="vide carte"><div class="gros">⇄</div>Aucun rapprochement en cours.<br><a class="btn btn-principal mt" href="#accueil">Déposer des fichiers</a></div>`;
    return;
  }
  location.hash = "#accueil";
}

/* ── Rapprochement ───────────────────────────────────────────────────────── */
async function vueSession(id, garderOnglet) {
  if (S.sid !== id) { S.selB.clear(); S.selC.clear(); S.selEcarts.clear(); S.recherche = ""; S.lignesVisees = null; if (!garderOnglet) S.onglet = "synthese"; }
  S.sid = id;
  try { S.vue = await api("GET", "/api/sessions/" + id); } catch (e) {
    // Connexion perdue : le rapprochement existe toujours, seul l'affichage attend (le bandeau le dit).
    $("#vue").innerHTML = /Connexion perdue/.test(e.message)
      ? `<div class="vide carte">Le rapprochement s'affichera dès que la connexion sera rétablie.</div>`
      : `<div class="vide carte">Rapprochement introuvable. <a href="#accueil">Retour</a></div>`;
    return;
  }
  if (!S.sugg) await chargerSuggestions();
  bandeauClient(S.vue.entreprise);
  rendreSession();
}

function rendreSession() {
  const v = S.vue, s = v.session, e = v.etat;
  const valide = s.statut === "valide";
  const nbEcarts = e.nb_non_pointees_banque + e.nb_non_pointees_compta;
  const alertes = v.controles.filter((c) => c.statut === "alerte" || c.statut === "erreur").length;
  const st = { equilibre: ["ok", "✓", "Équilibré"], arrondi: ["ok", "≈", "Équilibré à l'arrondi près"], ecart: ["erreur", "!", "Écart à justifier"] }[e.statut];
  $("#vue").innerHTML = `
    <div class="ligne espace">
      <div><h1>${esc(s.compte.intitule || "Compte " + s.banque.numero_compte)}</h1>
        <div class="muet">Compte comptable <b>${esc(s.compte.compte_comptable || s.compta.numero_compte)}</b> · du <b>${fdate(s.debut)}</b> au <b>${fdate(s.fin)}</b> · ${esc(devise())}
        ${valide ? ` · <span class="badge ok">Validé le ${fdate(s.valide_le)}</span>` : ` · <span class="badge info">Brouillon</span>`}</div></div>
      <div class="ligne">
        <span id="nav-rappro" class="ligne" style="gap:4px"></span>
        <button class="btn" type="button" id="apercu">Aperçu PDF</button>
        ${valide ? "" : `<button class="btn btn-principal btn-grand" id="valider" type="button">✓ Valider et générer</button>`}
      </div>
    </div>
    <div class="grille g4 mt">
      <div class="carte kpi"><span class="kpi-lib">Solde banque</span><span class="kpi-val">${fmt(e.banque.solde)}</span><span class="muet petit">relevé au ${fdate(s.fin)}</span></div>
      <div class="carte kpi"><span class="kpi-lib">Solde comptable</span><span class="kpi-val">${fmt(e.compta.solde)}</span><span class="muet petit">grand livre au ${fdate(s.fin)}</span></div>
      <div class="carte kpi"><span class="kpi-lib">Pointage</span><span class="kpi-val">${e.nb_pointages} <span class="muet petit">corresp.</span></span><span class="muet petit">${nbEcarts} opération(s) non rapprochée(s)</span></div>
      <div class="carte kpi"><span class="kpi-lib">Écart final</span><span class="kpi-val ${e.statut === "ecart" ? "neg" : ""}">${fmt(e.ecart, 2)}</span><span class="badge ${st[0]}">${st[1]} ${st[2]}</span></div>
    </div>
    <div class="onglets" role="tablist">
      ${[["synthese", "Synthèse", alertes ? `<span class="badge alerte">${alertes}</span>` : ""],
         ["ecarts", "Écarts à traiter", nbEcarts ? `<span class="badge">${nbEcarts}</span>` : ""],
         ["pointage", "Pointage", ""], ["ecritures", "Écritures à passer", v.ecritures.length ? `<span class="badge ok">${v.ecritures.length}</span>` : ""],
         ["sources", "Données lues", ""], ["journal", "Journal", ""]]
        .map(([k, l, b]) => `<button class="onglet ${S.onglet === k ? "actif" : ""}" data-onglet="${k}" role="tab" type="button">${l}${b}</button>`).join("")}
    </div>
    <div id="onglet"></div>`;
  $$("[data-onglet]").forEach((b) => b.addEventListener("click", () => { S.onglet = b.dataset.onglet; S.lignesVisees = null; rendreSession(); }));
  majNavRappro();
  if ($("#valider")) $("#valider").addEventListener("click", dialogueValidation);
  $("#apercu").addEventListener("click", () => (DEMO ? toast("Démo : l'aperçu PDF est généré par l'application installée.") : voirApercu(s.id)));
  ({ synthese: ongletSynthese, ecarts: ongletEcarts, pointage: ongletPointage, ecritures: ongletEcritures,
     sources: ongletSources, journal: ongletJournal })[S.onglet]();
}

async function majVue(promesse, msg) {
  const v = await action(() => promesse, msg);
  if (v && v.session) { S.vue = v; rendreSession(); }
  chargerSuggestions().catch(() => {});
}

function ongletSynthese() {
  const v = S.vue, s = v.session, e = v.etat;
  const st = { equilibre: "ok", arrondi: "ok", ecart: "erreur" }[e.statut];
  const ligneAj = (a) => `<div class="etat-ligne"><div>${esc(a.categorie || a.libelle)}<div class="muet">${fdate(a.date)} · ${esc(a.libelle)}</div></div><div class="num ${a.flux < 0 ? "neg" : ""}">${fmt(a.flux)}</div></div>`;
  const c1 = v.controles.find((c) => c.code === "C1");
  const prec = s.precedent || {};
  $("#onglet").innerHTML = `
    <div class="statut-bandeau ${st}"><span class="gros">${e.statut === "ecart" ? "⚠" : "✓"}</span>
      <div>${e.statut === "equilibre" ? "Rapprochement équilibré : le solde comptable rapproché est égal au solde bancaire rapproché." :
        e.statut === "arrondi" ? `Équilibré à l'arrondi près (écart de ${fmt(e.ecart, 2)} ${esc(devise())}).` :
        `Écart de ${fmt(e.ecart)} ${esc(devise())} à justifier : voir l'onglet « Écarts à traiter » ou « Pointage ».`}</div></div>
    <div class="etat mt carte" style="padding:0">
      <div><h3>Comptabilité — compte ${esc(s.compte.compte_comptable || s.compta.numero_compte)}</h3>
        <div class="etat-ligne"><b>Solde au ${fdate(s.fin)}</b><b class="num">${fmt(e.compta.solde)}</b></div>
        ${e.compta.ajustements.length || e.compta.a_justifier.length ? "" : `<div class="muet petit">Aucun ajustement</div>`}
        ${e.compta.ajustements.map(ligneAj).join("")}${e.compta.a_justifier.map(ligneAj).join("")}
        <div class="etat-ligne fort"><span>Solde rapproché</span><span class="num">${fmt(e.compta.solde_rapproche)}</span></div></div>
      <div><h3>Banque — relevé ${esc(s.banque.numero_compte)}</h3>
        <div class="etat-ligne"><b>Solde au ${fdate(s.fin)}</b><b class="num">${fmt(e.banque.solde)}</b></div>
        ${e.banque.ajustements.length ? "" : `<div class="muet petit">Aucun suspens</div>`}
        ${e.banque.ajustements.map(ligneAj).join("")}
        <div class="etat-ligne fort"><span>Solde rapproché</span><span class="num">${fmt(e.banque.solde_rapproche)}</span></div></div>
    </div>
    <div class="grille g2 mt">
      <div class="carte explication"><h2>Analyse de l'expert</h2>${v.explication.map((p) => `<p>${esc(p)}</p>`).join("")}</div>
      <div class="carte"><h2>Contrôles</h2>${v.controles.map((c) => `<div class="controle"><span class="controle-ico ${c.statut}">${{ ok: "✓", alerte: "!", erreur: "✕", info: "i" }[c.statut]}</span>
        <div><b>${esc(c.titre)}</b><div class="muet petit">${esc(c.message)}</div></div></div>`).join("")}</div>
    </div>
    <div class="grille g2 mt">
      <details class="carte" id="details-precedent" ${c1 && c1.statut === "info" ? "open" : ""}><summary><b>Rapprochement précédent</b> <span class="muet petit">— active le contrôle de continuité des soldes</span></summary>
        <form id="f-prec" class="grille g3 mt">
          <div class="champ"><label for="p-fin">Arrêté au</label><input id="p-fin" type="date" value="${esc((prec.fin || "").slice(0, 10))}"></div>
          <div class="champ"><label for="p-b">Solde du relevé bancaire</label><input id="p-b" type="text" inputmode="decimal" value="${esc(prec.solde_banque ?? "")}" placeholder="ex. 5 250 000"></div>
          <div class="champ"><label for="p-c">Solde comptable</label><input id="p-c" type="text" inputmode="decimal" value="${esc(prec.solde_compta ?? "")}" placeholder="ex. 5 249 999,57"></div>
          <div><button class="btn btn-principal" type="submit">Enregistrer</button></div>
        </form>
        <p class="muet petit">Soldes de clôture (relevé et comptabilité) du dernier état validé. Leur différence est le total des suspens de cet état : elle est reportée et pointée sur l'opération bancaire qui la dénoue. Après votre première validation, soldes et suspens sont repris automatiquement.</p></details>
      <details class="carte"><summary><b>Compte rapproché</b> <span class="muet petit">— mémorisé pour les prochaines fois</span></summary>
        <form id="f-compte" class="grille g2 mt">
          <div class="champ"><label for="c-int">Intitulé</label><input id="c-int" type="text" value="${esc(s.compte.intitule)}"></div>
          <div class="champ"><label for="c-bq">Banque</label><input id="c-bq" type="text" list="dl-banques" value="${esc(s.compte.banque)}"></div>
          <div class="champ"><label for="c-cc">Compte comptable</label><input id="c-cc" type="text" list="dl-comptes" value="${esc(s.compte.compte_comptable)}"></div>
          <div class="champ"><label for="c-j">Journal de banque</label><input id="c-j" type="text" list="dl-journaux" value="${esc(s.compte.journal)}"></div>
          <div class="champ"><label for="c-dev">Devise</label><input id="c-dev" type="text" value="${esc(s.compte.devise)}"></div>
          <div class="champ" style="justify-content:end"><button class="btn btn-principal" type="submit">Enregistrer</button></div>
        </form></details>
    </div>`;
  if (S.ouvrirPrecedent) { // « Voir » depuis l'écart d'ouverture : le formulaire à remplir, directement
    S.ouvrirPrecedent = false;
    const d = $("#details-precedent");
    d.open = true;
    d.scrollIntoView({ behavior: "smooth", block: "center" });
    $("#p-fin").focus({ preventScroll: true });
  }
  $("#f-prec").addEventListener("submit", (ev) => {
    ev.preventDefault();
    majVue(api("POST", `/api/sessions/${s.id}/precedent`, { fin: $("#p-fin").value, solde_banque: $("#p-b").value, solde_compta: $("#p-c").value }), "Rapprochement précédent enregistré");
  });
  $("#f-compte").addEventListener("submit", (ev) => {
    ev.preventDefault();
    majVue(api("POST", `/api/sessions/${s.id}/compte`, { intitule: $("#c-int").value, banque: $("#c-bq").value,
      compte_comptable: $("#c-cc").value, journal: $("#c-j").value, devise: $("#c-dev").value }), "Compte enregistré");
  });
}

function lignesNonPointees() {
  const s = S.vue.session;
  const pointes = new Set(s.pointages.flatMap((p) => [...p.banque, ...p.compta]));
  return [...s.banque.lignes, ...s.compta.lignes].filter((l) => !pointes.has(l.id));
}

/* Écarts à traiter : d'abord d'où vient l'écart (décomposition exacte calculée par le moteur), puis les points à
   vérifier, puis les opérations non rapprochées, regroupées par ce qu'il faut en faire. */
const GROUPES_ECART = [
  { cle: "a_comptabiliser", cote: "banque", titre: "Opérations bancaires à enregistrer en comptabilité",
    aide: "La banque les a passées, votre comptabilité pas encore (frais, agios, virements reçus…). Easy Rappro propose le compte ; elles deviennent les « Écritures à passer »." },
  { cle: "suspens_compta", cote: "compta", titre: "Écritures comptables pas encore passées à la banque",
    aide: "Chèques émis non encaissés, virements en cours… C'est normal en fin de période : elles sont reportées sur le rapprochement suivant." },
  { cle: "autres_banque", cote: "banque", titre: "Opérations bancaires mises en attente ou ignorées",
    aide: "Vous avez choisi de les reporter ou de les ignorer." },
];
function groupeDe(l, s) {
  const a = (s.classements[l.id] || {}).action;
  if (l.cote === "compta") return "suspens_compta";
  return a === "a_comptabiliser" ? "a_comptabiliser" : "autres_banque";
}

function carteAnalyseEcart() {
  const v = S.vue, a = v.analyse_ecart, dev = devise();
  if (!a) return "";
  const equilibre = a.statut !== "ecart";
  const parts = a.parts.map((x) => `<div class="ecart-part">
      <div class="ecart-part-montant num ${x.montant < 0 ? "neg" : ""}">${x.montant === null ? "?" : fmt(x.montant, 2)}</div>
      <div><b>${esc(x.titre)}</b><div class="muet petit">${esc(x.explication)}</div>
        ${(x.indices || []).map((i) => `<div class="petit">→ ${esc(i)}</div>`).join("")}
        ${x.codes ? `<div class="petit">Ensembles : ${x.codes.map((c) => `<button class="badge info" data-aller-code="${esc(c)}" type="button" style="border:0;cursor:pointer">${esc(c)}</button>`).join(" ")}</div>` : ""}</div>
      <button class="btn btn-petit" data-aller="${x.onglet}" data-part="${x.cle}" type="button">${x.cle === "ouverture" ? "Saisir le précédent" : "Voir"}</button></div>`).join("");
  const verifs = a.verifications.map((x, i) => `<div class="ecart-part">
      <div class="ecart-part-montant">⚑</div>
      <div><b>${esc(x.titre)}</b><div class="muet petit">${esc(x.explication)}</div></div>
      <div class="ligne" style="gap:6px;justify-content:flex-end">${x.type === "quasi" && S.vue.session.statut !== "valide"
        ? `<button class="btn btn-petit ${x.frais ? "btn-principal" : ""}" data-verif="${i}" type="button">${x.frais ? "Pointer avec frais" : "Pointer"}</button>` : ""}
        <button class="btn btn-petit" data-voir-lignes="${i}" type="button">Voir les lignes</button></div></div>`).join("");
  return `<div class="carte" style="margin-bottom:14px">
    <div class="ligne espace"><h2 style="margin:0">D'où vient l'écart ?</h2>
      <span class="badge ${equilibre ? "ok" : "alerte"}" style="font-size:14px">Écart final ${fmt(a.ecart, 2)} ${esc(dev)} · ${a.statut === "equilibre" ? "équilibré" : a.statut === "arrondi" ? "arrondi" : "à justifier"}</span></div>
    <p class="muet petit">Pointer deux lignes ne change pas l'écart : les opérations non rapprochées ci-dessous y sont déjà comptées, de part et d'autre. L'écart restant se décompose exactement ainsi :</p>
    ${parts || `<div class="ecart-part"><div class="ecart-part-montant">0</div><div><b>Rien d'inexpliqué</b><div class="muet petit">Les deux documents se tiennent et chaque différence est une opération listée ci-dessous.</div></div><span></span></div>`}
    ${verifs ? `<h3 class="mt" style="margin-bottom:4px">Points à vérifier avant de valider</h3><p class="muet petit" style="margin-top:0">Ils ne changent pas l'écart, mais fausseraient les écritures proposées.</p>${verifs}` : ""}
  </div>`;
}

function ongletEcarts() {
  const s = S.vue.session;
  const valide = s.statut === "valide";
  const toutes = lignesNonPointees();
  S.filtreEcarts = S.filtreEcarts || { cote: "tout", groupe: "tout", q: "", affichage: "groupes" };
  const F = S.filtreEcarts;
  const opt = (v, l, cur) => `<option value="${v}" ${cur === v ? "selected" : ""}>${l}</option>`;
  const puces = (nom, choix) => choix.map(([k, l]) => `<button class="puce ${F[nom] === k ? "actif" : ""}" data-fe="${nom}:${k}" type="button">${l}</button>`).join("");
  $("#onglet").innerHTML = carteAnalyseEcart() + (toutes.length ? `
    <div class="carte" style="padding:12px 14px">
      <div class="ligne espace"><h2 style="margin:0">Opérations non rapprochées <span class="badge">${toutes.length}</span></h2>
        <input id="fe-q" type="search" placeholder="Filtrer : libellé, montant, date…" value="${esc(F.q)}" style="max-width:300px" aria-label="Filtrer les opérations"></div>
      <div class="ligne mt" style="gap:14px"><span class="filtres">${puces("cote", [["tout", "Tout"], ["banque", "Banque"], ["compta", "Comptabilité"]])}</span>
        <span class="filtres">${puces("groupe", [["tout", "Tous traitements"], ["a_comptabiliser", "À enregistrer"], ["suspens_compta", "Suspens comptables"], ["autres_banque", "En attente / ignorées"]])}</span>
        <span class="filtres">${puces("affichage", [["groupes", "Grouper"], ["liste", "Liste simple"]])}</span></div>
      ${valide ? "" : `<div class="barre-lot mt" id="barre-lot" hidden>
        <b id="nb-sel"></b><span class="muet petit">Appliquer aux lignes cochées :</span>
        <input id="m-cat" type="text" list="dl-categories" placeholder="Catégorie" style="max-width:220px">
        <input id="m-cpt" type="text" list="dl-comptes" placeholder="Compte" style="max-width:110px">
        <select id="m-act" style="max-width:190px"><option value="">Traitement…</option>${opt("a_comptabiliser", "À comptabiliser")}${opt("suspens", "Suspens (reporter)")}${opt("ignorer", "Ignorer")}</select>
        <label class="petit"><input id="m-mem" type="checkbox"> Mémoriser comme règle</label>
        <button class="btn btn-principal btn-petit" id="m-app" type="button">Appliquer</button>
        <button class="btn btn-petit" id="m-vider" type="button">Décocher</button></div>`}
      <div id="groupes-ecarts"></div></div>`
    : `<div class="vide carte"><div class="gros">✓</div>Toutes les opérations sont rapprochées.</div>`);

  const rendreGroupes = () => {
    const saisie = (F.q || "").trim().replace(/(\d)[\s  '](?=\d{3}(?!\d))/g, "$1");
    const termes = saisie.split(/\s+/).filter(Boolean).map((q) => critere(q, new Set()));
    const visibles = toutes.filter((l) => (F.cote === "tout" || l.cote === F.cote) && (F.groupe === "tout" || groupeDe(l, s) === F.groupe)
      && termes.every((f) => f(l)));
    // « Liste simple » : un seul tableau, trié par date, avec une colonne Côté ; « Grouper » : par traitement et catégorie.
    const groupes = F.affichage === "liste"
      ? [{ cle: "liste", titre: "Toutes les opérations non rapprochées", aide: "Triées par date. « Grouper » les range par ce qu'il faut en faire.", liste: true }]
      : GROUPES_ECART;
    const html = groupes.map((g) => {
      const ls = g.liste ? [...visibles].sort((a, b) => (a.date || "").localeCompare(b.date || "")) : visibles.filter((l) => groupeDe(l, s) === g.cle);
      if (!ls.length) return "";
      // Sous-groupes par catégorie (banque à enregistrer) pour lire d'un coup d'œil : frais, agios, à identifier…
      const parCat = {};
      ls.forEach((l) => { const c = (s.classements[l.id] || {}).categorie || "Sans catégorie"; (parCat[c] = parCat[c] || []).push(l); });
      const cats = g.cle === "a_comptabiliser" ? Object.entries(parCat) : [["", ls]];
      const total = ls.reduce((a, l) => a + l.flux, 0);
      return `<div class="groupe-ecart mt"><div class="groupe-tete">
          ${valide ? "" : `<input type="checkbox" data-sel-groupe="${g.cle}" aria-label="Cocher tout le groupe">`}
          <div style="flex:1"><b>${g.titre}</b> <span class="badge">${ls.length}</span><div class="muet petit">${g.aide}</div></div>
          <div class="num ${total < 0 ? "neg" : ""}"><b>${fmt(total)}</b></div></div>
        <div class="tableau-cadre"><table><thead><tr>${valide ? "" : "<th></th>"}${g.liste ? "<th>Côté</th>" : ""}<th>Date</th><th>Libellé</th><th class="num">Montant</th><th>Catégorie</th><th>Compte</th><th>Traitement</th></tr></thead><tbody>
        ${cats.map(([cat, lc]) => `${cat ? `<tr class="sous-total"><td colspan="${(valide ? 2 : 3) + (g.liste ? 1 : 0)}">${esc(cat)} · ${lc.length} ligne(s)</td><td class="num">${fmt(lc.reduce((a, l) => a + l.flux, 0))}</td><td colspan="3"></td></tr>` : ""}
          ${lc.map((l) => { const c = s.classements[l.id] || {};
            return `<tr data-id="${l.id}" data-groupe="${g.cle}" class="${l.a_verifier ? "alerte-ligne" : ""}">
            ${valide ? "" : `<td><input type="checkbox" data-sel="${l.id}" ${S.selEcarts.has(l.id) ? "checked" : ""} aria-label="Cocher"></td>`}
            ${g.liste ? `<td><span class="badge ${l.cote === "banque" ? "info" : ""}">${l.cote === "banque" ? "Banque" : "Compta"}</span></td>` : ""}
            <td>${fdate(l.date)}</td><td class="lib" title="${esc(l.libelle)}">${esc(l.libelle)} <span class="muet petit">${l.id}</span></td>
            <td class="num ${l.flux < 0 ? "neg" : ""}">${fmt(l.flux)}</td>
            <td><input type="text" list="dl-categories" data-champ="categorie" value="${esc(c.categorie)}" ${valide ? "disabled" : ""}></td>
            <td style="width:110px"><input type="text" list="dl-comptes" data-champ="compte" value="${esc(c.compte)}" ${valide ? "disabled" : ""}></td>
            <td style="width:180px"><select data-champ="action" ${valide ? "disabled" : ""}>${opt("a_comptabiliser", "À comptabiliser", c.action)}${opt("suspens", "Suspens (reporter)", c.action)}${opt("ignorer", "Ignorer", c.action)}</select></td></tr>`; }).join("")}`).join("")}
        </tbody></table></div></div>`;
    }).join("");
    $("#groupes-ecarts").innerHTML = html || `<p class="muet mt">Aucune opération ne correspond aux filtres.</p>`;
    brancherLignes();
  };

  const majBarre = () => {
    const b = $("#barre-lot");
    if (!b) return;
    b.hidden = !S.selEcarts.size;
    $("#nb-sel").textContent = `${S.selEcarts.size} ligne(s) cochée(s)`;
  };
  const brancherLignes = () => {
    if (valide) return;
    $$("[data-sel]").forEach((cb) => cb.addEventListener("change", () => { cb.checked ? S.selEcarts.add(cb.dataset.sel) : S.selEcarts.delete(cb.dataset.sel); majBarre(); }));
    $$("[data-sel-groupe]").forEach((cb) => cb.addEventListener("change", () => {
      $$(`tr[data-groupe="${cb.dataset.selGroupe}"] [data-sel]`).forEach((x) => { x.checked = cb.checked; cb.checked ? S.selEcarts.add(x.dataset.sel) : S.selEcarts.delete(x.dataset.sel); });
      majBarre();
    }));
    $$("#groupes-ecarts [data-champ]").forEach((inp) => inp.addEventListener("change", () => {
      const id = inp.closest("tr").dataset.id;
      const corps = { ligne: id, [inp.dataset.champ]: inp.value };
      if (inp.dataset.champ === "compte") {
        const cat = S.sugg?.comptes.find((x) => x.compte === inp.value);
        const champCat = inp.closest("tr").querySelector("[data-champ=categorie]");
        if (cat && cat.libelle && !champCat.value) corps.categorie = cat.libelle;
      }
      majVue(api("POST", `/api/sessions/${S.sid}/classer`, corps), "Enregistré");
    }));
    majBarre();
  };

  if (toutes.length) rendreGroupes(); // rapprochement complet : pas de liste, mais les boutons doivent marcher
  $$("[data-fe]").forEach((b) => b.addEventListener("click", () => { const [k, v] = b.dataset.fe.split(":"); F[k] = v; ongletEcarts(); }));
  let minuterie;
  const q = $("#fe-q");
  if (q) q.addEventListener("input", () => { clearTimeout(minuterie); minuterie = setTimeout(() => { F.q = q.value; rendreGroupes(); }, 150); });
  $$("[data-aller]").forEach((b) => b.addEventListener("click", () => {
    S.onglet = b.dataset.aller;
    S.ouvrirPrecedent = b.dataset.part === "ouverture";
    rendreSession();
  }));
  $$("[data-aller-code]").forEach((b) => b.addEventListener("click", () => { S.recherche = b.dataset.allerCode; S.onglet = "pointage"; rendreSession(); }));
  const verifs = S.vue.analyse_ecart ? S.vue.analyse_ecart.verifications : [];
  $$("[data-voir-lignes]").forEach((b) => b.addEventListener("click", () => {
    const x = verifs[+b.dataset.voirLignes];
    // Pointage limité aux lignes du point à vérifier (bandeau « Tout afficher » pour revenir à la liste complète).
    S.recherche = x.code || "";
    S.lignesVisees = x.code ? null : new Set([...x.banque, ...x.compta]);
    S.vuePointage = "listes"; S.sens = "tout";
    if (!x.code && x.type !== "info") { S.selB = new Set(x.banque); S.selC = new Set(x.compta); }
    S.onglet = "pointage"; rendreSession();
  }));
  $$("[data-verif]").forEach((b) => b.addEventListener("click", () => {
    const x = verifs[+b.dataset.verif];
    majVue(api("POST", `/api/sessions/${S.sid}/pointer`, { banque: x.banque, compta: x.compta, frais: !!x.frais }),
      x.frais ? "Pointé : la différence est proposée en frais bancaires" : "Pointé");
  }));
  if (valide || !toutes.length) return;
  $("#m-app").addEventListener("click", () => {
    if (!S.selEcarts.size) return;
    const corps = { lignes: [...S.selEcarts], categorie: $("#m-cat").value || null, compte: $("#m-cpt").value || null,
      action: $("#m-act").value || null, memoriser: $("#m-mem").checked };
    if (!corps.categorie && !corps.compte && !corps.action) return toast("Choisissez une catégorie, un compte ou un traitement à appliquer.");
    majVue(api("POST", `/api/sessions/${S.sid}/classer`, corps), `Appliqué à ${S.selEcarts.size} ligne(s)`);
    S.selEcarts.clear();
  });
  $("#m-vider").addEventListener("click", () => { S.selEcarts.clear(); rendreGroupes(); });
}

/* Recherche : texte (libellé, pièce, référence), montant (« 1 250 000 », « 12,50 »), date (« 15/10 », « 15/10/2026 »,
   « 10/2026 »), ou code de lettrage (« AB »). Plusieurs critères séparés par des espaces se cumulent. */
const sansAccent = (t) => String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
function nombreSaisi(q) {
  let t = q.replace(/[\s'  ]/g, "");
  if (!/^[-−]?\d[\d.,]*$/.test(t)) return null;
  t = t.replace("−", "-");
  if (/,\d{1,2}$/.test(t)) t = t.replace(/\./g, "").replace(",", ".");
  else if (/\.\d{1,2}$/.test(t) && !/\.\d{3}\./.test(t)) t = t.replace(/,/g, "");
  else t = t.replace(/[.,]/g, "");
  const n = Number(t);
  return Number.isFinite(n) ? Math.abs(n) : null;
}
function critere(q, codes) {
  if (codes.has(q.toUpperCase())) return (l, g) => g && g.p.code === q.toUpperCase();
  const d = q.match(/^(\d{1,2})\/(\d{1,2})(?:\/(\d{2,4}))?$/) || q.match(/^()(\d{1,2})\/(\d{4})$/);
  if (d) {
    const [, j, m, a] = d;
    const ok = (iso) => { if (!iso) return false; const [aa, mm, jj] = iso.slice(0, 10).split("-");
      return (!j || +jj === +j) && +mm === +m && (!a || aa.endsWith(a)); };
    return (l) => ok(l.date) || ok(l.date_valeur);
  }
  const n = nombreSaisi(q);
  const txt = sansAccent(q);
  return (l) => (n !== null && Math.abs(Math.abs(l.flux) - n) < 0.005)
    || sansAccent([l.libelle, l.piece, l.reference, l.id].join(" ")).includes(txt);
}

function ongletPointage() {
  const s = S.vue.session;
  const valide = s.statut === "valide";
  const groupe = {};
  s.pointages.forEach((p) => [...p.banque, ...p.compta].forEach((id) => { groupe[id] = { p }; }));
  const codes = new Set(s.pointages.map((p) => p.code));
  $("#onglet").innerHTML = `
    <p class="muet">Sélectionnez une ou plusieurs lignes de chaque côté puis « Pointer ». Chaque ensemble rapproché porte un code de lettrage (AA, AB…) : cliquez-le pour voir ses lignes. <button class="btn btn-petit" id="relancer" type="button" ${valide ? "disabled" : ""}>↻ Relancer le pointage automatique</button></p>
    <div class="recherche ligne"><input id="recherche" type="search" placeholder="Rechercher : libellé, montant (1 250 000), date (15/10), lettrage (AB)…" value="${esc(S.recherche || "")}" aria-label="Rechercher des écritures" style="flex:1;min-width:240px">
      <span class="muet petit" id="nb-trouves"></span></div>
    <div class="ligne mt" style="gap:14px">
      <span class="filtres">${[["listes", "Deux colonnes"], ["ensembles", "Par ensemble lettré"]].map(([k, l]) => `<button class="puce ${(S.vuePointage || "listes") === k ? "actif" : ""}" data-vue-pt="${k}" type="button">${l}</button>`).join("")}</span>
      <span class="filtres">${[["tout", "Entrées et sorties"], ["entrees", "Entrées"], ["sorties", "Sorties"]].map(([k, l]) => `<button class="puce ${(S.sens || "tout") === k ? "actif" : ""}" data-sens="${k}" type="button">${l}</button>`).join("")}</span>
      ${(S.vuePointage || "listes") === "ensembles" ? `<span class="filtres">${[["tout", "Tous"], ["auto", "Automatiques"], ["manuel", "Manuels"], ["ecart", "Avec différence"]].map(([k, l]) => `<button class="puce ${(S.modePt || "tout") === k ? "actif" : ""}" data-mode-pt="${k}" type="button">${l}</button>`).join("")}</span>` : ""}
    </div>
    <div class="pointage mt" id="listes"></div>
    ${valide ? "" : `<div class="barre-pointage" id="barre"></div>`}`;

  const rendreListes = () => {
    // « 1 250 000 » est un seul montant : on recolle les groupes de trois chiffres avant de découper.
    const saisie = (S.recherche || "").trim().replace(/(\d)[\s\u00a0\u202f'](?=\d{3}(?!\d))/g, "$1");
    const termes = saisie.split(/\s+/).filter(Boolean).map((q) => critere(q, codes));
    const sensOk = (l) => (S.sens || "tout") === "tout" || ((S.sens === "entrees") === (l.flux > 0));
    const vise = (l) => !S.lignesVisees || S.lignesVisees.has(l.id);
    const garde = (l) => vise(l) && sensOk(l) && termes.every((f) => f(l, groupe[l.id]));
    if ((S.vuePointage || "listes") === "ensembles") return rendreEnsembles(garde);
    const ref = [...S.selB].map((id) => s.banque.lignes.find((l) => l.id === id)).filter(Boolean);
    const montantsRef = new Set(ref.map((l) => l.flux));
    let trouves = 0;
    const liste = (cote, lignes) => {
      const f = termes.length || S.lignesVisees ? "toutes" : S.filtre[cote];
      const visibles = lignes.filter((l) => (f === "toutes" || (f === "libres" ? !groupe[l.id] : !!groupe[l.id])) && garde(l));
      trouves += visibles.length;
      const sel = cote === "banque" ? S.selB : S.selC;
      return `<div class="carte" style="padding:12px"><div class="ligne espace"><h2 style="margin:0">${cote === "banque" ? "Banque" : "Comptabilité"}</h2>
        <div class="filtres">${termes.length ? `<span class="muet petit">${visibles.length} résultat(s)</span>` : [["libres", "Non pointées"], ["pointees", "Pointées"], ["toutes", "Toutes"]].map(([k, l]) =>
          `<button class="puce ${f === k ? "actif" : ""}" data-filtre="${cote}:${k}" type="button">${l}</button>`).join("")}</div></div>
        <div class="tableau-cadre mt" style="max-height:58vh"><table><thead><tr><th>Date</th><th>Libellé</th><th class="num">Montant</th><th>Lettrage</th></tr></thead><tbody>
        ${visibles.map((l) => { const g = groupe[l.id]; const sugg = cote === "compta" && !g && montantsRef.has(l.flux);
          return `<tr data-cote="${cote}" data-id="${l.id}" class="${sel.has(l.id) ? "sel" : ""} ${l.a_verifier ? "alerte-ligne" : ""}" style="${g || valide ? "" : "cursor:pointer"}${sugg ? ";outline:2px solid var(--accent);outline-offset:-2px" : ""}">
            <td>${fdate(l.date)}</td><td class="lib" title="${esc(l.libelle + (l.piece ? " · " + l.piece : ""))}">${esc(l.libelle)}${l.piece ? `<div class="muet petit">${esc(l.piece)}</div>` : ""}</td>
            <td class="num ${l.flux < 0 ? "neg" : ""}">${fmt(l.flux)}</td>
            <td style="white-space:nowrap">${g ? `<button class="badge ${g.p.mode === "manuel" ? "info" : "ok"}" data-code="${esc(g.p.code)}" title="${esc(g.p.motif)} — cliquer pour voir l'ensemble" type="button" style="border:0;cursor:pointer">${esc(g.p.code)}</button>${valide ? "" : ` <button class="btn btn-petit" data-depointer="${esc(g.p.code)}" type="button" title="Dépointer l'ensemble ${esc(g.p.code)}">✕</button>`}` : ""}</td></tr>`; }).join("")
          || `<tr><td colspan="4" class="muet">Aucune ligne</td></tr>`}</tbody></table></div></div>`;
    };
    $("#listes").innerHTML = liste("banque", s.banque.lignes) + liste("compta", s.compta.lignes);
    $("#nb-trouves").innerHTML = S.lignesVisees
      ? `<span class="badge info">Lignes du point à vérifier : ${trouves}</span> <button class="btn btn-petit" id="tout-afficher" type="button">Tout afficher</button>`
      : termes.length ? `${trouves} écriture(s) trouvée(s)` : "";
    $("#tout-afficher")?.addEventListener("click", () => { S.lignesVisees = null; rendreListes(); });
    const tot = (set, lignes) => [...set].reduce((a, id) => a + (lignes.find((l) => l.id === id)?.flux || 0), 0);
    const tb = tot(S.selB, s.banque.lignes), tc = tot(S.selC, s.compta.lignes);
    if (!valide) $("#barre").innerHTML = `<div class="ligne"><span>Banque : <b>${S.selB.size}</b> ligne(s) · <b class="num">${fmt(tb)}</b></span>
        <span>Compta : <b>${S.selC.size}</b> ligne(s) · <b class="num">${fmt(tc)}</b></span>
        <span>Différence : <b class="num ${Math.abs(tb - tc) > 0.001 ? "neg" : ""}">${fmt(tb - tc, 2)}</b></span></div>
        <div class="ligne"><button class="btn" id="vider" type="button">Effacer la sélection</button>
        ${S.selB.size && S.selC.size && tb < tc - 0.001 ? `<button class="btn" id="pointer-frais" type="button" title="La banque a débité plus que la comptabilité : la différence est proposée en frais bancaires">⇄ Pointer avec frais</button>` : ""}
        <button class="btn btn-principal" id="pointer" type="button" ${S.selB.size && S.selC.size ? "" : "disabled"}>⇄ Pointer</button></div>`;
    $$("[data-filtre]").forEach((b) => b.addEventListener("click", () => { const [c, k] = b.dataset.filtre.split(":"); S.filtre[c] = k; rendreListes(); }));
    $$("[data-code]").forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); S.recherche = b.dataset.code; $("#recherche").value = S.recherche; rendreListes(); }));
    $$("[data-depointer]").forEach((b) => b.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      if (!await confirmer({ titre: `Dépointer l'ensemble ${b.dataset.depointer}`, message: "Toutes ses lignes, des deux côtés, redeviennent non rapprochées. L'opération est tracée dans le journal d'audit.", ok: "Dépointer", danger: true })) return;
      majVue(api("DELETE", `/api/sessions/${S.sid}/pointages/${encodeURIComponent(b.dataset.depointer)}`), `Ensemble ${b.dataset.depointer} dépointé`);
    }));
    if (!valide) {
      $$("#listes tr[data-id]").forEach((tr) => tr.addEventListener("click", () => {
        if (groupe[tr.dataset.id]) return;
        const set = tr.dataset.cote === "banque" ? S.selB : S.selC;
        set.has(tr.dataset.id) ? set.delete(tr.dataset.id) : set.add(tr.dataset.id);
        rendreListes();
      }));
      $("#vider").addEventListener("click", () => { S.selB.clear(); S.selC.clear(); rendreListes(); });
      const pointer = async (frais) => {
        await majVue(api("POST", `/api/sessions/${S.sid}/pointer`, { banque: [...S.selB], compta: [...S.selC], frais }),
          frais ? "Pointé : la différence est proposée en frais bancaires" : "Pointage enregistré");
        S.selB.clear(); S.selC.clear(); if (S.onglet === "pointage") ongletPointage();
      };
      $("#pointer").addEventListener("click", () => pointer(false));
      if ($("#pointer-frais")) $("#pointer-frais").addEventListener("click", () => pointer(true));
    }
  };
  /* Vue « par ensemble lettré » : une ligne par ensemble, ses lignes banque en face de ses lignes compta. */
  const rendreEnsembles = (garde) => {
    const idx = Object.fromEntries([...s.banque.lignes, ...s.compta.lignes].map((l) => [l.id, l]));
    const manuel = (p) => p.mode === "manuel" || (p.motif || "").startsWith("Pointage manuel");
    const ens = s.pointages.filter((p) => {
      const m = S.modePt || "tout";
      if (m === "auto" && manuel(p)) return false;
      if (m === "manuel" && !manuel(p)) return false;
      if (m === "ecart" && !Number(p.ecart)) return false;
      return [...p.banque, ...p.compta].some((id) => idx[id] && garde(idx[id]));
    });
    const cel = (ids) => ids.map((id) => idx[id]).filter(Boolean).map((l) => `<div class="ligne espace" style="gap:8px"><span class="petit">${fdate(l.date)} · ${esc(l.libelle)}</span><span class="num ${l.flux < 0 ? "neg" : ""}" style="white-space:nowrap">${fmt(l.flux)}</span></div>`).join("");
    $("#listes").innerHTML = `<div class="carte" style="padding:12px;grid-column:1/-1"><div class="tableau-cadre" style="max-height:62vh"><table>
      <thead><tr><th>Lettrage</th><th>Banque</th><th>Comptabilité</th><th class="num">Différence</th><th>Type</th><th></th></tr></thead><tbody>
      ${ens.map((p) => `<tr><td><b>${esc(p.code)}</b></td><td>${cel(p.banque)}</td><td>${cel(p.compta)}</td>
        <td class="num ${Number(p.ecart) ? "neg" : "muet"}">${Number(p.ecart) ? fmt(p.ecart, 2) : "—"}</td>
        <td class="petit" title="${esc(p.motif)}">${p.mode === "frais_global" ? "frais global" : p.mode === "frais" ? "avec frais" : manuel(p) ? "manuel" : "automatique"}</td>
        <td>${valide ? "" : `<button class="btn btn-petit" data-depointer="${esc(p.code)}" type="button" title="Dépointer l'ensemble ${esc(p.code)}">✕</button>`}</td></tr>`).join("")
        || `<tr><td colspan="6" class="muet">Aucun ensemble</td></tr>`}</tbody></table></div></div>`;
    $("#nb-trouves").textContent = `${ens.length} ensemble(s)`;
    if (!valide) $("#barre").innerHTML = `<span class="muet petit">Pour pointer, revenez à la vue « Deux colonnes ».</span>`;
    $$("[data-depointer]").forEach((b) => b.addEventListener("click", async () => {
      if (!await confirmer({ titre: `Dépointer l'ensemble ${b.dataset.depointer}`, message: "Toutes ses lignes, des deux côtés, redeviennent non rapprochées. L'opération est tracée dans le journal d'audit.", ok: "Dépointer", danger: true })) return;
      majVue(api("DELETE", `/api/sessions/${S.sid}/pointages/${encodeURIComponent(b.dataset.depointer)}`), `Ensemble ${b.dataset.depointer} dépointé`);
    }));
  };

  rendreListes();
  $$("[data-vue-pt]").forEach((b) => b.addEventListener("click", () => { S.vuePointage = b.dataset.vuePt; ongletPointage(); }));
  $$("[data-sens]").forEach((b) => b.addEventListener("click", () => { S.sens = b.dataset.sens; ongletPointage(); }));
  $$("[data-mode-pt]").forEach((b) => b.addEventListener("click", () => { S.modePt = b.dataset.modePt; ongletPointage(); }));
  let minuterie;
  $("#recherche").addEventListener("input", (e) => { clearTimeout(minuterie); minuterie = setTimeout(() => { S.recherche = e.target.value; rendreListes(); }, 150); });
  $("#relancer").addEventListener("click", () => majVue(api("POST", `/api/sessions/${S.sid}/relancer`), "Pointage automatique relancé"));
}

function ongletEcritures() {
  const v = S.vue;
  if (!v.ecritures.length) {
    $("#onglet").innerHTML = `<div class="vide carte"><div class="gros">✓</div>Aucune écriture à passer.</div>`;
    return;
  }
  let td = 0, tc = 0;
  $("#onglet").innerHTML = `<p class="muet">Écritures proposées pour régulariser votre comptabilité. À la validation, elles sont exportées dans le rapport et dans un fichier CSV prêt à importer.</p>
    <div class="tableau-cadre"><table><thead><tr><th>Date</th><th>Journal</th><th>Compte</th><th>Libellé</th><th class="num">Débit</th><th class="num">Crédit</th><th>Détail</th></tr></thead><tbody>
    ${v.ecritures.map((x) => x.mouvements.map((m, i) => { td += Number(m.debit || 0); tc += Number(m.credit || 0);
      return `<tr><td>${fdate(x.date)}</td><td>${esc(x.journal)}</td><td><b>${esc(m.compte)}</b></td><td>${esc(m.libelle)}</td>
      <td class="num">${m.debit ? fmt(m.debit) : ""}</td><td class="num">${m.credit ? fmt(m.credit) : ""}</td>
      <td class="muet petit">${i === 0 ? `${x.detail.length} opération(s) : ${x.detail.map((d) => fmt(d.montant)).join(" + ")}` : ""}</td></tr>`; }).join("")).join("")}
    <tr class="total"><td colspan="4">Total</td><td class="num">${fmt(td)}</td><td class="num">${fmt(tc)}</td><td></td></tr></tbody></table></div>`;
}

/* Barre de vérification d'un document : compte des lignes à vérifier, filtre, confirmation en lot. */
function barreVerification(r, cote, valide) {
  const n = r.lignes.filter((l) => l.a_verifier).length;
  const deduites = r.lignes.filter((l) => l.date_deduite && !l.a_verifier).length;
  if (!n && !deduites) return "";
  return `<div class="ligne mt" style="gap:10px;flex-wrap:wrap">
    ${n ? `<span class="badge alerte">${n} ligne(s) à vérifier</span>` : `<span class="badge ok">Aucune ligne à vérifier</span>`}
    ${deduites ? `<span class="badge info" title="Date d'opération rognée au scan : déduite de la date de valeur. Le montant est confirmé par le solde.">${deduites} date(s) déduite(s)</span>` : ""}
    ${n ? `<label class="petit"><input type="checkbox" data-seul-a-verifier ${S.seulementAVerifier ? "checked" : ""}> N'afficher que les lignes à vérifier</label>` : ""}
    ${n && !valide ? `<button class="btn btn-petit" data-confirmer-tout="${cote}" type="button">✓ Confirmer les ${n} lignes à vérifier</button>` : ""}</div>`;
}

function ongletSources() {
  const s = S.vue.session;
  const valide = s.statut === "valide";
  const table = (r, titre, cote) => `<div class="carte mt"><div class="ligne espace"><h2 style="margin:0">${titre}</h2>
    <span class="muet petit">${esc(r.fichier.split(/[\\/]/).pop())} · ${esc(r.methode)} · ouverture ${fmt(r.solde_ouverture)} · clôture ${fmt(r.solde_cloture)}
      ${valide ? "" : `<button class="btn btn-petit" data-soldes="${cote}" type="button">Corriger les soldes</button> <button class="btn btn-petit" data-ajouter="${cote}" type="button">+ Ajouter une ligne</button>`}</span></div>
    ${r.alertes.map((a) => `<div class="badge alerte mt">${esc(a)}</div>`).join(" ")}
    ${(r.notes || []).length ? `<details class="mt petit"><summary class="muet">Lecture page par page (${r.notes.length})</summary><ul>${r.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}
    ${(r.exemplaires || []).length > 1 ? `<div class="ligne mt" style="gap:8px;flex-wrap:wrap"><span class="petit"><b>Version rapprochée</b> (le fichier contient ${r.exemplaires.length} versions différentes de ce document) :</span>
      <select data-exemplaire="${cote}" ${valide ? "disabled" : ""}>${r.exemplaires.map((x, i) => `<option value="${i}" ${i === r.exemplaire_retenu ? "selected" : ""}>p.${x.pages.join(", p.")} — ${x.lignes.length} lignes, jusqu'au ${fdate(x.lignes[x.lignes.length - 1]?.date)}, mouvements ${fmt(x.lignes.reduce((a, l) => a + Number(l.flux || 0), 0))}${i === r.exemplaire_retenu ? " (rapprochée)" : ""}</option>`).join("")}</select></div>` : ""}
    ${barreVerification(r, cote, valide)}
    <div class="tableau-cadre mt" style="max-height:50vh"><table><thead><tr><th>Réf.</th><th>Date</th><th>Valeur</th><th>Libellé</th><th>Pièce / réf.</th><th class="num">Débit</th><th class="num">Crédit</th><th class="num">Solde</th><th>Lecture</th><th></th></tr></thead><tbody>
    ${r.lignes.filter((l) => !S.seulementAVerifier || l.a_verifier || !r.lignes.some((x) => x.a_verifier)).map((l) => `<tr class="${l.a_verifier ? "alerte-ligne" : ""}"><td class="muet">${l.id}</td><td>${fdate(l.date)}</td><td>${fdate(l.date_valeur)}</td>
      <td class="lib" title="${esc(l.libelle)}">${esc(l.libelle)}</td><td class="petit">${esc([l.piece, l.reference].filter(Boolean).join(" · "))}</td>
      <td class="num">${l.debit ? fmt(l.debit) : ""}</td><td class="num">${l.credit ? fmt(l.credit) : ""}</td><td class="num">${fmt(l.solde)}</td>
      <td class="petit">${l.verifiee ? `<span class="badge ok" title="${esc(l.alertes.join("; "))}">vérifiée</span>`
        : l.a_verifier ? `<span class="badge alerte" title="${esc(l.alertes.join("; "))}">à vérifier</span>`
        : l.date_deduite ? `<span class="badge info" title="${esc(l.alertes.join("; "))} — montant confirmé par le solde">date déduite</span>`
        : `<span class="badge ok">${Math.round(l.confiance * 100)} %</span>`}</td>
      <td style="white-space:nowrap">${l.page && /\.pdf$/i.test(r.fichier) ? `<button class="btn btn-petit" data-page="${cote}:${l.page}:${l.id}" type="button" title="Voir la page ${l.page} de la pièce">p.${l.page}</button>` : ""}
        ${valide || l.id.startsWith("R") ? "" : `${l.a_verifier ? `<button class="btn btn-petit" data-confirmer="${l.id}" type="button" title="La ligne est juste : la marquer vérifiée">✓</button>` : ""}<button class="btn btn-petit" data-modifier="${cote}:${l.id}" type="button" title="Corriger la ligne">✎</button><button class="btn btn-petit btn-danger" data-supprimer="${l.id}" type="button" title="Supprimer la ligne (lue par erreur)">✕</button>`}</td></tr>`).join("")}
    </tbody></table></div></div>`;
  $("#onglet").innerHTML = `<p class="muet">Données telles que lues dans vos fichiers, après contrôle par la continuité du solde. Les lignes à vérifier sont en orange : comparez avec la page (bouton p.N), puis confirmez (✓) ou corrigez (✎). Chaque correction est tracée dans le journal d'audit et relance le pointage.</p>` +
    table(s.banque, "Relevé bancaire", "banque") + table(s.compta, "Extrait comptable", "compta");
  const doc = (cote) => (cote === "banque" ? s.banque : s.compta);
  $$("[data-page]").forEach((b) => b.addEventListener("click", () => { const [cote, page, id] = b.dataset.page.split(":"); voirPage(cote, +page, id); }));
  $$("[data-confirmer]").forEach((b) => b.addEventListener("click", () => majVue(api("PUT", `/api/sessions/${S.sid}/lignes/${b.dataset.confirmer}`, {}), "Ligne vérifiée")));
  $$("[data-exemplaire]").forEach((sel) => sel.addEventListener("change", async () => {
    const cote = sel.dataset.exemplaire, r = doc(cote), i = +sel.value;
    const oui = await confirmer({ titre: "Changer de version", message: `Rapprocher la version p.${r.exemplaires[i].pages.join(", p.")} (${r.exemplaires[i].lignes.length} lignes) au lieu de p.${r.exemplaires[r.exemplaire_retenu].pages.join(", p.")}. Les pointages et classements de ce côté seront refaits ; le changement est tracé dans le journal d'audit.`, ok: "Changer de version", danger: true });
    if (!oui) { sel.value = r.exemplaire_retenu; return; }
    majVue(api("POST", `/api/sessions/${S.sid}/exemplaire`, { cote, index: i }), "Version changée : rapprochement refait");
  }));
  $$("[data-seul-a-verifier]").forEach((c) => c.addEventListener("change", () => { S.seulementAVerifier = c.checked; ongletSources(); }));
  $$("[data-confirmer-tout]").forEach((b) => b.addEventListener("click", async () => {
    const ids = doc(b.dataset.confirmerTout).lignes.filter((l) => l.a_verifier).map((l) => l.id);
    if (!await confirmer({ titre: `Confirmer ${ids.length} ligne(s)`, message: "Vous attestez avoir comparé ces lignes à la pièce (bouton p.N) : leurs montants et dates sont justes. La confirmation est tracée dans le journal d'audit.", ok: "Confirmer" })) return;
    majVue(api("POST", `/api/sessions/${S.sid}/lignes/confirmer`, { ids }), `${ids.length} ligne(s) confirmée(s)`);
  }));
  $$("[data-supprimer]").forEach((b) => b.addEventListener("click", () => {
    confirmer({ titre: `Supprimer la ligne ${b.dataset.supprimer}`, message: "À réserver aux lignes lues par erreur (pied de page, ligne d'un état déjà établi). La suppression et les valeurs de la ligne sont tracées dans le journal d'audit.", ok: "Supprimer", danger: true })
      .then((oui) => { if (oui) majVue(api("DELETE", `/api/sessions/${S.sid}/lignes/${b.dataset.supprimer}`), "Ligne supprimée"); });
  }));
  $$("[data-modifier]").forEach((b) => b.addEventListener("click", () => { const [cote, id] = b.dataset.modifier.split(":"); dialogueLigne(cote, doc(cote).lignes.find((l) => l.id === id)); }));
  $$("[data-ajouter]").forEach((b) => b.addEventListener("click", () => dialogueLigne(b.dataset.ajouter, null)));
  $$("[data-soldes]").forEach((b) => b.addEventListener("click", () => dialogueSoldes(b.dataset.soldes, doc(b.dataset.soldes))));
}

function voirPage(cote, page, id) {
  const l = (cote === "banque" ? S.vue.session.banque : S.vue.session.compta).lignes.find((x) => x.id === id);
  modale(`<h2 id="modale-titre">Page ${page} — ${cote === "banque" ? "relevé bancaire" : "extrait comptable"}</h2>
    ${l ? `<p class="muet petit">Ligne ${esc(l.id)} : ${fdate(l.date)} · ${esc(l.libelle)} · ${l.debit ? "débit " + fmt(l.debit) : "crédit " + fmt(l.credit)}${l.alertes.length ? " — " + esc(l.alertes.join("; ")) : ""}</p>` : ""}
    <div style="max-height:70vh;overflow:auto;border:1px solid var(--filet);border-radius:8px"><img src="/api/sessions/${S.sid}/page?cote=${cote}&page=${page}" alt="Page ${page} de la pièce" style="width:100%;display:block" onerror="this.replaceWith(Object.assign(document.createElement('p'),{className:'muet',textContent:'Pièce introuvable : elle a été déplacée ou supprimée.'}))"></div>
    <div class="ligne mt" style="justify-content:flex-end">${l && S.vue.session.statut !== "valide" && !l.id.startsWith("R") ? `<button class="btn" id="p-corriger" type="button">✎ Corriger cette ligne</button>` : ""}<button class="btn btn-principal" data-fermer type="button">Fermer</button></div>`, (m) => {
    const b = $("#p-corriger", m);
    if (b) b.addEventListener("click", () => dialogueLigne(cote, l));
  });
}

function dialogueLigne(cote, l) {
  const v = (x) => esc(x ?? "");
  modale(`<h2 id="modale-titre">${l ? `Corriger la ligne ${esc(l.id)}` : `Ajouter une ligne — ${cote === "banque" ? "relevé bancaire" : "extrait comptable"}`}</h2>
    ${l && l.alertes.length ? `<div class="badge alerte">${esc(l.alertes.join("; "))}</div>` : ""}
    <div class="grille g2 mt">
      <div class="champ"><label for="l-date">Date</label><input id="l-date" type="date" value="${v(l?.date)}"></div>
      <div class="champ"><label for="l-valeur">Date de valeur</label><input id="l-valeur" type="date" value="${v(l?.date_valeur)}"></div>
      <div class="champ" style="grid-column:1/-1"><label for="l-libelle">Libellé</label><input id="l-libelle" type="text" value="${v(l?.libelle)}"></div>
      <div class="champ"><label for="l-piece">Pièce</label><input id="l-piece" type="text" value="${v(l?.piece)}"></div>
      <div class="champ"><label for="l-ref">Référence</label><input id="l-ref" type="text" value="${v(l?.reference)}"></div>
      <div class="champ"><label for="l-debit">Débit</label><input id="l-debit" type="text" inputmode="decimal" value="${l && +l.debit ? v(l.debit) : ""}"></div>
      <div class="champ"><label for="l-credit">Crédit</label><input id="l-credit" type="text" inputmode="decimal" value="${l && +l.credit ? v(l.credit) : ""}"></div>
    </div>
    <p class="muet petit">${l ? "Si le montant ou la date change, l'ensemble lettré qui contenait la ligne est défait et le pointage automatique relancé." : "La ligne ajoutée est marquée « ajoutée à la main » et tracée dans le journal d'audit."}</p>
    <div class="ligne mt" style="justify-content:flex-end"><button class="btn" data-fermer type="button">Annuler</button><button class="btn btn-principal" id="l-ok" type="button">Enregistrer</button></div>`, (m) => {
    $("#l-ok", m).addEventListener("click", async () => {
      const champs = { date: $("#l-date", m).value, date_valeur: $("#l-valeur", m).value, libelle: $("#l-libelle", m).value,
        piece: $("#l-piece", m).value, reference: $("#l-ref", m).value, debit: $("#l-debit", m).value, credit: $("#l-credit", m).value };
      try {
        const r = l ? await api("PUT", `/api/sessions/${S.sid}/lignes/${l.id}`, champs)
          : await api("POST", `/api/sessions/${S.sid}/lignes`, { cote, ...champs });
        S.vue = r; fermerModale(); rendreSession(); toast(l ? "Ligne corrigée" : "Ligne ajoutée", "ok");
      } catch (e) { toast(e.message, "erreur"); }
    });
  });
}

function dialogueSoldes(cote, r) {
  modale(`<h2 id="modale-titre">Soldes du ${cote === "banque" ? "relevé bancaire" : "extrait comptable"}</h2>
    <p class="muet petit">À corriger si un solde a été mal lu ou est introuvable : le contrôle de cohérence (ouverture + mouvements = clôture) est recalculé.</p>
    <div class="grille g2 mt">
      <div class="champ"><label for="s-ouv">Solde d'ouverture</label><input id="s-ouv" type="text" inputmode="decimal" value="${esc(r.solde_ouverture ?? "")}"></div>
      <div class="champ"><label for="s-clo">Solde de clôture</label><input id="s-clo" type="text" inputmode="decimal" value="${esc(r.solde_cloture ?? "")}"></div>
    </div>
    <div class="ligne mt" style="justify-content:flex-end"><button class="btn" data-fermer type="button">Annuler</button><button class="btn btn-principal" id="s-ok" type="button">Enregistrer</button></div>`, (m) => {
    $("#s-ok", m).addEventListener("click", async () => {
      try {
        S.vue = await api("PUT", `/api/sessions/${S.sid}/soldes`, { cote, solde_ouverture: $("#s-ouv", m).value, solde_cloture: $("#s-clo", m).value });
        fermerModale(); rendreSession(); toast("Soldes enregistrés", "ok");
      } catch (e) { toast(e.message, "erreur"); }
    });
  });
}

function ongletJournal() {
  const s = S.vue.session;
  $("#onglet").innerHTML = `<div class="carte"><h2>Journal d'audit</h2><div class="tableau-cadre"><table><thead><tr><th>Quand</th><th>Action</th><th>Détails</th></tr></thead><tbody>
    ${s.journal.slice().reverse().map((j) => `<tr><td>${esc(j.quand.replace("T", " "))}</td><td><b>${esc(j.action)}</b></td>
    <td class="petit muet">${esc(Object.entries(j).filter(([k]) => !["quand", "action"].includes(k)).map(([k, v]) => `${k} : ${Array.isArray(v) ? v.join(", ") : v}`).join(" · "))}</td></tr>`).join("")}
    </tbody></table></div></div>`;
}

function dialogueValidation() {
  const v = S.vue, e = v.etat;
  const erreurs = v.controles.filter((c) => c.statut === "erreur");
  modale(`<h2 id="modale-titre">Valider le rapprochement</h2>
    <p class="muet">Easy Rappro va générer l'état de rapprochement (PDF), le classeur de travail (Excel) et le fichier d'écritures (CSV), puis ranger les pièces sources dans le dossier des rapprochements traités.</p>
    ${erreurs.length ? `<div class="statut-bandeau erreur">${erreurs.length} contrôle(s) en anomalie : ${erreurs.map((c) => esc(c.titre)).join(", ")}.</div>` : ""}
    ${(() => { // ce qui reste à regarder avant de signer : n'empêche pas de valider, mais doit se voir
      const aVerifier = [...v.session.banque.lignes, ...v.session.compta.lignes].filter((l) => l.a_verifier).length;
      const points = (v.analyse_ecart?.verifications || []).filter((x) => x.type !== "info");
      if (!aVerifier && !points.length) return "";
      return `<div class="statut-bandeau alerte mt" style="display:block"><b>Avant de valider :</b><ul style="margin:6px 0 0">
        ${aVerifier ? `<li>${aVerifier} ligne(s) lue(s) encore « à vérifier » (onglet Données lues).</li>` : ""}
        ${points.map((x) => `<li>${esc(x.titre)}</li>`).join("")}</ul></div>`;
    })()}
    <div class="grille mt">
      <div class="champ"><label for="v-user">Validé par</label><input id="v-user" type="text" value="${esc(v.entreprise.utilisateur || "")}" placeholder="Nom et fonction"></div>
      <div class="champ"><label for="v-note">Commentaire (facultatif)</label><textarea id="v-note">${esc(v.session.note || "")}</textarea></div>
      ${e.statut === "ecart" || erreurs.length ? `<label><input type="checkbox" id="v-force"> Je valide en connaissance de cause malgré les anomalies.</label>` : ""}
    </div>
    <div class="ligne mt" style="justify-content:flex-end"><button class="btn" data-fermer type="button">Annuler</button>
    <button class="btn btn-principal" id="v-ok" type="button">✓ Valider et générer</button></div>`, (m) => {
    $("#v-ok", m).addEventListener("click", async () => {
      if ($("#v-force", m) && !$("#v-force", m).checked) return toast("Cochez la case de confirmation pour valider malgré les anomalies.", "erreur");
      $("#v-ok", m).disabled = true;
      $("#v-ok", m).innerHTML = `<span class="chargement"></span> Génération…`;
      try {
        if ($("#v-note", m).value) await api("POST", `/api/sessions/${S.sid}/note`, { note: $("#v-note", m).value });
        const r = await api("POST", `/api/sessions/${S.sid}/valider`, { utilisateur: $("#v-user", m).value, forcer: !!($("#v-force", m) && $("#v-force", m).checked) });
        resultatValidation(r);
      } catch (err) { toast(err.message, "erreur"); $("#v-ok", m).disabled = false; $("#v-ok", m).textContent = "✓ Valider et générer"; }
    });
  });
}

function resultatValidation(r) {
  modale(`<div style="text-align:center"><div style="font-size:30px;width:64px;height:64px;border-radius:50%;background:var(--accent-doux);color:var(--accent-texte);display:inline-grid;place-items:center;font-weight:700">✓</div><h2 id="modale-titre">Rapprochement validé</h2>
    <p class="muet">Les documents ont été générés et les pièces sources rangées dans :<br><b>${esc(r.dossier)}</b></p></div>
    <div class="ligne mt" style="justify-content:center">
      ${lienFichier(r.produits.pdf, "État PDF")}${lienFichier(r.produits.excel, "Classeur Excel")}${lienFichier(r.produits.csv, "Écritures CSV")}
      <button class="btn btn-principal" id="r-dossier" type="button">Ouvrir le dossier</button></div>
    <div class="ligne mt" style="justify-content:center"><a class="btn" href="#accueil" data-fermer>Retour au tableau de bord</a></div>`, (m) => {
    $("#r-dossier", m).addEventListener("click", () => ouvrirChemin(r.dossier));
  });
  vueSession(S.sid, true);
}

/* ── Historique ──────────────────────────────────────────────────────────── */
async function vueHistorique() {
  const h = await api("GET", "/api/historique");
  $("#vue").innerHTML = `<h1>Historique</h1><p class="muet">Rapprochements validés, classés par compte et par période dans le dossier « 2_TRAITES ».</p>
    ${h.length ? `<div class="tableau-cadre"><table><thead><tr><th>Compte</th><th>Période</th><th>Validé le</th><th>Par</th><th>Documents</th></tr></thead><tbody>
    ${h.map((x) => `<tr><td><a href="#rapprochement/${x.id}"><b>${esc(x.intitule)}</b></a></td><td>${fdate(x.debut)} → ${fdate(x.fin)}</td><td>${esc((x.valide_le || "").replace("T", " "))}</td><td>${esc(x.valide_par)}</td>
      <td class="ligne">${x.produits.pdf ? lienFichier(x.produits.pdf, "PDF") : ""}${x.produits.excel ? lienFichier(x.produits.excel, "Excel") : ""}${x.produits.csv ? lienFichier(x.produits.csv, "CSV") : ""}
      ${x.dossier ? `<button class="btn btn-petit" data-ouvrir="${esc(x.dossier)}" type="button">Dossier</button>` : ""}</td></tr>`).join("")}</tbody></table></div>`
      : `<div class="vide carte"><div class="gros">☰</div>Aucun rapprochement validé pour l'instant.</div>`}`;
  $$("[data-ouvrir]").forEach((b) => b.addEventListener("click", () => ouvrirChemin(b.dataset.ouvrir)));
}

/* ── Paramètres ──────────────────────────────────────────────────────────── */
async function vueParametres() {
  const [ent, par, comptes, jrn] = await Promise.all([api("GET", "/api/entreprise"), api("GET", "/api/parametres"), api("GET", "/api/comptes"),
    api("GET", "/api/journal")]);
  const ch = (id, lib, val, type = "text", extra = "") => `<div class="champ"><label for="${id}">${lib}</label><input id="${id}" type="${type}" value="${esc(val ?? "")}" ${extra}></div>`;
  $("#vue").innerHTML = `<h1>Paramètres</h1>
    <section class="carte mt"><h2>Identité de l'entreprise</h2><p class="muet">Ces informations figurent en tête de tous les rapports.</p>
      <form id="f-ent" class="grille g3">
        ${ch("e-nom", "Raison sociale", ent.nom)}${ch("e-adr", "Adresse", ent.adresse)}${ch("e-ville", "Ville", ent.ville)}
        ${ch("e-pays", "Pays", ent.pays)}${ch("e-tel", "Téléphone", ent.telephone)}${ch("e-mail", "E-mail", ent.email, "email")}
        ${ch("e-id", "Identifiant fiscal / RCCM", ent.identifiant)}${ch("e-user", "Préparé par (par défaut)", ent.utilisateur)}
        <div class="champ"><label for="e-coul">Couleur des rapports</label><input id="e-coul" type="color" value="#${esc((ent.couleur || "468C00").replace("#", ""))}" style="height:36px"></div>
        <div class="champ"><label>Logo</label><div class="ligne">${ent.logo ? `<img class="logo-apercu" src="${DEMO ? "assets/logo-client-demo.svg" : "/api/entreprise/logo?t=" + Date.now()}" alt="Logo">` : `<span class="muet petit">Aucun logo</span>`}
          <label class="btn btn-petit">Choisir…<input type="file" id="e-logo" accept=".png,.jpg,.jpeg" hidden></label></div></div>
        <div style="grid-column:1/-1"><button class="btn btn-principal" type="submit">Enregistrer</button></div>
      </form></section>
    <section class="carte mt"><h2>Comptes bancaires</h2><p class="muet">Créés automatiquement au premier rapprochement ; complétez-les ici.</p>
      <div class="tableau-cadre"><table><thead><tr><th>Intitulé</th><th>Banque</th><th>N° bancaire</th><th>Compte comptable</th><th>Journal</th><th>Devise</th><th></th></tr></thead><tbody>
      ${comptes.map((c) => `<tr data-compte="${esc(c.id)}">${["intitule", "banque", "numero_bancaire", "compte_comptable", "journal", "devise"].map((k) => `<td><input type="text" data-k="${k}" value="${esc(c[k])}"></td>`).join("")}
        <td class="ligne"><button class="btn btn-petit" data-enr type="button">Enregistrer</button><button class="btn btn-petit btn-danger" data-sup type="button">✕</button></td></tr>`).join("")
        || `<tr><td colspan="7" class="muet">Aucun compte pour l'instant.</td></tr>`}</tbody></table></div></section>
    <section class="carte mt"><h2>Règles de classement des écarts</h2><p class="muet">Appliquées dans l'ordre aux opérations bancaires non rapprochées. Le motif est une expression régulière appliquée au libellé simplifié (minuscules, sans espaces ni accents).</p>
      <div class="tableau-cadre"><table><thead><tr><th>Motif</th><th>Catégorie</th><th>Compte</th><th>Libellé d'écriture</th><th>Sens</th><th>Action</th><th></th></tr></thead><tbody id="regles">
      ${par.regles.map((r, i) => `<tr data-i="${i}"><td><input type="text" data-k="motif" value="${esc(r.motif)}"></td><td><input type="text" data-k="categorie" list="dl-categories" value="${esc(r.categorie)}"></td>
        <td style="width:100px"><input type="text" data-k="compte" list="dl-comptes" value="${esc(r.compte)}"></td><td><input type="text" data-k="libelle" value="${esc(r.libelle)}"></td>
        <td><select data-k="sens">${["tous", "entree", "sortie"].map((x) => `<option ${r.sens === x ? "selected" : ""}>${x}</option>`).join("")}</select></td>
        <td><select data-k="action">${[["a_comptabiliser", "À comptabiliser"], ["suspens", "Suspens"], ["ignorer", "Ignorer"]].map(([x, l]) => `<option value="${x}" ${r.action === x ? "selected" : ""}>${l}</option>`).join("")}</select></td>
        <td><button class="btn btn-petit btn-danger" data-sup-regle type="button">✕</button></td></tr>`).join("")}</tbody></table></div>
      <div class="ligne mt"><button class="btn" id="ajout-regle" type="button">+ Ajouter une règle</button><button class="btn btn-principal" id="enr-regles" type="button">Enregistrer les règles</button>
      <button class="btn" id="defaut-regles" type="button">Rétablir les règles par défaut</button></div></section>
    <section class="carte mt"><h2>Tolérances</h2><form id="f-tol" class="grille g4">
      ${ch("t-fen", "Fenêtre de dates (jours)", par.fenetre_jours, "number", 'min="0" max="120"')}
      ${ch("t-arr", "Tolérance d'arrondi", par.tolerance_arrondi, "number", 'step="0.01" min="0"')}
      ${ch("t-comb", "Lignes max. par combinaison", par.taille_max_combinaison, "number", 'min="1" max="6"')}
      ${ch("t-anc", "Suspens ancien après (jours)", par.jours_suspens_ancien, "number", 'min="1"')}
      <div><button class="btn btn-principal" type="submit">Enregistrer</button></div></form></section>
    <section class="carte mt"><h2>Journal de diagnostic</h2>
      <p class="muet petit">Le journal décrit chaque analyse : pages lues ou ignorées et pourquoi, colonnes reconnues, lignes extraites, cohérence des soldes, correspondances, contrôles. Par défaut, il ne contient <b>aucun montant</b> et peut être transmis à l'éditeur.</p>
      <label class="ligne"><input type="checkbox" id="jrn-detaille" ${jrn.detaille ? "checked" : ""}> <span><b>Diagnostic détaillé</b> : ajouter les montants (soldes, totaux, écarts, opérations à identifier) et les numéros de compte complets. À activer le temps d'analyser un cas, puis à désactiver.</span></label>
      <p class="muet petit">Fichier : <code>${esc(jrn.fichier)}</code></p></section>
    <section class="carte mt a-propos"><h2>À propos et mises à jour</h2>
      <div class="a-propos-corps">
        <img src="assets/logo-facil.png" alt="Facil" class="a-propos-logo"><span class="a-propos-sep" aria-hidden="true">|</span>
        <div class="a-propos-texte"><div class="a-propos-nom">Easy Rappro <span class="a-propos-by">by Facil</span> <span id="ver-ap" class="muet"></span></div>
          <div class="muet petit">Éditeur : Studio Facil par Emac SAH · © 2026 · <a href="https://emacsah.com" data-externe>emacsah.com</a> ·
            <a href="mailto:sah@emacsah.com" data-externe>sah@emacsah.com</a> · <a href="tel:+33699331230">+33 6 99 33 12 30</a></div>
          <div class="muet petit">Traitement 100 % local, aucune télémétrie.</div></div>
      </div>
      <div class="a-propos-actions"><span id="etat-maj" class="muet petit"></span><button class="btn" id="verif-maj" type="button">Rechercher une mise à jour</button></div></section>`;

  $("#ver-ap").textContent = $("#version").textContent;
  $("#f-ent").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const e2 = await action(() => api("PUT", "/api/entreprise", { nom: $("#e-nom").value, adresse: $("#e-adr").value, ville: $("#e-ville").value,
      pays: $("#e-pays").value, telephone: $("#e-tel").value, email: $("#e-mail").value, identifiant: $("#e-id").value,
      utilisateur: $("#e-user").value, couleur: $("#e-coul").value.replace("#", "") }), "Identité enregistrée");
    bandeauClient(e2);
  });
  $("#e-logo").addEventListener("change", async (ev) => {
    const fd = new FormData(); fd.append("fichier", ev.target.files[0]);
    const e2 = await action(() => api("POST", "/api/entreprise/logo", fd), "Logo enregistré");
    bandeauClient(e2); vueParametres();
  });
  $$("[data-compte]").forEach((tr) => {
    $("[data-enr]", tr).addEventListener("click", () => {
      const c = { id: tr.dataset.compte }; $$("[data-k]", tr).forEach((i) => { c[i.dataset.k] = i.value; });
      action(() => api("PUT", "/api/comptes", c), "Compte enregistré");
    });
    $("[data-sup]", tr).addEventListener("click", async () => {
      if (!await confirmer({ titre: "Supprimer le compte", message: "Ce compte sera retiré du référentiel. Les rapprochements déjà validés ne sont pas modifiés.", ok: "Supprimer", danger: true })) return;
      await action(() => api("DELETE", "/api/comptes/" + encodeURIComponent(tr.dataset.compte))); vueParametres();
    });
  });
  const lireRegles = () => $$("#regles tr").map((tr) => { const r = {}; $$("[data-k]", tr).forEach((i) => { r[i.dataset.k] = i.value; }); return r; });
  $$("[data-sup-regle]").forEach((b) => b.addEventListener("click", () => b.closest("tr").remove()));
  $("#ajout-regle").addEventListener("click", () => {
    const tr = $("#regles tr").cloneNode(true);
    $$("input", tr).forEach((i) => { i.value = ""; });
    $("#regles").prepend(tr);
    $("[data-sup-regle]", tr).addEventListener("click", () => tr.remove());
    $("input", tr).focus();
  });
  $("#enr-regles").addEventListener("click", () => action(() => api("PUT", "/api/parametres", { regles: lireRegles() }), "Règles enregistrées"));
  $("#defaut-regles").addEventListener("click", async () => {
    if (!await confirmer({ titre: "Rétablir les règles par défaut", message: "Vos règles personnalisées seront remplacées par les règles livrées avec Easy Rappro.", ok: "Rétablir", danger: true })) return;
    await action(() => api("PUT", "/api/parametres", { regles: [] }), "Règles par défaut rétablies"); vueParametres();
  });
  $("#jrn-detaille").addEventListener("change", (ev) => action(() => api("PUT", "/api/journal", { detaille: ev.target.checked }),
    ev.target.checked ? "Diagnostic détaillé activé : le journal contient désormais des montants" : "Diagnostic détaillé désactivé"));
  $("#f-tol").addEventListener("submit", (ev) => {
    ev.preventDefault();
    action(() => api("PUT", "/api/parametres", { fenetre_jours: $("#t-fen").value, tolerance_arrondi: $("#t-arr").value,
      taille_max_combinaison: $("#t-comb").value, jours_suspens_ancien: $("#t-anc").value }), "Tolérances enregistrées");
  });
  $("#verif-maj").addEventListener("click", async () => {
    $("#etat-maj").textContent = "Vérification…";
    const m = await api("GET", "/api/mise-a-jour");
    $("#etat-maj").textContent = m.message;
    if (m.disponible) afficherMaj(m);
  });
}

/* ── Aide ────────────────────────────────────────────────────────────────── */
async function vueAide() {
  // Aide intégrée : accès rapides, processus, vidéo, guide utilisateur et documentation technique.
  const src = DEMO ? "../documentation/aide.html" : "/aide/aide.html";
  let docExiste = false;
  try { docExiste = (await fetch(src, { method: "HEAD" })).ok; } catch (_) { /* hors ligne */ }
  if (docExiste) {
    $("#vue").innerHTML = `<iframe class="aide" src="${src}" title="Aide d'Easy Rappro"></iframe>`;
    const cadre = $("#vue iframe");
    cadre.addEventListener("load", () => { try { brancherLiensExternes(cadre.contentDocument); } catch (_) { /* autre origine */ } });
    return;
  }
  $("#vue").innerHTML = `<h1>Aide</h1><div class="grille g3 mt">
    <div class="carte"><h2>1. Déposer</h2><p>Copiez le relevé bancaire dans <b>RELEVES_BANQUE</b> et l'extrait du compte banque (grand livre) dans <b>EXTRAITS_COMPTABLES</b>, ou glissez-les sur le tableau de bord. Un PDF scanné convient.</p></div>
    <div class="carte"><h2>2. Vérifier</h2><p>L'analyse démarre seule. Consultez la synthèse, les contrôles et les écarts. Ajustez une catégorie, un compte, ou pointez manuellement deux lignes.</p></div>
    <div class="carte"><h2>3. Valider</h2><p>« Valider et générer » produit le PDF, l'Excel et le CSV d'écritures, puis range les pièces dans <b>2_TRAITES</b>.</p></div></div>`;
}

/* ── Mises à jour ────────────────────────────────────────────────────────── */
function afficherMaj(m) {
  const z = $("#maj");
  z.hidden = false;
  z.innerHTML = `⬆ Version ${esc(m.derniere)} disponible <button class="btn btn-petit" id="maj-inst" type="button">Installer</button>`;
  $("#maj-inst").addEventListener("click", async () => {
    const r = await action(() => api("POST", "/api/mise-a-jour/installer"));
    toast(r.message, r.ok ? "ok" : "");
  });
}

/* ── Analyse : tableau de bord et dossier annuel ────────────────────────────
   Données : les rapprochements eux-mêmes (comptes de banque), pas la comptabilité entière. */
const compact = (v) => {
  const a = Math.abs(v);
  if (a >= 1e6) return (v / 1e6).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " M";
  if (a >= 1e4) return Math.round(v / 1e3).toLocaleString("fr-FR") + " k";
  return Math.round(v).toLocaleString("fr-FR");
};
const moisCourt = (m) => (m ? `${m.slice(5, 7)}/${m.slice(2, 4)}` : "");
const moisLong = (m) => (m ? new Date(m + "-01T12:00:00").toLocaleDateString("fr-FR", { month: "long", year: "numeric" }) : "");

/* Colonnes SVG. mode « empile » : séries empilées au-dessus de la ligne de base ; mode « miroir » : série 1 au-dessus,
   série 2 au-dessous. Marques fines (≤ 24 px), extrémité arrondie de 4 px, 2 px de surface entre segments, grille
   en filet, infobulle au survol de toute la colonne du mois. */
function graphiqueColonnes(cible, { mois, series, mode }) {
  if (!mois.length) { cible.innerHTML = `<p class="muet petit">Aucune donnée sur la période.</p>`; return; }
  const L = 600, H = 230, g = 52, d = 8, h = 16, b = 28; // repère proche de la largeur affichée : textes lisibles
  const larg = L - g - d, bande = larg / mois.length, ep = Math.min(24, bande * 0.55);
  const haut = mois.map((_, i) => series.filter((s) => mode === "empile" || s === series[0]).reduce((a, s) => a + Math.max(0, s.valeurs[i]), 0));
  const bas = mois.map((_, i) => (mode === "miroir" ? Math.max(0, series[1].valeurs[i]) : 0));
  const maxH = Math.max(1, ...haut), maxB = Math.max(0, ...bas);
  const pas = (m) => { const p = 10 ** Math.floor(Math.log10(m)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => m / k <= 4) || 10 * p; };
  const tick = pas(Math.max(maxH, maxB));
  const yMaxH = Math.ceil(maxH / tick) * tick, yMaxB = mode === "miroir" ? Math.ceil(maxB / tick) * tick : 0;
  const zone = H - h - b, base = h + zone * (yMaxH / (yMaxH + yMaxB));
  const y = (v) => base - (v / (yMaxH + yMaxB)) * zone;
  const arrondi = (x, y0, y1, vers) => { // rectangle de y0 (base) à y1, arrondi de 4 px à l'extrémité
    const r = Math.min(4, Math.abs(y1 - y0) / 2, ep / 2), s = vers;
    return `M${x},${y0} V${y1 + s * r} Q${x},${y1} ${x + r},${y1} H${x + ep - r} Q${x + ep},${y1} ${x + ep},${y1 + s * r} V${y0} Z`;
  };
  let marques = "";
  mois.forEach((m, i) => {
    const x = g + i * bande + (bande - ep) / 2;
    let cumul = 0;
    const empilees = mode === "empile" ? series : [series[0]];
    empilees.forEach((s, k) => {
      const v = Math.max(0, s.valeurs[i]);
      if (!v) return;
      const y0 = y(cumul) - (cumul ? 2 : 0), y1 = y(cumul + v);
      const dernier = empilees.slice(k + 1).every((t) => !Math.max(0, t.valeurs[i]));
      marques += dernier ? `<path d="${arrondi(x, y0, y1, 1)}" fill="${s.couleur}"/>`
        : `<rect x="${x}" y="${y1}" width="${ep}" height="${Math.max(0, y0 - y1)}" fill="${s.couleur}"/>`;
      cumul += v;
    });
    if (mode === "miroir" && bas[i]) marques += `<path d="${arrondi(x, base, y(-bas[i]), -1)}" fill="${series[1].couleur}"/>`;
  });
  let grille = "";
  for (let v = -yMaxB; v <= yMaxH; v += tick) {
    grille += `<line x1="${g}" x2="${L - d}" y1="${y(v)}" y2="${y(v)}" stroke="var(--grille)" stroke-width="${v === 0 ? 1.5 : 1}"/>
      <text class="axe" x="${g - 8}" y="${y(v) + 4}" text-anchor="end">${compact(Math.abs(v))}</text>`;
  }
  const etiquettes = mois.map((m, i) => (mois.length <= 14 || i % 2 === 0
    ? `<text class="axe" x="${g + i * bande + bande / 2}" y="${H - 8}" text-anchor="middle">${moisCourt(m)}</text>` : "")).join("");
  const cibles = mois.map((_, i) => `<rect class="cible" data-i="${i}" x="${g + i * bande}" y="${h}" width="${bande}" height="${zone}"/>`).join("");
  cible.innerHTML = `<div class="legende">${series.map((s) => `<span><i style="background:${s.couleur}"></i>${esc(s.nom)}</span>`).join("")}</div>
    <div class="graphe"><svg viewBox="0 0 ${L} ${H}" role="img" aria-label="${esc(series.map((s) => s.nom).join(" et "))} par mois">${grille}${marques}${etiquettes}${cibles}</svg>
    <div class="infobulle" hidden></div></div>`;
  const bulle = $(".infobulle", cible), graphe = $(".graphe", cible);
  $$(".cible", cible).forEach((r) => {
    r.addEventListener("mousemove", (ev) => {
      const i = +r.dataset.i, box = graphe.getBoundingClientRect();
      bulle.innerHTML = `<b>${esc(moisLong(mois[i]))}</b>${series.map((s) => `<div><span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${s.couleur};margin-right:6px"></i>${esc(s.nom)}</span><b>${fmt(s.valeurs[i], 0)}</b></div>`).join("")}`;
      bulle.hidden = false;
      const x = ev.clientX - box.left + 14;
      bulle.style.left = Math.min(x, box.width - bulle.offsetWidth - 4) + "px";
      bulle.style.top = Math.max(0, ev.clientY - box.top - bulle.offsetHeight - 10) + "px";
    });
    r.addEventListener("mouseleave", () => { bulle.hidden = true; });
  });
}

function graphiqueCourbes(cible, { mois, series }) {
  if (!mois.length) { cible.innerHTML = `<p class="muet petit">Aucune donnée sur la période.</p>`; return; }
  const L = 600, H = 230, g = 52, d = 12, h = 16, b = 28;
  const vals = series.flatMap((s) => s.valeurs).filter((v) => v !== null);
  const pas = (m) => { const p = 10 ** Math.floor(Math.log10(m || 1)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => m / k <= 4) || 10 * p; };
  let lo = Math.min(0, ...vals), hi = Math.max(1, ...vals);
  const tick = pas(hi - lo);
  lo = Math.floor(lo / tick) * tick; hi = Math.ceil(hi / tick) * tick;
  const zone = H - h - b, x = (i) => g + (i + 0.5) * (L - g - d) / mois.length, y = (v) => h + zone - ((v - lo) / ((hi - lo) || 1)) * zone;
  let grille = "";
  for (let v = lo; v <= hi + 1e-9; v += tick) grille += `<line x1="${g}" x2="${L - d}" y1="${y(v)}" y2="${y(v)}" stroke="var(--grille)" stroke-width="1"/><text class="axe" x="${g - 8}" y="${y(v) + 4}" text-anchor="end">${compact(v)}</text>`;
  const traces = [...series].map((s, k) => ({ s, k })).reverse().map(({ s, k }) => {
    const pts = s.valeurs.map((v, i) => (v === null ? null : [x(i), y(v)])).filter(Boolean);
    const ep = 2 + 2.5 * k;
    return `<polyline points="${pts.map((p) => p.join(",")).join(" ")}" fill="none" stroke="${s.couleur}" stroke-width="${ep}" stroke-linejoin="round" stroke-linecap="round"/>`
      + pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="${4 + k}" fill="${s.couleur}" stroke="var(--surface)" stroke-width="2"/>`).join("");
  }).join("");
  const etiquettes = mois.map((m, i) => (mois.length <= 14 || i % 2 === 0 ? `<text class="axe" x="${x(i)}" y="${H - 8}" text-anchor="middle">${moisCourt(m)}</text>` : "")).join("");
  const bandes = mois.map((_, i) => `<rect class="cible" data-i="${i}" x="${x(i) - (L - g - d) / mois.length / 2}" y="${h}" width="${(L - g - d) / mois.length}" height="${zone}"/>`).join("");
  cible.innerHTML = `<div class="legende">${series.map((s) => `<span><i style="background:${s.couleur}"></i>${esc(s.nom)}</span>`).join("")}</div>
    <div class="graphe"><svg viewBox="0 0 ${L} ${H}" role="img" aria-label="${esc(series.map((s) => s.nom).join(" et "))} en fin de mois">${grille}${traces}${etiquettes}${bandes}</svg><div class="infobulle" hidden></div></div>`;
  const bulle = $(".infobulle", cible), graphe = $(".graphe", cible);
  $$(".cible", cible).forEach((r) => {
    r.addEventListener("mousemove", (ev) => {
      const i = +r.dataset.i, box = graphe.getBoundingClientRect();
      const [vb, vc] = series.map((s) => s.valeurs[i]);
      bulle.innerHTML = `<b>${esc(moisLong(mois[i]))}</b>${series.map((s) => `<div><span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${s.couleur};margin-right:6px"></i>${esc(s.nom)}</span><b>${s.valeurs[i] === null ? "—" : fmt(s.valeurs[i], 0)}</b></div>`).join("")}${vb !== null && vc !== null ? `<div><span>Différence</span><b>${fmt(vb - vc, Number.isInteger(vb - vc) ? 0 : 2)}</b></div>` : ""}`;
      bulle.hidden = false;
      bulle.style.left = Math.min(ev.clientX - box.left + 14, box.width - bulle.offsetWidth - 4) + "px";
      bulle.style.top = Math.max(0, ev.clientY - box.top - bulle.offsetHeight - 10) + "px";
    });
    r.addEventListener("mouseleave", () => { bulle.hidden = true; });
  });
}

/* Tableau croisé : lignes × colonnes, somme des montants ou nombre d'opérations. */
const DIMENSIONS = { mois: "Mois", compte: "Compte", categorie: "Catégorie", cote: "Côté", sens: "Sens", traitement: "Traitement", statut: "Statut" };
function tableauCroise(lignes, { ligne, colonne, mesure }) {
  const cles = (k) => [...new Set(lignes.map((x) => x[k] || "—"))].sort((a, b) => String(a).localeCompare(String(b), "fr"));
  const L = cles(ligne), C = colonne ? cles(colonne) : ["Total"];
  const cellule = {};
  lignes.forEach((x) => {
    const k = `${x[ligne] || "—"}|${colonne ? x[colonne] || "—" : "Total"}`;
    cellule[k] = (cellule[k] || 0) + (mesure === "nombre" ? 1 : Number(x.montant));
  });
  const val = (v) => (mesure === "nombre" ? (v || 0).toLocaleString("fr-FR") : fmt(v || 0, 0));
  const totalC = (c) => L.reduce((a, l) => a + (cellule[`${l}|${c}`] || 0), 0);
  const totalL = (l) => C.reduce((a, c) => a + (cellule[`${l}|${c}`] || 0), 0);
  return `<div class="tableau-cadre" style="max-height:60vh"><table class="tcd"><thead><tr><th>${DIMENSIONS[ligne]}</th>${C.map((c) => `<th class="num">${esc(ligne === "mois" || colonne !== "mois" ? c : moisCourt(c))}</th>`).join("")}${colonne ? `<th class="num">Total</th>` : ""}</tr></thead><tbody>
    ${L.map((l) => `<tr><td>${esc(ligne === "mois" ? moisLong(l) : l)}</td>${C.map((c) => `<td class="num">${cellule[`${l}|${c}`] ? val(cellule[`${l}|${c}`]) : ""}</td>`).join("")}${colonne ? `<td class="num"><b>${val(totalL(l))}</b></td>` : ""}</tr>`).join("")}
    <tr class="total"><td>Total</td>${C.map((c) => `<td class="num">${val(totalC(c))}</td>`).join("")}${colonne ? `<td class="num">${val(L.reduce((a, l) => a + totalL(l), 0))}</td>` : ""}</tr>
    </tbody></table></div>`;
}

async function vueAnalyse() {
  const F = (S.filtreAnalyse = S.filtreAnalyse || { comptes: [], annee: "", du: "", au: "", brouillons: true,
    tcd: { ligne: "mois", colonne: "categorie", mesure: "montant", cote: "Banque" } });
  if (F.annee) { F.du = `${F.annee}-01-01`; F.au = `${F.annee}-12-31`; }
  const params = new URLSearchParams({ comptes: F.comptes.join(","), du: F.du, au: F.au, brouillons: F.brouillons ? "true" : "false" });
  const a = await api("GET", "/api/analyse?" + params);
  const ind = a.indicateurs, dev = "XAF";
  const opt = (v, l, cur) => `<option value="${esc(v)}" ${cur === v ? "selected" : ""}>${esc(l)}</option>`;
  const tuile = (lib, val, sous) => `<div class="carte kpi"><span class="kpi-lib">${lib}</span><span class="kpi-val">${val}</span><span class="muet petit">${sous}</span></div>`;
  $("#vue").innerHTML = `
    <div class="ligne espace"><div><h1>Analyse des rapprochements</h1>
      <p class="muet">Frais bancaires, flux, suspens et qualité, sur une ou plusieurs périodes et un ou plusieurs comptes. Source : les comptes de banque tels que rapprochés.</p></div>
      <div class="ligne"><a class="btn" id="dossier-xlsx" href="/api/analyse/dossier.xlsx?${params}">Excel (tableaux croisés)</a>
        <button class="btn btn-principal" id="dossier-pdf" type="button">Dossier annuel PDF</button></div></div>
    <div class="carte mt filtres-analyse">
      <label class="petit">Année <select id="fa-annee"><option value="">Toutes</option>${a.annees.map((y) => opt(y, y, F.annee)).join("")}</select></label>
      <label class="petit">ou du <input id="fa-du" type="date" value="${esc(F.annee ? "" : F.du)}"></label>
      <label class="petit">au <input id="fa-au" type="date" value="${esc(F.annee ? "" : F.au)}"></label>
      <span class="filtres">${a.comptes.map((c) => `<button class="puce ${F.comptes.includes(c.id) ? "actif" : ""}" data-fa-compte="${esc(c.id)}" type="button">${esc(c.intitule)}</button>`).join("")}</span>
      <label class="petit"><input id="fa-brouillons" type="checkbox" ${F.brouillons ? "checked" : ""}> Inclure les rapprochements en cours</label>
    </div>
    ${ind.nb_brouillons ? `<div class="statut-bandeau alerte mt">${ind.nb_brouillons} rapprochement(s) non validé(s) inclus : chiffres provisoires.</div>` : ""}
    ${a.ecartees.length ? `<p class="muet petit mt">${a.ecartees.length} rapprochement(s) couvrant les mêmes mois d'un même compte non comptés deux fois (le validé, sinon le plus récent, est retenu).</p>` : ""}
    ${!a.periodes.length ? `<div class="vide carte mt"><div class="gros">▤</div>Aucun rapprochement sur ce périmètre.</div>` : `
    <div class="grille g4 mt">
      ${tuile("Charges bancaires", fmt(ind.charges_bancaires, 0), `frais ${fmt(ind.frais, 0)} · agios ${fmt(ind.agios, 0)} ${dev}`)}
      ${tuile("Encaissements", fmt(ind.entrees, 0), `décaissements ${fmt(ind.sorties, 0)} ${dev}`)}
      ${tuile("Suspens ouverts", `${ind.suspens_nb}`, `${fmt(ind.suspens_montant, 0)} ${dev} en fin de période`)}
      ${tuile("À identifier (4711)", fmt(ind.a_identifier, 0), `${ind.nb_periodes} période(s) · écart max ${fmt(ind.ecart_max, 2)}`)}
    </div>
    <div class="grille g2 mt">
      <div class="carte"><h2>Frais et agios bancaires par mois</h2><p class="muet petit" style="margin-top:0">Frais retenus dans des virements compris.</p><div id="g-frais"></div></div>
      <div class="carte"><h2>Encaissements et décaissements bancaires</h2><p class="muet petit" style="margin-top:0">Entrées au-dessus de la ligne, sorties en dessous.</p><div id="g-flux"></div></div>
    </div>
    <div class="carte mt"><h2>Constats et recommandations</h2>
      <div class="tableau-cadre"><table><thead><tr><th>Point</th><th>Constat</th><th>Recommandation</th></tr></thead><tbody>
      ${(a.constats || []).map((c) => `<tr><td><span class="badge ${c.niveau === "alerte" ? "alerte" : "ok"}">${c.niveau === "alerte" ? "À traiter" : c.niveau === "ok" ? "Conforme" : "À suivre"}</span><div class="petit"><b>${esc(c.theme)}</b></div></td>
        <td class="petit">${esc(c.constat)}</td><td class="petit muet">${esc(c.recommandation || "—")}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="grille g2 mt">
      <div class="carte"><h2>Soldes de fin de mois</h2><p class="muet petit" style="margin-top:0">Banque et comptabilité devraient se superposer : l'espace entre les deux courbes, ce sont les opérations pas encore passées d'un côté.</p><div id="g-soldes"></div></div>
      <div class="carte"><h2>Délais de dénouement</h2><p class="muet petit" style="margin-top:0">Jours entre l'écriture comptable et son passage en banque (négatif : la banque a précédé).</p>
        ${Object.keys(a.delais || {}).length ? `<div class="tableau-cadre"><table><thead><tr><th>Sens</th><th class="num">Opérations</th><th class="num">Moyen</th><th class="num">Médian</th><th class="num">Extrême</th></tr></thead><tbody>
          ${Object.entries(a.delais).map(([k, v]) => `<tr><td>${k}</td><td class="num">${v.n}</td><td class="num">${Number(v.moyenne).toLocaleString("fr-FR")} j</td><td class="num">${v.mediane} j</td><td class="num">${v.max} j</td></tr>`).join("")}</tbody></table></div>
          ${(a.delais_anormaux || []).length ? `<p class="petit mt"><span class="badge alerte">${a.delais_anormaux.length}</span> opération(s) au-delà de 10 jours : ${a.delais_anormaux.slice(0, 3).map((x) => `${esc(x.lettrage)} ${esc(x.libelle)} (${x.jours} j)`).join(" ; ")}</p>` : `<p class="petit muet mt">Aucune opération au-delà de 10 jours.</p>`}`
          : `<p class="muet petit">Pas d'opération rapprochée une à une sur la période.</p>`}</div>
    </div>
    <div class="carte mt"><h2>Concordance des mouvements : banque et comptabilité</h2>
      <p class="muet petit" style="margin-top:0">Écart net du mois = (entrées − sorties en banque) − (entrées − sorties en comptabilité). Cliquez sur un mois : ses causes, dont la somme est exactement l'écart.</p>
      <div class="tableau-cadre"><table><thead><tr><th>Mois</th><th class="num">Entrées banque</th><th class="num">Entrées compta</th><th class="num">Sorties banque</th><th class="num">Sorties compta</th><th class="num">Écart net</th><th>Cause principale</th></tr></thead><tbody>
      ${(a.concordance || []).map((m, i) => `<tr data-conc="${i}" style="cursor:pointer"><td>${esc(moisLong(m.mois))}</td><td class="num">${fmt(m.banque_entrees, 0)}</td><td class="num">${fmt(m.compta_entrees, 0)}</td><td class="num">${fmt(m.banque_sorties, 0)}</td><td class="num">${fmt(m.compta_sorties, 0)}</td>
        <td class="num ${Math.abs(m.ecart) >= 1 ? "neg" : ""}">${fmt(m.ecart, Number.isInteger(Number(m.ecart)) ? 0 : 2)}</td><td class="petit">${Math.abs(m.ecart) >= 1 && m.causes.length ? esc(m.causes[0].libelle.split(" (")[0]) : "—"}</td></tr>
        <tr data-conc-detail="${i}" hidden><td colspan="7" style="background:var(--surface-2)">${m.causes.map((c) => `<div class="ligne espace petit" style="padding:2px 0"><span><b>${esc(c.libelle)}</b><span class="muet"> — ${esc(c.exemples.join(" ; "))}</span></span><b class="num">${fmt(c.montant, Number.isInteger(Number(c.montant)) ? 0 : 2)}</b></div>`).join("") || `<span class="muet petit">Aucun écart ce mois-ci.</span>`}</td></tr>`).join("")}
      </tbody></table></div></div>
    <div class="carte mt"><h2>Rapprochements</h2><div class="tableau-cadre"><table><thead><tr><th>Compte</th><th>Période</th><th>Statut</th><th class="num">Solde banque</th><th class="num">Solde comptable</th><th class="num">Écart</th><th class="num">Pointage</th><th class="num">Suspens</th><th></th></tr></thead><tbody>
      ${a.periodes.map((x) => `<tr><td>${esc(x.compte)}</td><td>${fdate(x.debut)} → ${fdate(x.fin)}</td><td><span class="badge ${x.statut === "Validé" ? "ok" : "info"}">${x.statut}</span></td>
        <td class="num">${fmt(x.solde_banque, 0)}</td><td class="num">${fmt(x.solde_compta, 2)}</td><td class="num ${x.statut_ecart === "ecart" ? "neg" : ""}">${fmt(x.ecart, 2)}</td>
        <td class="num">${Number(x.taux_pointage).toLocaleString("fr-FR")} %</td><td class="num">${x.nb_suspens}</td><td><a href="#rapprochement/${esc(x.id)}">Ouvrir</a></td></tr>`).join("")}</tbody></table></div></div>
    <div class="carte mt"><h2>Suspens ouverts en fin de période <span class="badge">${a.suspens.length}</span></h2>
      ${a.suspens.length ? `<div class="tableau-cadre" style="max-height:40vh"><table><thead><tr><th>Compte</th><th>Côté</th><th>Date</th><th>Libellé</th><th class="num">Montant</th><th class="num">Ancienneté</th></tr></thead><tbody>
        ${a.suspens.map((x) => `<tr><td>${esc(x.compte)}</td><td>${x.cote}</td><td>${fdate(x.date)}</td><td class="lib">${esc(x.libelle)}</td><td class="num">${fmt(x.montant, 0)}</td><td class="num">${x.anciennete ?? ""} j${x.anciennete > 60 ? ` <span class="badge alerte">ancien</span>` : ""}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="muet">Aucun suspens ouvert : chaque opération est rapprochée ou comptabilisée.</p>`}</div>
    <div class="carte mt"><h2>Tableau croisé</h2>
      <div class="filtres-analyse">
        <label class="petit">Lignes <select id="tcd-l">${Object.entries(DIMENSIONS).map(([k, l]) => opt(k, l, F.tcd.ligne)).join("")}</select></label>
        <label class="petit">Colonnes <select id="tcd-c"><option value="">(aucune)</option>${Object.entries(DIMENSIONS).map(([k, l]) => opt(k, l, F.tcd.colonne)).join("")}</select></label>
        <label class="petit">Valeur <select id="tcd-m">${opt("montant", "Somme des montants", F.tcd.mesure)}${opt("nombre", "Nombre d'opérations", F.tcd.mesure)}</select></label>
        <label class="petit">Opérations <select id="tcd-cote">${opt("Banque", "du relevé bancaire", F.tcd.cote)}${opt("Comptabilité", "du grand livre", F.tcd.cote)}${opt("", "des deux", F.tcd.cote)}</select></label>
        <span class="muet petit">Le tableau croise les opérations elles-mêmes : les frais retenus à l'intérieur d'un virement (${fmt(ind.frais_inclus, 0)} ${dev}) sont dans le montant du virement, et comptés à part dans « Charges bancaires ». Pour aller plus loin : le classeur Excel contient toutes les opérations, prêtes pour un tableau croisé dynamique.</span>
      </div><div id="tcd" class="mt"></div></div>`}`;
  const relancer = () => vueAnalyse();
  $("#fa-annee").addEventListener("change", (e) => { F.annee = e.target.value; F.du = F.au = ""; relancer(); });
  ["du", "au"].forEach((k) => $(`#fa-${k}`).addEventListener("change", (e) => { F.annee = ""; F[k] = e.target.value; relancer(); }));
  $("#fa-brouillons").addEventListener("change", (e) => { F.brouillons = e.target.checked; relancer(); });
  $$("[data-fa-compte]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.faCompte;
    F.comptes = F.comptes.includes(id) ? F.comptes.filter((x) => x !== id) : [...F.comptes, id];
    relancer();
  }));
  if (DEMO) $("#dossier-xlsx").addEventListener("click", (e) => { e.preventDefault(); toast("Démo : le dossier est généré par l'application installée."); });
  $("#dossier-pdf").addEventListener("click", () => {
    if (DEMO) return toast("Démo : le dossier est généré par l'application installée.");
    const url = "/api/analyse/dossier.pdf?" + params;
    modale(`<div class="ligne espace" style="margin-right:32px"><h2 id="modale-titre" style="margin:0">Dossier de rapprochement</h2>
        <a class="btn btn-petit" href="${url}" target="_blank" rel="noopener">Ouvrir à l'extérieur</a></div>
      <div class="apercu-cadre mt"><div class="apercu-attente"><span class="chargement"></span> Génération du PDF…</div><iframe title="Dossier de rapprochement" src="${url}"></iframe></div>`, (m) => {
      $(".modale-boite").classList.add("large");
      $("iframe", m).addEventListener("load", () => $(".apercu-attente", m)?.remove());
    });
  });
  if (!a.periodes.length) return;
  const st = getComputedStyle(document.documentElement);
  const c1 = st.getPropertyValue("--serie-1").trim(), c2 = st.getPropertyValue("--serie-2").trim();
  graphiqueColonnes($("#g-frais"), { mois: a.frais_mois.map((x) => x.mois), mode: "empile",
    series: a.series.map((nom, k) => ({ nom, couleur: k ? c2 : c1, valeurs: a.frais_mois.map((x) => Number(x[nom])) })) });
  graphiqueColonnes($("#g-flux"), { mois: a.flux_mois.map((x) => x.mois), mode: "miroir",
    series: [{ nom: "Encaissements", couleur: c1, valeurs: a.flux_mois.map((x) => Number(x.entrees)) },
             { nom: "Décaissements", couleur: c2, valeurs: a.flux_mois.map((x) => Number(x.sorties)) }] });
  graphiqueCourbes($("#g-soldes"), { mois: (a.soldes_mois || []).map((x) => x.mois),
    series: [{ nom: "Solde bancaire", couleur: c1, valeurs: a.soldes_mois.map((x) => (x.banque === null ? null : Number(x.banque))) },
             { nom: "Solde comptable", couleur: c2, valeurs: a.soldes_mois.map((x) => (x.compta === null ? null : Number(x.compta))) }] });
  $$("[data-conc]").forEach((tr) => tr.addEventListener("click", () => {
    const d = $(`[data-conc-detail="${tr.dataset.conc}"]`);
    d.hidden = !d.hidden;
  }));
  const rendreTcd = () => {
    const ls = a.lignes.filter((x) => !F.tcd.cote || x.cote === F.tcd.cote);
    $("#tcd").innerHTML = tableauCroise(ls, F.tcd);
  };
  [["tcd-l", "ligne"], ["tcd-c", "colonne"], ["tcd-m", "mesure"], ["tcd-cote", "cote"]].forEach(([id, k]) =>
    $("#" + id).addEventListener("change", (e) => { F.tcd[k] = e.target.value; rendreTcd(); }));
  rendreTcd();
}

/* Une fois après chaque mise à jour : ce qui change pour l'utilisateur. */
async function afficherNouveautes() {
  let n;
  try { n = await api("GET", "/api/nouveautes"); } catch (_) { return; }
  if (n.deja_vues || !n.points.length) return;
  // Bandeau hors de la vue : il survit aux changements de page (l'analyse automatique en provoque au démarrage).
  const b = $("#bandeau-nouveautes");
  const vu = () => { b.hidden = true; api("POST", "/api/nouveautes/vues").catch(() => {}); };
  b.innerHTML = `<span>✨ <b>Easy Rappro ${esc(n.version)}</b> : ${n.points.length} nouveautés.</span>
    <button class="btn btn-petit btn-principal" id="nv-voir" type="button">Voir les nouveautés</button>
    <button class="btn btn-petit" id="nv-fermer" type="button" aria-label="Masquer les nouveautés">✕</button>`;
  b.hidden = false;
  $("#nv-fermer").addEventListener("click", vu);
  $("#nv-voir").addEventListener("click", () => modale(`<h2 id="modale-titre">Nouveautés de la version ${esc(n.version)}</h2>
    <ul class="nouveautes">${n.points.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <div class="ligne mt" style="justify-content:flex-end"><button class="btn btn-principal" id="nv-ok" type="button">Compris</button></div>`, (m) => {
    $("#nv-ok", m).addEventListener("click", () => { fermerModale(); vu(); });
  }));
}

/* ── Démarrage ───────────────────────────────────────────────────────────── */
(async function demarrer() {
  try {
    const v = await api("GET", "/api/version");
    $("#version").textContent = "v" + v.version;
  } catch (_) { /* ignoré */ }
  route();
  if (!DEMO) {
    setInterval(() => fetch("/api/version").catch(() => {}), 20000); // signe de vie pour le lanceur
    setTimeout(async () => { try { const m = await api("GET", "/api/mise-a-jour"); if (m.disponible) afficherMaj(m); } catch (_) { /* hors ligne */ } }, 3000);
    afficherNouveautes();
  }
})();
