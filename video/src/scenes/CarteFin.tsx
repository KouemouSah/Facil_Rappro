import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const CarteFin: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 24 });
  const info = interpolate(frame, [18, 34], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ background: C.blanc, alignItems: "center", justifyContent: "center" }}>
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 14, background: C.accent }} />
      <div style={{ display: "flex", alignItems: "center", gap: 46, opacity: s, scale: String(interpolate(s, [0, 1], [0.92, 1])) }}>
        <Img src={staticFile("brand/logo-facil.png")} style={{ height: 170 }} />
        <div style={{ width: 3, height: 150, background: C.filet }} />
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ fontFamily: FONT_TITRE, fontWeight: 800, fontSize: 92, color: C.encre, lineHeight: 1 }}>Easy Rappro</div>
          <div style={{ fontFamily: FONT_TITRE, fontWeight: 600, fontSize: 46, color: C.accentTexte }}>by Facil</div>
        </div>
      </div>
      <div
        style={{
          marginTop: 70,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
          opacity: info,
          translate: `0 ${interpolate(info, [0, 1], [20, 0])}px`,
        }}
      >
        <div style={{ fontFamily: FONT_TEXTE, fontSize: 34, color: C.texte }}>
          Éditeur : <b style={{ color: C.encre }}>Studio Facil par Emac SAH</b> · © 2026
        </div>
        <div style={{ fontFamily: FONT_TEXTE, fontSize: 32, color: C.gris }}>emacsah.com · sah@emacsah.com · +33 6 99 33 12 30</div>
        <div
          style={{
            marginTop: 26,
            fontFamily: FONT_TEXTE,
            fontWeight: 600,
            fontSize: 30,
            color: C.blanc,
            background: C.nuit,
            padding: "16px 34px",
            borderRadius: 999,
            opacity: interpolate(frame, [34, 48], [0, 1], clamp),
          }}
        >
          Menu Aide : guide pas à pas et documentation
        </div>
      </div>
    </AbsoluteFill>
  );
};
