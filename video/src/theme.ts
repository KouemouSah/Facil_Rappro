import { loadFont as loadPoppins } from "@remotion/google-fonts/Poppins";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";

const poppins = loadPoppins("normal", { weights: ["500", "600", "700", "800"], subsets: ["latin", "latin-ext"] });
const inter = loadInter("normal", { weights: ["400", "500", "600", "700"], subsets: ["latin", "latin-ext"] });

export const FONT_TITRE = poppins.fontFamily;
export const FONT_TEXTE = inter.fontFamily;

// Charte FACIL
export const C = {
  accent: "#468C00",
  accentTexte: "#326E00",
  accentClair: "#9CCB5E",
  nuit: "#1B4A1F",
  nuitProfond: "#0E3416",
  fond: "#F4F6F2",
  fondVert: "#EEF5E4",
  encre: "#141414",
  texte: "#33372F",
  gris: "#5E645A",
  filet: "#D9DDD4",
  blanc: "#FFFFFF",
};

export const FPS = 30;
export const W = 1920;
export const H = 1080;
