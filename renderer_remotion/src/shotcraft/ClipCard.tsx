// Adapted from Vincentwei1021/video-shotcraft (commit 28c4648da7ad101cfdce7dd0576d646dca8dc439)
// Upstream file: assets/lib/ClipCard.tsx | License: Apache-2.0
// Modifications: Added rectangular width/height support for 9:16 portrait scene footage while retaining complementary loop logic.

import React from 'react';
import {
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const LoopLayer: React.FC<{
  src: string;
  width: number;
  height: number;
  muted: boolean;
  startFrom: number;
  fadeIn: number;
  fadeOut: number;
  step: number;
}> = ({ src, width, height, muted, startFrom, fadeIn, fadeOut, step }) => {
  const frame = useCurrentFrame();
  let envelope: number;
  if (frame <= fadeIn) {
    envelope = fadeIn === 0 ? 1 : interpolate(frame, [0, fadeIn], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  } else if (frame <= step) {
    envelope = 1;
  } else {
    envelope = interpolate(frame, [step, step + fadeOut], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  }
  const opacity = Math.max(0, Math.min(1, envelope));
  return (
    <OffthreadVideo
      src={staticFile(src)}
      muted={muted}
      volume={muted ? 0 : opacity}
      startFrom={startFrom}
      style={{
        position: 'absolute',
        inset: 0,
        width,
        height,
        objectFit: 'cover',
        opacity,
      }}
    />
  );
};

export const ClipCard: React.FC<{
  src: string;
  width?: number;
  height?: number;
  radius?: number;
  muted?: boolean;
  startFrom?: number;
  loopDurationInFrames?: number;
  loopCrossfadeInFrames?: number;
  durationInFrames?: number;
  style?: React.CSSProperties;
}> = ({
  src,
  width = 1080,
  height = 1920,
  radius = 0,
  muted = true,
  startFrom = 0,
  loopDurationInFrames,
  loopCrossfadeInFrames = 8,
  durationInFrames,
  style,
}) => {
  const { durationInFrames: compDuration } = useVideoConfig();
  const step = loopDurationInFrames
    ? loopDurationInFrames - startFrom - loopCrossfadeInFrames
    : 0;
  const span = durationInFrames ?? compDuration;

  let video: React.ReactNode;
  if (loopDurationInFrames && step >= loopCrossfadeInFrames) {
    const count = Math.max(1, Math.ceil(span / step) + 1);
    video = Array.from({ length: count }, (_, k) => (
      <Sequence key={k} from={k * step} layout="none">
        <LoopLayer
          src={src}
          width={width}
          height={height}
          muted={muted}
          startFrom={startFrom}
          fadeIn={k === 0 ? 0 : loopCrossfadeInFrames}
          fadeOut={loopCrossfadeInFrames}
          step={step}
        />
      </Sequence>
    ));
  } else {
    video = (
      <OffthreadVideo
        src={staticFile(src)}
        muted={muted}
        startFrom={startFrom}
        style={{ width, height, objectFit: 'cover', display: 'block' }}
      />
    );
  }

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        borderRadius: radius,
        overflow: 'hidden',
        ...style,
      }}
    >
      {video}
    </div>
  );
};
