export type DirectionId = 'dir_editorial' | 'dir_clinical_grid' | 'dir_infrared_theater';

export type RecipeId =
  | 'sc_spotlight_hero'
  | 'sc_contact_shadow_lift'
  | 'sc_blur_slide_title'
  | 'sc_hero_park_pill_deal'
  | 'sc_live_clip_stage'
  | 'sc_warm_light_leak_cut'
  | 'sc_quad_scene_grid'
  | 'sc_reg_magnifier_focus'
  | 'sc_family_lockup_outro';

export interface SellingPill {
  code: string;
  main: string;
  tag: string;
}

export interface KeyframeInputProps {
  directionId: DirectionId;
  slotIndex: 0 | 1 | 2; // 0=Hero Reveal, 1=Selling Points/Mechanism, 2=Reg Focus & Lockup
  brandName: string;
  productTitlePrefix: string;
  productTitleAccent: string;
  eyebrow: string;
  subtitle: string;
  approvalNo: string;
  specText: string;
  pills: SellingPill[];
  captionSample: string;
  // Staged relative paths inside public/
  box3qSrc: string;
  boxFrontSrc: string;
  pouchSrc: string;
  bgClipFrameSrc?: string;
}

export interface SubtitleCue {
  startFrame: number;
  endFrame: number;
  text: string;
  keywords?: string[];
  warnKeywords?: string[];
}

export interface TopScrimCard {
  eyebrow: string;
  title: string;
}

export interface SceneRenderSpec {
  sceneId: string;
  sceneIndex?: number;
  goal?: string;
  startFrame: number;
  endFrame: number;
  recipeId: RecipeId;
  sourceMode: 'clip' | 'remotion_motion' | 'clip_plus_motion' | 'placeholder';
  clipSrc?: string;
  bgImageSrc?: string;
  clipTrimStartFrames?: number;
  clipLoopFrames?: number;
  cropZoom?: number;
  cropPanX?: number;
  cropOrigin?: string;
  topScrimCard?: TopScrimCard;
  box3qSrc?: string;
  boxFrontSrc?: string;
  pouchSrc?: string;
  eyebrow?: string;
  headline?: string;
  headlineAccent?: string;
  subhead?: string;
  approvalNo?: string;
  specText?: string;
  pills?: SellingPill[];
  pillDealFrames?: number[];
  regCalloutFrame?: number;
  transitionIn?: 'none' | 'dissolve' | 'warm_leak';
  cues?: SubtitleCue[];
  emphasisFrames?: number[];
}

export interface TimelineInputProps {
  directionId: DirectionId;
  fps: number;
  totalFrames: number;
  plate?: boolean; // Clean plate for Jianying Pro export (strips dialogue subtitles)
  isPlaceholderPreview?: boolean;
  brandName: string;
  approvalNo: string;
  specText: string;
  scenes: SceneRenderSpec[];
}
