import { AbsoluteFill } from "remotion";
import { FenetreApp, Fil, Legende, Plan } from "../composants";
import { C } from "../theme";

export const Etape: React.FC<{ numero: string; titre: string; texte: string; puces?: string[]; plans: Plan[] }> = ({
  numero,
  titre,
  texte,
  puces,
  plans,
}) => (
  <AbsoluteFill style={{ background: `linear-gradient(135deg, ${C.fond} 0%, ${C.fondVert} 100%)` }}>
    <div style={{ position: "absolute", left: 100, top: 0, bottom: 90, display: "flex", alignItems: "center" }}>
      <Legende numero={numero} titre={titre} texte={texte} puces={puces} />
    </div>
    <div style={{ position: "absolute", right: 90, top: 96 }}>
      <FenetreApp largeur={1220} plans={plans} />
    </div>
    <Fil actif={Number(numero)} />
  </AbsoluteFill>
);

export const Deposer: React.FC = () => (
  <Etape
    numero="1"
    titre="Déposer"
    texte="Le relevé de la banque et l'extrait du compte banque, tels quels."
    puces={["PDF, même scanné", "Excel, CSV, OFX", "Analyse lancée seule"]}
    plans={[
      { src: "02-accueil-depot.jpg", de: 0, a: 105, focus: [551, 382], zoom: 1.22, halo: true, legende: "Fichier déposé : lu aussitôt", legendeCote: "bas" },
      { src: "03-analyse.jpg", de: 105, a: 210, focus: [1256, 202], zoom: 1.45, legende: "Lecture et contrôles en cours", legendeCote: "gauche" },
    ]}
  />
);

export const Verifier: React.FC = () => (
  <Etape
    numero="2"
    titre="Vérifier"
    texte="Synthèse, écarts expliqués et écritures proposées : vous gardez la main."
    puces={["Soldes contrôlés", "Écarts classés", "Pointage manuel possible"]}
    plans={[
      { src: "04-synthese.jpg", de: 0, a: 125, focus: [1274, 236], zoom: 1.45, halo: true, legende: "Écart final 0,00 : équilibré", legendeCote: "bas", decal: 70 },
      { src: "05-ecarts.jpg", de: 125, a: 255, focus: [1080, 626], zoom: 1.3, halo: true, legende: "Catégorie et compte proposés", legendeCote: "haut" },
      { src: "06-ecritures.jpg", de: 255, a: 390, focus: [720, 562], zoom: 1.25, legende: "Écritures prêtes à importer", legendeCote: "bas" },
    ]}
  />
);

export const Valider: React.FC = () => (
  <Etape
    numero="3"
    titre="Valider"
    texte="Un clic : rapports générés, pièces archivées dans 2_TRAITES."
    puces={["État PDF signable", "Classeur Excel", "Écritures CSV"]}
    plans={[
      { src: "08-validation.jpg", de: 0, a: 125, focus: [922, 598], zoom: 1.3, clic: true, legende: "Valider et générer", legendeCote: "bas" },
      { src: "09-valide.jpg", de: 125, a: 270, focus: [873, 511], zoom: 1.25, halo: true, legende: "Tout est rangé et tracé", legendeCote: "bas", decal: 135 },
    ]}
  />
);
