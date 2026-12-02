export type VariantId = 'v1' | 'v2';

export interface S1Params {
  variant: VariantId;
  // Typography hierarchy
  eyebrowSize: number;
  eyebrowAlpha: number;
  h1Size: number;
  h1Weight: number;
  h2Size: number;
  h2Alpha: number;
  // Hero packshot sizing & placement (aspect ratio strictly locked: box 550x699, pouch 555x725)
  boxHeight: number;
  pouchHeight: number;
  stageTop: number;
  stageHeight: number;
  // Product entrance softness
  heroEnterStart: number; // frames @ 24fps
  heroEnterDur: number;   // frames @ 24fps
  heroStartScale: number;
  heroRisePx: number;
  useSoftCurve: boolean;
  // Selling-point pills timing & secondary de-emphasis
  pillsTop: number;
  pillStarts: [number, number, number]; // non-uniform Emil stagger frames
  pillTagAlpha: number;
  pillBorderAlpha: number;
  footerAlpha: number;
}

export interface S2Params {
  variant: VariantId;
  cutFrame: number; // peak of warm light-leak transition
  // Scene B product reveal sizing & softness
  boxHeight: number;
  pouchHeight: number;
  heroTop: number;
  heroSettleDur: number;
  heroStartScale: number;
  // Copy timing & hierarchy
  h1Size: number;
  h1Weight: number;
  subMetaSize: number;
  subMetaAlpha: number;
  copyStartOffset: number; // frames after cutFrame
  footerAlpha: number;
}

// Verbatim printed text from Group A official packaging (产品 (8).png / 产品 (9).png / 产品 (1).png)
export const VERIFIED_COPY = {
  brandEyebrow: '黄金搭档® · 二类医疗器械 · 外用',
  productTitle: '医用远红外贴',
  subtitle: 'I型远红外温敷 · 经期与日常暖护',
  pills: [
    { code: '01', main: '促进局部的血液循环', tag: 'I型适用范围' },
    { code: '02', main: '暖宫 · 产后子宫恢复', tag: '温和外用贴敷' },
    { code: '03', main: '缓解体质虚寒与受寒痛经', tag: '2贴/袋×2袋/盒' },
  ],
  regFooter: '外用 · 医疗器械注册证编号：吉械注准20252090078',
  s2SceneCaption: '小腹受寒隐痛 · 经期暖护别忽视',
  s2SpecLine: '2贴/袋 × 2袋/盒 · I型促进局部血液循环',
};

export const S1_VARIANTS: Record<VariantId, S1Params> = {
  // Initial baseline (v1)
  v1: {
    variant: 'v1',
    eyebrowSize: 26,
    eyebrowAlpha: 0.88,
    h1Size: 78,
    h1Weight: 750,
    h2Size: 36,
    h2Alpha: 0.85,
    boxHeight: 530,
    pouchHeight: 356,
    stageTop: 438,
    stageHeight: 680,
    heroEnterStart: 8,
    heroEnterDur: 15,
    heroStartScale: 0.92,
    heroRisePx: 38,
    useSoftCurve: false,
    pillsTop: 1172,
    pillStarts: [58, 68, 76], // finishes ~90f -> ~66f (2.75s) full reading hold
    pillTagAlpha: 0.88,
    pillBorderAlpha: 0.16,
    footerAlpha: 0.82,
  },
  // Feedback-modified (v2):
  // 1) +15% larger product preserving aspect ratio, zero overlap with title/pills
  // 2) De-emphasize secondary text (eyebrow, h2, pill tags, footer) & elevate H1
  // 3) Softer product entrance (26f smooth deceleration, smaller rise, no bounce) + longer body dwell (pills deal earlier -> 3.50s hold)
  v2: {
    variant: 'v2',
    eyebrowSize: 23,
    eyebrowAlpha: 0.56,
    h1Size: 88,
    h1Weight: 820,
    h2Size: 31,
    h2Alpha: 0.58,
    boxHeight: 610,   // +15.1% proportional increase
    pouchHeight: 410, // +15.1% proportional increase
    stageTop: 406,
    stageHeight: 756,
    heroEnterStart: 6,
    heroEnterDur: 26, // softer 1.08s smooth settle
    heroStartScale: 0.955,
    heroRisePx: 20,
    useSoftCurve: true,
    pillsTop: 1212,   // shifted cleanly below enlarged hero stage, zero occlusion
    pillStarts: [42, 50, 56], // finishes ~70f -> 86f (3.58s) static reading hold!
    pillTagAlpha: 0.52,
    pillBorderAlpha: 0.09,
    footerAlpha: 0.54,
  },
};

export const S2_VARIANTS: Record<VariantId, S2Params> = {
  v1: {
    variant: 'v1',
    cutFrame: 66, // 2.75s
    boxHeight: 560,
    pouchHeight: 380,
    heroTop: 520,
    heroSettleDur: 16,
    heroStartScale: 1.05,
    h1Size: 78,
    h1Weight: 750,
    subMetaSize: 35,
    subMetaAlpha: 0.86,
    copyStartOffset: 14, // starts at 80f
    footerAlpha: 0.82,
  },
  v2: {
    variant: 'v2',
    cutFrame: 62, // 2.58s (gives Scene B longer body dwell while keeping 156f total)
    boxHeight: 644,   // +15.0% proportional increase
    pouchHeight: 437, // +15.0% proportional increase
    heroTop: 476,     // balanced clearance between top title & bottom spec card
    heroSettleDur: 28, // softer entrance settle out of warm light leak
    heroStartScale: 1.028,
    h1Size: 88,
    h1Weight: 820,
    subMetaSize: 30,
    subMetaAlpha: 0.56,
    copyStartOffset: 6, // starts at 68f -> +0.67s longer static dwell on product copy
    footerAlpha: 0.54,
  },
};
