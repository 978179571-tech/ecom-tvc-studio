import React from 'react';
import { Composition } from 'remotion';
import { S1_VARIANTS, S2_VARIANTS } from './brief';
import { S1ProductHero } from './scenes/S1ProductHero';
import { S2SceneToProduct } from './scenes/S2SceneToProduct';

const S1InitialComp: React.FC = () => <S1ProductHero params={S1_VARIANTS.v1} />;
const S1ModifiedComp: React.FC = () => <S1ProductHero params={S1_VARIANTS.v2} />;
const S2InitialComp: React.FC = () => <S2SceneToProduct params={S2_VARIANTS.v1} />;
const S2ModifiedComp: React.FC = () => <S2SceneToProduct params={S2_VARIANTS.v2} />;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="S1Initial"
        component={S1InitialComp}
        durationInFrames={156}
        fps={24}
        width={1080}
        height={1920}
      />
      <Composition
        id="S1Modified"
        component={S1ModifiedComp}
        durationInFrames={156}
        fps={24}
        width={1080}
        height={1920}
      />
      <Composition
        id="S2Initial"
        component={S2InitialComp}
        durationInFrames={156}
        fps={24}
        width={1080}
        height={1920}
      />
      <Composition
        id="S2Modified"
        component={S2ModifiedComp}
        durationInFrames={156}
        fps={24}
        width={1080}
        height={1920}
      />
    </>
  );
};
