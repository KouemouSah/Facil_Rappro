import { linearTiming, TransitionPresentation, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { CarteFin } from "./scenes/CarteFin";
import { Deposer, Valider, Verifier } from "./scenes/Etape";
import { IconStrike } from "./scenes/IconStrike";
import { Preuves } from "./scenes/Preuves";
import { ReelFeed } from "./scenes/ReelFeed";
import { TitleCard } from "./scenes/TitleCard";

const T = 15; // durée des transitions (images)

export const SCENES = [
  { id: "TitleCard", composant: TitleCard, duree: 120 },
  { id: "Deposer", composant: Deposer, duree: 210 },
  { id: "Verifier", composant: Verifier, duree: 390 },
  { id: "Valider", composant: Valider, duree: 270 },
  { id: "IconStrike", composant: IconStrike, duree: 200 },
  { id: "ReelFeed", composant: ReelFeed, duree: 170 },
  { id: "Preuves", composant: Preuves, duree: 110 },
  { id: "CarteFin", composant: CarteFin, duree: 150 },
] as const;

export const DUREE_TOTALE = SCENES.reduce((s, x) => s + x.duree, 0) - (SCENES.length - 1) * T;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const transitions: TransitionPresentation<any>[] = [
  fade(),
  slide({ direction: "from-right" }),
  slide({ direction: "from-right" }),
  wipe({ direction: "from-left" }),
  slide({ direction: "from-bottom" }),
  fade(),
  fade(),
];

export const Demo: React.FC = () => (
  <TransitionSeries>
    {SCENES.map((s, i) => {
      const Comp = s.composant;
      return [
        <TransitionSeries.Sequence key={s.id} name={s.id} durationInFrames={s.duree}>
          <Comp />
        </TransitionSeries.Sequence>,
        i < SCENES.length - 1 ? (
          <TransitionSeries.Transition key={`${s.id}-t`} presentation={transitions[i]} timing={linearTiming({ durationInFrames: T })} />
        ) : null,
      ];
    })}
  </TransitionSeries>
);
