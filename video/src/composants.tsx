import React from "react";
import { Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_TEXTE, FONT_TITRE } from "./theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const doux = Easing.bezier(0.16, 1, 0.3, 1);

// Dimensions « CSS » des captures (1440 × 900, rendues en ×2).
export const CAP_W = 1440;
export const CAP_H = 900;

export type Plan = {
  src: string; // fichier dans public/captures
  de: number; // image de début (relative à la scène)
  a: number; // image de fin
  focus: [number, number]; // point d'intérêt en px CSS de la capture
  zoom: number; // zoom final
  halo?: boolean;
  clic?: boolean; // curseur qui vient cliquer le point d'intérêt
  legende?: string; // bulle près du point d'intérêt
  legendeCote?: "gauche" | "droite" | "haut" | "bas";
  decal?: number; // distance bulle ↔ point d'intérêt (px)
};

/** Fenêtre d'application (barre de titre façon Edge « app ») contenant une suite de plans zoomés. */
export const FenetreApp: React.FC<{ plans: Plan[]; largeur: number; titre?: string }> = ({ plans, largeur, titre }) => {
  const frame = useCurrentFrame();
  const echelle = largeur / CAP_W;
  const hauteur = CAP_H * echelle;
  const barre = 44;
  return (
    <div
      style={{
        width: largeur,
        height: hauteur + barre,
        borderRadius: 18,
        overflow: "hidden",
        background: C.blanc,
        boxShadow: "0 30px 80px rgba(14,52,22,.28), 0 8px 24px rgba(14,52,22,.16)",
        border: `1px solid ${C.filet}`,
        position: "relative",
      }}
    >
      <div
        style={{
          height: barre,
          background: "#EEF1EA",
          display: "flex",
          alignItems: "center",
          gap: 10,
          padding: "0 18px",
          borderBottom: `1px solid ${C.filet}`,
        }}
      >
        <Img src={staticFile("brand/icon-512.png")} style={{ width: 22, height: 22 }} />
        <span style={{ fontFamily: FONT_TEXTE, fontSize: 17, color: C.texte, fontWeight: 500 }}>
          {titre ?? "Easy Rappro by Facil"}
        </span>
        <span style={{ flex: 1 }} />
        {["—", "▢", "✕"].map((s) => (
          <span key={s} style={{ fontFamily: FONT_TEXTE, fontSize: 16, color: C.gris, width: 34, textAlign: "center" }}>
            {s}
          </span>
        ))}
      </div>
      <div style={{ position: "relative", width: largeur, height: hauteur, overflow: "hidden" }}>
        {plans.map((p, i) => {
          if (frame < p.de - 12 || frame > p.a + 12) return null;
          const opacite = interpolate(frame, [p.de - 12, p.de, p.a, p.a + 12], [i === 0 ? 1 : 0, 1, 1, i === plans.length - 1 ? 1 : 0], clamp);
          const z = interpolate(frame, [p.de, p.a], [1, p.zoom], { ...clamp, easing: Easing.bezier(0.45, 0, 0.25, 1) });
          return (
            <div key={i} style={{ position: "absolute", inset: 0, opacity: opacite }}>
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  top: 0,
                  width: CAP_W,
                  height: CAP_H,
                  transformOrigin: "0 0",
                  scale: String(echelle),
                }}
              >
                <div
                  style={{
                    width: CAP_W,
                    height: CAP_H,
                    transformOrigin: `${p.focus[0]}px ${p.focus[1]}px`,
                    scale: String(z),
                    position: "relative",
                  }}
                >
                  <Img src={staticFile(`captures/${p.src}`)} style={{ width: CAP_W, height: CAP_H, display: "block" }} />
                </div>
              </div>
              {p.halo ? <Halo x={p.focus[0] * echelle} y={p.focus[1] * echelle} debut={p.de + 18} /> : null}
              {p.clic ? <Curseur x={p.focus[0] * echelle} y={p.focus[1] * echelle} debut={p.de + 8} /> : null}
              {p.legende ? (
                <Bulle x={p.focus[0] * echelle} y={p.focus[1] * echelle} debut={p.de + 22} cote={p.legendeCote ?? "bas"} largeurCadre={largeur} decal={p.decal}>
                  {p.legende}
                </Bulle>
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/** Anneau pulsé sur l'élément important. */
export const Halo: React.FC<{ x: number; y: number; debut: number }> = ({ x, y, debut }) => {
  const frame = useCurrentFrame();
  const t = frame - debut;
  if (t < 0) return null;
  const cycle = (t % 36) / 36;
  const apparition = interpolate(t, [0, 10], [0, 1], clamp);
  return (
    <>
      <div
        style={{
          position: "absolute",
          left: x - 34,
          top: y - 34,
          width: 68,
          height: 68,
          borderRadius: 999,
          border: `4px solid ${C.accent}`,
          opacity: apparition * (1 - cycle),
          scale: String(0.7 + cycle * 0.9),
        }}
      />
      <div
        style={{
          position: "absolute",
          left: x - 12,
          top: y - 12,
          width: 24,
          height: 24,
          borderRadius: 999,
          background: "rgba(70,140,0,.35)",
          opacity: apparition,
        }}
      />
    </>
  );
};

/** Curseur qui glisse vers la cible puis clique (onde). */
export const Curseur: React.FC<{ x: number; y: number; debut: number }> = ({ x, y, debut }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame - debut;
  if (t < 0) return null;
  const arrivee = spring({ frame: t, fps, config: { damping: 200 }, durationInFrames: 22 });
  const cx = interpolate(arrivee, [0, 1], [x + 220, x]);
  const cy = interpolate(arrivee, [0, 1], [y + 160, y]);
  const tc = t - 24;
  const pression = tc >= 0 && tc < 8 ? 0.85 : 1;
  return (
    <>
      {tc >= 0 ? (
        <div
          style={{
            position: "absolute",
            left: x - 30,
            top: y - 30,
            width: 60,
            height: 60,
            borderRadius: 999,
            background: "rgba(70,140,0,.30)",
            opacity: interpolate(tc, [0, 18], [1, 0], clamp),
            scale: String(interpolate(tc, [0, 18], [0.3, 1.6], clamp)),
          }}
        />
      ) : null}
      <svg
        width="34"
        height="40"
        viewBox="0 0 24 28"
        style={{ position: "absolute", left: cx - 4, top: cy - 3, scale: String(pression), filter: "drop-shadow(0 3px 4px rgba(0,0,0,.35))" }}
      >
        <path d="M2 2 L2 22 L7.5 17 L11 25 L14.5 23.5 L11 15.8 L18.5 15.8 Z" fill="#141414" stroke="#fff" strokeWidth="1.6" strokeLinejoin="round" />
      </svg>
    </>
  );
};

/** Bulle de légende accrochée au point d'intérêt. */
export const Bulle: React.FC<{
  x: number;
  y: number;
  debut: number;
  cote: "gauche" | "droite" | "haut" | "bas";
  largeurCadre: number;
  decal?: number;
  children: React.ReactNode;
}> = ({ x, y, debut, cote, largeurCadre, decal: decalVoulu, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame - debut;
  if (t < 0) return null;
  const s = spring({ frame: t, fps, config: { damping: 16, stiffness: 160 } });
  const decal = decalVoulu ?? 58;
  // Largeur estimée (Inter 26 px semi-gras) : la bulle reste entièrement dans la fenêtre.
  const largeurEstimee = String(children).length * 14.6 + 50;
  const gaucheBornee = Math.min(Math.max(x - largeurEstimee / 2, 16), largeurCadre - largeurEstimee - 16);
  const pos: React.CSSProperties =
    cote === "bas"
      ? { left: gaucheBornee, top: y + decal }
      : cote === "haut"
        ? { left: gaucheBornee, top: y - decal, translate: "0 -100%" }
        : cote === "gauche"
          ? { left: x - decal, top: y, translate: "-100% -50%" }
          : { left: x + decal, top: y, translate: "0 -50%" };
  return (
    <div
      style={{
        position: "absolute",
        ...pos,
        background: C.nuit,
        color: C.blanc,
        fontFamily: FONT_TEXTE,
        fontWeight: 600,
        fontSize: 26,
        padding: "14px 22px",
        borderRadius: 14,
        whiteSpace: "nowrap",
        boxShadow: "0 12px 30px rgba(14,52,22,.35)",
        opacity: s,
        scale: String(interpolate(s, [0, 1], [0.8, 1])),
        borderLeft: `6px solid ${C.accentClair}`,
      }}
    >
      {children}
    </div>
  );
};

/** Pastille de titre d'étape + texte, côté gauche. */
export const Legende: React.FC<{ numero: string; titre: string; texte: string; puces?: string[] }> = ({ numero, titre, texte, puces }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 24 });
  return (
    <div style={{ width: 470, display: "flex", flexDirection: "column", gap: 22 }}>
      <div
        style={{
          width: 96,
          height: 96,
          borderRadius: 26,
          background: C.accent,
          color: C.blanc,
          fontFamily: FONT_TITRE,
          fontWeight: 800,
          fontSize: 56,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          scale: String(interpolate(s, [0, 1], [0.4, 1])),
          opacity: s,
          boxShadow: "0 14px 30px rgba(70,140,0,.35)",
        }}
      >
        {numero}
      </div>
      <div
        style={{
          fontFamily: FONT_TITRE,
          fontWeight: 700,
          fontSize: 76,
          color: C.nuit,
          lineHeight: 1.02,
          opacity: s,
          translate: `${interpolate(s, [0, 1], [-40, 0])}px 0`,
        }}
      >
        {titre}
      </div>
      <div
        style={{
          fontFamily: FONT_TEXTE,
          fontSize: 32,
          lineHeight: 1.38,
          color: C.texte,
          opacity: interpolate(frame, [10, 26], [0, 1], clamp),
        }}
      >
        {texte}
      </div>
      {puces ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 6 }}>
          {puces.map((p, i) => (
            <div
              key={p}
              style={{
                fontFamily: FONT_TEXTE,
                fontSize: 27,
                fontWeight: 600,
                color: C.accentTexte,
                display: "flex",
                gap: 12,
                alignItems: "center",
                opacity: interpolate(frame, [26 + i * 8, 36 + i * 8], [0, 1], clamp),
                translate: `${interpolate(frame, [26 + i * 8, 36 + i * 8], [20, 0], { ...clamp, easing: doux })}px 0`,
              }}
            >
              <span
                style={{
                  width: 30,
                  height: 30,
                  borderRadius: 999,
                  background: C.fondVert,
                  border: `2px solid ${C.accent}`,
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 17,
                }}
              >
                ✓
              </span>
              {p}
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
};

/** Barre de progression des 3 étapes, en bas. */
export const Fil: React.FC<{ actif: number }> = ({ actif }) => {
  const etapes = ["Déposer", "Vérifier", "Valider"];
  return (
    <div style={{ position: "absolute", left: 120, bottom: 52, display: "flex", gap: 14, alignItems: "center" }}>
      {etapes.map((e, i) => (
        <React.Fragment key={e}>
          <div
            style={{
              fontFamily: FONT_TEXTE,
              fontWeight: 600,
              fontSize: 22,
              padding: "8px 18px",
              borderRadius: 999,
              background: i + 1 === actif ? C.accent : i + 1 < actif ? C.fondVert : "transparent",
              color: i + 1 === actif ? C.blanc : i + 1 < actif ? C.accentTexte : C.gris,
              border: `2px solid ${i + 1 <= actif ? C.accent : C.filet}`,
            }}
          >
            {i + 1}. {e}
          </div>
          {i < 2 ? <div style={{ width: 34, height: 2, background: C.filet }} /> : null}
        </React.Fragment>
      ))}
    </div>
  );
};
