import { Composition, Folder } from "remotion";
import { Demo, DUREE_TOTALE, SCENES } from "./Demo";
import { FPS, H, W } from "./theme";

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="EasyRapproDemo" component={Demo} durationInFrames={DUREE_TOTALE} fps={FPS} width={W} height={H} />
    <Folder name="Scenes">
      {SCENES.map((s) => (
        <Composition key={s.id} id={s.id} component={s.composant} durationInFrames={s.duree} fps={FPS} width={W} height={H} />
      ))}
    </Folder>
  </>
);
