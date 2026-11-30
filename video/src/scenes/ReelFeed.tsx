import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const CARTE_H = 760;
const CARTE_W = 560;
const PAS = 34; // images entre deux « swipes »

const Carte: React.FC<{ titre: string; badge: string; children: React.ReactNode }> = ({ titre, badge, children }) => (
  <div
    style={{
      width: CARTE_W,
      height: CARTE_H - 40,
      borderRadius: 30,
      background: C.blanc,
      overflow: "hidden",
      display: "flex",
      flexDirection: "column",
      boxShadow: "0 24px 60px rgba(0,0,0,.35)",
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: 14, padding: "20px 24px", borderBottom: `1px solid ${C.filet}` }}>
      <span
        style={{
          fontFamily: FONT_TEXTE,
          fontWeight: 700,
          fontSize: 20,
          color: C.blanc,
          background: C.accent,
          borderRadius: 8,
          padding: "4px 10px",
        }}
      >
        {badge}
      </span>
      <span style={{ fontFamily: FONT_TITRE, fontWeight: 600, fontSize: 26, color: C.encre }}>{titre}</span>
    </div>
    <div style={{ flex: 1, overflow: "hidden", position: "relative" }}>{children}</div>
  </div>
);

const Page: React.FC<{ src: string }> = ({ src }) => (
  <Img src={staticFile(`captures/${src}`)} style={{ width: CARTE_W, display: "block" }} />
);

const ONGLETS = ["État de rapprochement", "Écritures à passer", "Pointages", "Non pointées", "Contrôles", "Relevé bancaire", "Extrait comptable", "Journal d'audit"];
const CSV = [
  ["30/09/2026", "52110000", "ENCAISSEMENT À IDENTIFIER", "150 000", ""],
  ["30/09/2026", "4111", "ENCAISSEMENT À IDENTIFIER", "", "150 000"],
  ["30/09/2026", "6318", "FRAIS BANCAIRES", "39 500", ""],
  ["30/09/2026", "52110000", "FRAIS BANCAIRES", "", "39 500"],
  ["30/09/2026", "6745", "AGIOS", "18 750", ""],
  ["30/09/2026", "52110000", "AGIOS", "", "18 750"],
];

const cartes = [
  <Carte key="pdf" titre="État de rapprochement" badge="PDF">
    <Page src="pdf-1.jpg" />
  </Carte>,
  <Carte key="xlsx" titre="Classeur de travail" badge="XLSX">
    <div style={{ padding: 26, display: "flex", flexDirection: "column", gap: 12 }}>
      {ONGLETS.map((o, i) => (
        <div
          key={o}
          style={{
            fontFamily: FONT_TEXTE,
            fontSize: 26,
            padding: "13px 18px",
            borderRadius: 12,
            background: i === 0 ? C.fondVert : "#F7F8F5",
            border: `1px solid ${i === 0 ? C.accent : C.filet}`,
            color: C.texte,
            display: "flex",
            gap: 14,
          }}
        >
          <span style={{ color: C.accentTexte, fontWeight: 700, width: 26 }}>{i + 1}</span>
          {o}
        </div>
      ))}
    </div>
  </Carte>,
  <Carte key="csv" titre="Écritures à importer" badge="CSV">
    <div style={{ padding: "18px 18px", display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ fontFamily: "monospace", fontSize: 19, color: C.gris, padding: "6px 8px" }}>Date ; Compte ; Libellé ; Débit ; Crédit</div>
      {CSV.map((l, i) => (
        <div
          key={i}
          style={{
            fontFamily: "monospace",
            fontSize: 19,
            padding: "12px 8px",
            borderRadius: 8,
            background: i % 2 ? "#F7F8F5" : C.blanc,
            color: C.texte,
            display: "grid",
            gridTemplateColumns: "118px 100px 1fr 82px 82px",
            gap: 6,
          }}
        >
          {l.map((c, j) => (
            <span key={j} style={{ textAlign: j >= 3 ? "right" : "left", fontWeight: j === 1 ? 700 : 400, whiteSpace: "nowrap", overflow: "hidden" }}>
              {c}
            </span>
          ))}
        </div>
      ))}
      <div style={{ marginTop: 18, fontFamily: FONT_TEXTE, fontSize: 24, color: C.accentTexte, fontWeight: 600, padding: "0 8px" }}>
        Équilibré : 208 250 au débit = 208 250 au crédit
      </div>
    </div>
  </Carte>,
  <Carte key="pdf3" titre="Contrôles et correspondances" badge="PDF">
    <Page src="pdf-3.jpg" />
  </Carte>,
];

export const ReelFeed: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // Défilement par à-coups, comme un fil de « reels ».
  let decalage = 0;
  for (let k = 1; k < cartes.length; k++) {
    decalage += spring({ frame: frame - (12 + (k - 1) * PAS), fps, config: { damping: 18, stiffness: 140 } });
  }
  const actif = Math.min(cartes.length - 1, Math.round(decalage));
  const entree = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 20 });
  return (
    <AbsoluteFill style={{ background: `linear-gradient(160deg, ${C.nuitProfond} 0%, ${C.nuit} 100%)` }}>
      <div style={{ position: "absolute", left: 150, top: 0, bottom: 0, width: 760, display: "flex", flexDirection: "column", justifyContent: "center", gap: 26 }}>
        <div style={{ fontFamily: FONT_TEXTE, fontWeight: 600, fontSize: 28, color: C.accentClair, letterSpacing: 3, opacity: entree }}>
          À LA VALIDATION
        </div>
        <div style={{ fontFamily: FONT_TITRE, fontWeight: 700, fontSize: 80, lineHeight: 1.05, color: C.blanc, opacity: entree, translate: `${interpolate(entree, [0, 1], [-30, 0])}px 0` }}>
          Vos livrables, générés en un clic
        </div>
        <div style={{ fontFamily: FONT_TEXTE, fontSize: 32, color: "rgba(255,255,255,.82)", lineHeight: 1.4, opacity: interpolate(frame, [10, 26], [0, 1], clamp) }}>
          Au nom et au logo de votre entreprise, avec la mention de l'éditeur.
        </div>
        <div style={{ display: "flex", gap: 12, marginTop: 10 }}>
          {cartes.map((_, i) => (
            <div key={i} style={{ width: i === actif ? 54 : 16, height: 16, borderRadius: 999, background: i === actif ? C.accentClair : "rgba(255,255,255,.3)" }} />
          ))}
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          right: 230,
          top: (1080 - CARTE_H) / 2,
          width: CARTE_W,
          height: CARTE_H,
          overflow: "hidden",
          borderRadius: 34,
        }}
      >
        <div style={{ translate: `0 ${-decalage * CARTE_H}px`, display: "flex", flexDirection: "column" }}>
          {cartes.map((c, i) => (
            <div
              key={i}
              style={{
                height: CARTE_H,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                scale: String(interpolate(Math.abs(decalage - i), [0, 1], [1, 0.9], clamp)),
              }}
            >
              {c}
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
