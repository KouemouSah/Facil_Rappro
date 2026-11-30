import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// Seuls chiffres publiés : mesurés sur le cas pilote (voir docs/index.md).
const CHIFFRES = [
  { valeur: (p: number) => `~${Math.max(1, Math.round(p))} min`, cible: 1, libelle: "d'analyse sur le cas pilote" },
  { valeur: (p: number) => `${Math.round(p)} / 17`, cible: 17, libelle: "écritures comptables pointées automatiquement" },
  { valeur: () => "0", cible: 0, libelle: "donnée comptable envoyée sur Internet" },
];

export const Preuves: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: C.fondVert, alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 70 }}>
      <div style={{ fontFamily: FONT_TITRE, fontWeight: 700, fontSize: 60, color: C.nuit, opacity: interpolate(frame, [0, 14], [0, 1], clamp) }}>
        Sur le cas pilote
      </div>
      <div style={{ display: "flex", gap: 60 }}>
        {CHIFFRES.map((c, i) => {
          const s = spring({ frame: frame - 8 - i * 10, fps, config: { damping: 200 }, durationInFrames: 30 });
          return (
            <div
              key={c.libelle}
              style={{
                width: 470,
                height: 300,
                borderRadius: 28,
                background: C.blanc,
                border: `2px solid ${C.filet}`,
                boxShadow: "0 18px 40px rgba(27,74,31,.12)",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                gap: 18,
                opacity: s,
                translate: `0 ${interpolate(s, [0, 1], [40, 0])}px`,
              }}
            >
              <div style={{ fontFamily: FONT_TITRE, fontWeight: 800, fontSize: 104, color: C.accent, lineHeight: 1 }}>
                {c.valeur(c.cible * s)}
              </div>
              <div style={{ fontFamily: FONT_TEXTE, fontSize: 28, color: C.texte, textAlign: "center", width: 380, lineHeight: 1.35 }}>
                {c.libelle}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
