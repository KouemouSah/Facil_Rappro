import { AbsoluteFill, Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const TitleCard: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const logo = spring({ frame: frame - 4, fps, config: { damping: 12, stiffness: 120 } });
  const titre = spring({ frame: frame - 16, fps, config: { damping: 200 } });
  const by = spring({ frame: frame - 30, fps, config: { damping: 200 } });
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 30% 30%, #1F6B33 0%, ${C.nuit} 45%, ${C.nuitProfond} 100%)`,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      {/* Anneaux décoratifs */}
      {[0, 1, 2].map((i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            width: 560 + i * 260,
            height: 560 + i * 260,
            borderRadius: 999,
            border: `2px solid rgba(156,203,94,${0.22 - i * 0.06})`,
            scale: String(interpolate(frame, [0, 120], [0.85 + i * 0.03, 1.05 + i * 0.03], clamp)),
            opacity: interpolate(frame, [0, 20], [0, 1], clamp),
          }}
        />
      ))}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 26 }}>
        <div
          style={{
            width: 190,
            height: 190,
            borderRadius: 999,
            background: C.blanc,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            scale: String(logo),
            rotate: `${interpolate(logo, [0, 1], [-30, 0])}deg`,
            boxShadow: "0 24px 60px rgba(0,0,0,.35)",
          }}
        >
          <Img src={staticFile("brand/icon-512.png")} style={{ width: 160, height: 160 }} />
        </div>
        <div
          style={{
            fontFamily: FONT_TITRE,
            fontWeight: 800,
            fontSize: 150,
            color: C.blanc,
            letterSpacing: -3,
            lineHeight: 1,
            opacity: titre,
            translate: `0 ${interpolate(titre, [0, 1], [40, 0])}px`,
          }}
        >
          Easy Rappro
        </div>
        <div
          style={{
            fontFamily: FONT_TITRE,
            fontWeight: 600,
            fontSize: 56,
            color: C.accentClair,
            opacity: by,
            translate: `0 ${interpolate(by, [0, 1], [20, 0])}px`,
          }}
        >
          by Facil
        </div>
        <div
          style={{
            marginTop: 16,
            fontFamily: FONT_TEXTE,
            fontSize: 38,
            color: "rgba(255,255,255,.88)",
            opacity: interpolate(frame, [48, 66], [0, 1], { ...clamp, easing: Easing.bezier(0.16, 1, 0.3, 1) }),
          }}
        >
          Le rapprochement bancaire automatique, 100 % local
        </div>
      </div>
    </AbsoluteFill>
  );
};
