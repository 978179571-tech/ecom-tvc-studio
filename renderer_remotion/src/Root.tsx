import React from 'react';
import { Composition } from 'remotion';
import { DirectionKeyframe } from './DirectionKeyframe';
import { ProjectTimeline } from './ProjectTimeline';
import { KeyframeInputProps, TimelineInputProps } from './types';

const DEFAULT_KEYFRAME_PROPS: KeyframeInputProps = {
  directionId: 'dir_editorial',
  slotIndex: 0,
  brandName: '黄金搭档®',
  productTitlePrefix: '医用',
  productTitleAccent: '远红外贴',
  eyebrow: '黄金搭档® · 二类医疗器械 · 外用',
  subtitle: 'I型远红外温敷 · 经期与日常暖护',
  approvalNo: '吉械注准20252090078',
  specText: '2贴/袋×2袋/盒',
  pills: [
    { code: '01', main: '促进局部的血液循环', tag: 'I型适用范围' },
    { code: '02', main: '暖宫 · 产后子宫恢复', tag: '温和外用贴敷' },
    { code: '03', main: '缓解体质虚寒与受寒痛经', tag: '2贴/袋×2袋/盒' },
  ],
  captionSample: '试试黄金搭档医用远红外贴',
  box3qSrc: '_stage/box_3q.png',
  boxFrontSrc: '_stage/box_front.png',
  pouchSrc: '_stage/pouch_front.png',
};

const DEFAULT_TIMELINE_PROPS: TimelineInputProps = {
  directionId: 'dir_editorial',
  fps: 24,
  totalFrames: 240,
  plate: false,
  isPlaceholderPreview: false,
  brandName: '黄金搭档®',
  approvalNo: '吉械注准20252090078',
  specText: '2贴/袋×2袋/盒',
  scenes: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="DirectionKeyframe"
        component={DirectionKeyframe}
        durationInFrames={1}
        fps={24}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_KEYFRAME_PROPS}
      />
      <Composition
        id="ProjectTimeline"
        component={ProjectTimeline}
        durationInFrames={240}
        fps={24}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_TIMELINE_PROPS}
        calculateMetadata={({ props }) => ({
          durationInFrames: Math.max(1, props.totalFrames || 240),
          fps: props.fps || 24,
        })}
      />
    </>
  );
};
