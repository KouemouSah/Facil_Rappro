import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// Pictogrammes Lucide (licence ISC), tracés en ligne.
const ICONES: Record<string, string[]> = {
  local: [
    "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",
    "m9 12 2 2 4-4",
  ],
  ocr: ["M3 7V5a2 2 0 0 1 2-2h2", "M17 3h2a2 2 0 0 1 2 2v2", "M21 17v2a2 2 0 0 1-2 2h-2", "M7 21H5a2 2 0 0 1-2-2v-2", "M7 8h8", "M7 12h10", "M7 16h6"],
  controles: ["m3 17 2 2 4-4", "m3 7 2 2 4-4", "M13 6h8", "M13 12h8", "M13 18h8"],
  ecritures: ["M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20", "m9 9.5 2 2 4-4"],
  fichiers: ["M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z", "M14 2v4a2 2 0 0 0 2 2h4", "M8 13h2", "M14 13h2", "M8 17h2", "M14 17h2"],
};

const ATOUTS: { icone: string; titre: string; sous: string }[] = [
  { icone: "local", titre: "100 % local", sous: "aucune donnée envoyée" },
  { icone: "ocr", titre: "PDF scannés", sous: "lus par OCR" },
  { icone: "controles", titre: "Contrôles", sous: "soldes et cohérence" },
  { icone: "ecritures", titre: "SYSCOHADA", sous: "frais, agios, attente" },
  { icone: "fichiers", titre: "Excel · PDF · CSV", sous: "prêts à archiver" },
];

const Picto: React.FC<{ nom: string; taille: number; couleur: string }> = ({ nom, taille, couleur }) => (
  <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke={couleur} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
    {ICONES[nom].map((d) => (
      <path key={d} d={d} />
    ))}
  </svg>
);

export const IconStrike: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const titre = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 20 });
  return (
    <AbsoluteFill style={{ background: C.nuit, alignItems: "center", justifyContent: "center" }}>
      <div
        style={{
          position: "absolute",
          top: 150,
          fontFamily: FONT_TITRE,
          fontWeight: 700,
          fontSize: 66,
          color: C.blanc,
          opacity: titre,
          translate: `0 ${interpolate(titre, [0, 1], [-30, 0])}px`,
        }}
      >
        Ce qu'Easy Rappro fait pour vous
      </div>
      <div style={{ display: "flex", gap: 30, marginTop: 70 }}>
        {ATOUTS.map((a, i) => {
          const debut = 16 + i * 16;
          const t = frame - debut;
          // « Strike » : l'icône tombe de très grand, frappe, puis une onde de choc se propage.
          const frappe = spring({ frame: t, fps, config: { damping: 11, stiffness: 190, mass: 0.7 } });
          const onde = interpolate(t, [6, 26], [0, 1], clamp);
          return (
            <div key={a.titre} style={{ width: 320, display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
              <div style={{ position: "relative", width: 200, height: 200, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: 999,
                    border: `4px solid ${C.accentClair}`,
                    opacity: t < 6 ? 0 : 1 - onde,
                    scale: String(0.8 + onde * 0.7),
                  }}
                />
                <div
                  style={{
                    width: 200,
                    height: 200,
                    borderRadius: 48,
                    background: `linear-gradient(145deg, ${C.accent} 0%, #2F6B00 100%)`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    boxShadow: "0 20px 50px rgba(0,0,0,.35)",
                    opacity: t < 0 ? 0 : interpolate(t, [0, 4], [0, 1], clamp),
                    scale: String(interpolate(frappe, [0, 1], [2.6, 1])),
                    rotate: `${interpolate(frappe, [0, 1], [-14, 0])}deg`,
                  }}
                >
                  <Picto nom={a.icone} taille={112} couleur={C.blanc} />
                </div>
              </div>
              <div
                style={{
                  fontFamily: FONT_TITRE,
                  fontWeight: 700,
                  fontSize: 36,
                  whiteSpace: "nowrap",
                  color: C.blanc,
                  textAlign: "center",
                  opacity: interpolate(t, [8, 18], [0, 1], clamp),
                }}
              >
                {a.titre}
              </div>
              <div
                style={{
                  fontFamily: FONT_TEXTE,
                  fontSize: 27,
                  color: C.accentClair,
                  textAlign: "center",
                  opacity: interpolate(t, [12, 22], [0, 1], clamp),
                }}
              >
                {a.sous}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
