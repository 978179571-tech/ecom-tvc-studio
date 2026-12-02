import React from 'react';
import { AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame } from 'remotion';
import { ClipCard } from './shotcraft/ClipCard';
import { EASE, FONT, Grain, alpha, mix, ramp, softShadow } from './shotcraft/Polish';
import { DirectionId, SceneRenderSpec, SubtitleCue, TimelineInputProps } from './types';

const BOX_3Q_ASPECT = 550 / 699;
const BOX_FRONT_ASPECT = 552 / 688;
const POUCH_ASPECT = 555 / 725;

const THEME_BY_DIRECTION: Record<
  DirectionId,
  {
    dark: boolean;
    bg: string;
    ink: string;
    ink2: string;
    accent: string;
    cardBg: string;
    cardBorder: string;
    subBg: string;
  }
> = {
  dir_editorial: {
    dark: false,
    bg: 'linear-gradient(180deg, #FAF5F1 0%, #F3EAE4 55%, #EADCD4 100%)',
    ink: '#261519',
    ink2: '#6E545B',
    accent: '#A91D4D',
    cardBg: '#FFFDFB',
    cardBorder: 'rgba(169,29,77,0.14)',
    subBg: 'transparent',
  },
  dir_clinical_grid: {
    dark: false,
    bg: 'linear-gradient(180deg, #F7F9FC 0%, #EEF2F7 100%)',
    ink: '#0F172A',
    ink2: '#475569',
    accent: '#9E1B46',
    cardBg: '#FFFFFF',
    cardBorder: '#D8DFE9',
    subBg: 'rgba(15,23,42,0.86)',
  },
  dir_infrared_theater: {
    dark: true,
    bg: 'linear-gradient(180deg, #180E12 0%, #241319 52%, #12090C 100%)',
    ink: '#FFF7F3',
    ink2: '#E2C2B5',
    accent: '#FFB08E',
    cardBg: 'rgba(46,22,30,0.84)',
    cardBorder: 'rgba(255,186,152,0.28)',
    subBg: 'rgba(28,14,18,0.78)',
  },
};

const HighlightedText: React.FC<{
  text: string;
  keywords?: string[];
  warnKeywords?: string[];
  accentColor: string;
}> = ({ text, keywords = [], warnKeywords = [], accentColor }) => {
  const tokens: { str: string; kind: 'normal' | 'kw' | 'warn' }[] = [{ str: text, kind: 'normal' }];
  const applyTag = (word: string, kind: 'kw' | 'warn') => {
    if (!word) return;
    for (let i = 0; i < tokens.length; i++) {
      const tk = tokens[i];
      if (tk.kind !== 'normal' || !tk.str.includes(word)) continue;
      const parts = tk.str.split(word);
      const next: typeof tokens = [];
      parts.forEach((part, idx) => {
        if (part) next.push({ str: part, kind: 'normal' });
        if (idx < parts.length - 1) next.push({ str: word, kind });
      });
      tokens.splice(i, 1, ...next);
      break;
    }
  };
  warnKeywords.forEach((w) => applyTag(w, 'warn'));
  keywords.forEach((k) => applyTag(k, 'kw'));

  return (
    <>
      {tokens.map((tk, i) =>
        tk.kind === 'normal' ? (
          <span key={i}>{tk.str}</span>
        ) : (
          <span
            key={i}
            style={{
              color: tk.kind === 'warn' ? '#FF7A6B' : accentColor,
              fontSize: '1.08em',
              fontWeight: 850,
              margin: '0 2px',
            }}
          >
            {tk.str}
          </span>
        ),
      )}
    </>
  );
};

const SceneSubtitleLayer: React.FC<{
  cues: SubtitleCue[];
  localFrame: number;
  directionId: DirectionId;
}> = ({ cues, localFrame, directionId }) => {
  const active = cues.find((c) => localFrame >= c.startFrame && localFrame < c.endFrame);
  if (!active) return null;
  const p = ramp(localFrame, active.startFrame, 6, EASE.out);
  const pillStyle = directionId === 'dir_clinical_grid' || directionId === 'dir_infrared_theater';

  return (
    <div
      style={{
        position: 'absolute',
        left: 52,
        right: 52,
        bottom: 196,
        display: 'flex',
        justifyContent: 'center',
        opacity: p,
        transform: `translateY(${((1 - p) * 12).toFixed(1)}px)`,
        zIndex: 35,
      }}
    >
      <div
        style={{
          padding: pillStyle ? '16px 34px' : '4px 12px',
          borderRadius: pillStyle ? 999 : 0,
          background:
            directionId === 'dir_clinical_grid'
              ? 'rgba(15,23,42,0.88)'
              : directionId === 'dir_infrared_theater'
              ? 'rgba(32,16,22,0.82)'
              : 'transparent',
          border:
            directionId === 'dir_infrared_theater' ? '1.5px solid rgba(255,186,152,0.28)' : undefined,
          fontSize: 56,
          fontWeight: 800,
          color: '#FFFFFF',
          textAlign: 'center',
          lineHeight: 1.18,
          whiteSpace: 'nowrap',
          textShadow: pillStyle
            ? 'none'
            : '0 4px 16px rgba(20,10,14,0.82), 0 0 5px rgba(0,0,0,0.9)',
          WebkitTextStroke: pillStyle ? undefined : '2.2px rgba(24,12,16,0.82)',
          paintOrder: 'stroke fill',
        }}
      >
        <HighlightedText
          text={active.text}
          keywords={active.keywords}
          warnKeywords={active.warnKeywords}
          accentColor={directionId === 'dir_infrared_theater' ? '#FFB08E' : '#FFE066'}
        />
      </div>
    </div>
  );
};

const SingleSceneView: React.FC<{
  sc: SceneRenderSpec;
  directionId: DirectionId;
  plate: boolean;
  isPlaceholderPreview: boolean;
  brandName: string;
  approvalNo: string;
  specText: string;
}> = ({ sc, directionId, plate, isPlaceholderPreview, brandName, approvalNo, specText }) => {
  const localFrame = useCurrentFrame();
  const durFrames = Math.max(1, sc.endFrame - sc.startFrame);
  const theme = THEME_BY_DIRECTION[directionId] || THEME_BY_DIRECTION.dir_editorial;

  const pushZoom = (sc.cropZoom ?? 1.0) * (1 + 0.032 * ramp(localFrame, 0, durFrames, EASE.smooth));
  const panX = sc.cropPanX ?? 0;
  const origin = sc.cropOrigin || '50% 50%';

  // Transition in: never drop sequential scene opacity to 0 at frame 0 (prevents 1-frame blank flash on cut!)
  const dissolveVeilAlpha =
    sc.transitionIn === 'dissolve' ? 0.28 * (1 - ramp(localFrame, 0, 9, EASE.out)) : 0;
  const leakAlpha =
    sc.transitionIn === 'warm_leak' ? 1 - ramp(localFrame, 0, 16, EASE.out) : 0;

  const hasClip = Boolean(sc.clipSrc) && !isPlaceholderPreview;
  const hasBgImg = Boolean(sc.bgImageSrc) && !isPlaceholderPreview;
  const pCard = ramp(localFrame, 5, 16, EASE.emilOut);
  const progressRatio = Math.min(1, Math.max(0, localFrame / durFrames));

  return (
    <AbsoluteFill style={{ background: theme.bg, fontFamily: FONT.sans, overflow: 'hidden' }}>
      {/* 1. Background Video Clip, Derived Clean Background Image, or Unmistakable Placeholder Board */}
      {hasClip ? (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            transform: `translateX(${panX}px) scale(${pushZoom.toFixed(4)})`,
            transformOrigin: origin,
          }}
        >
          <ClipCard
            src={sc.clipSrc!}
            width={1080}
            height={1920}
            muted
            startFrom={sc.clipTrimStartFrames ?? 0}
            loopDurationInFrames={sc.clipLoopFrames}
            durationInFrames={durFrames}
          />
        </div>
      ) : hasBgImg ? (
        <Img
          src={staticFile(sc.bgImageSrc!)}
          style={{
            position: 'absolute',
            inset: 0,
            width: 1080,
            height: 1920,
            objectFit: 'cover',
            filter: 'blur(28px) saturate(1.06)',
            transform: `scale(${(1.12 + 0.03 * ramp(localFrame, 0, durFrames, EASE.smooth)).toFixed(4)})`,
            transformOrigin: '50% 50%',
          }}
        />
      ) : (
        /* Explicit Placeholder Rhythm Board (never disguises missing clips as final footage!) */
        <AbsoluteFill style={{ background: theme.bg }}>
          {/* Dashed editorial storyboard frame */}
          <div
            style={{
              position: 'absolute',
              left: 56,
              right: 56,
              top: 168,
              bottom: 340,
              borderRadius: 36,
              border: `2.5px dashed ${alpha(theme.accent, 0.36)}`,
              background: theme.dark ? 'rgba(255,255,255,0.03)' : 'rgba(255,255,255,0.52)',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '48px 56px',
            }}
          >
            <div
              style={{
                padding: '10px 26px',
                borderRadius: 999,
                background: alpha(theme.accent, 0.14),
                color: theme.accent,
                fontSize: 26,
                fontWeight: 800,
                letterSpacing: '0.04em',
              }}
            >
              占位节奏样片 · 第 {sc.sceneIndex ?? ''} 镜 ({sc.sceneId})
            </div>
            <div
              style={{
                marginTop: 26,
                fontSize: 38,
                fontWeight: 760,
                color: theme.ink,
                textAlign: 'center',
                lineHeight: 1.4,
              }}
            >
              {sc.goal || '分镜节奏与配音对位预览'}
            </div>
            {(sc.box3qSrc || sc.boxFrontSrc) && (
              <Img
                src={staticFile((sc.box3qSrc || sc.boxFrontSrc)!)}
                style={{
                  marginTop: 42,
                  width: 310,
                  height: Math.round(310 / BOX_3Q_ASPECT),
                  objectFit: 'contain',
                  opacity: 0.92,
                  filter: 'drop-shadow(0 18px 28px rgba(42,18,24,0.18))',
                }}
              />
            )}
            <div
              style={{
                marginTop: 34,
                fontSize: 24,
                color: theme.ink2,
                fontFamily: FONT.mono,
              }}
            >
              区间帧 [{sc.startFrame}, {sc.endFrame}) · {(durFrames / 24).toFixed(2)}s
            </div>
          </div>
          {/* Scene progress bar */}
          <div
            style={{
              position: 'absolute',
              left: 56,
              right: 56,
              top: 112,
              height: 8,
              borderRadius: 999,
              background: alpha(theme.accent, 0.15),
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${(progressRatio * 100).toFixed(1)}%`,
                height: '100%',
                background: theme.accent,
              }}
            />
          </div>
        </AbsoluteFill>
      )}

      {/* 2. Bottom Readability Scrim over Real Video/Image */}
      {(hasClip || hasBgImg) && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            bottom: 0,
            height: 500,
            background: 'linear-gradient(180deg, transparent 0%, rgba(22,12,16,0.58) 100%)',
            zIndex: 10,
          }}
        />
      )}

      {/* 3. s03 Rescue Overlay: Warm Cream Top Scrim + Material Spec Card (100% covers upper-rear blurred box) */}
      {sc.topScrimCard && !isPlaceholderPreview && (
        <>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: 0,
              height: 860,
              background: theme.dark
                ? 'linear-gradient(180deg, rgba(24,14,18,0.99) 0%, rgba(24,14,18,0.95) 66%, transparent 100%)'
                : 'linear-gradient(180deg, rgba(250,244,239,1.0) 0%, rgba(245,236,229,0.97) 66%, rgba(245,236,229,0.0) 100%)',
              zIndex: 14,
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: 64,
              right: 64,
              top: 112,
              padding: '32px 36px',
              borderRadius: 28,
              background: theme.cardBg,
              border: `1.5px solid ${theme.cardBorder}`,
              boxShadow: softShadow(10, { color: '#261218', strength: 0.48 }),
              opacity: pCard,
              transform: `translateY(${((1 - pCard) * 16).toFixed(1)}px)`,
              zIndex: 18,
            }}
          >
            <div style={{ fontSize: 23, fontWeight: 750, color: theme.accent, letterSpacing: '0.04em' }}>
              {sc.topScrimCard.eyebrow}
            </div>
            <div style={{ marginTop: 10, fontSize: 38, fontWeight: 820, color: theme.ink, lineHeight: 1.3 }}>
              {sc.topScrimCard.title}
            </div>
          </div>
        </>
      )}

      {/* 4. s05 Selling-Point Pills (`sc_hero_park_pill_deal` — Emil static parent, staggered children) */}
      {sc.recipeId === 'sc_hero_park_pill_deal' && sc.pills && sc.pills.length > 0 && !isPlaceholderPreview && (
        <div
          style={{
            position: 'absolute',
            left: 64,
            right: 64,
            top: 120,
            display: 'flex',
            flexDirection: 'column',
            gap: 16,
            zIndex: 20,
          }}
        >
          {sc.pills.map((pill, idx) => {
            const dealFrames = sc.pillDealFrames || [8, 17, 25];
            const st = dealFrames[idx] ?? 8 + idx * 9;
            const p = ramp(localFrame, st, 15, EASE.emilOut);
            return (
              <div
                key={pill.code}
                style={{
                  padding: '20px 28px',
                  borderRadius: 24,
                  background: theme.cardBg,
                  border: `1.5px solid ${theme.cardBorder}`,
                  boxShadow: softShadow(8, { color: '#241016', strength: 0.55 }),
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  opacity: p,
                  transform: `translateY(${((1 - p) * 18).toFixed(1)}px) scale(${mix(0.95, 1, p).toFixed(4)})`,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                  <span
                    style={{
                      fontFamily: FONT.mono,
                      fontSize: 22,
                      fontWeight: 800,
                      color: theme.accent,
                    }}
                  >
                    {pill.code}
                  </span>
                  <span style={{ fontSize: 33, fontWeight: 780, color: theme.ink }}>{pill.main}</span>
                </div>
                <span style={{ fontSize: 21, color: theme.ink2, fontWeight: 600 }}>{pill.tag}</span>
              </div>
            );
          })}
        </div>
      )}

      {/* 5. s07 Quad Scene Grid Center Divider Pill (`sc_quad_scene_grid` — sits on central grid seam, zero face overlap!) */}
      {sc.recipeId === 'sc_quad_scene_grid' && !isPlaceholderPreview && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: 924,
            display: 'flex',
            justifyContent: 'center',
            opacity: pCard,
            transform: `scale(${mix(0.95, 1, pCard).toFixed(4)})`,
            zIndex: 20,
          }}
        >
          <div
            style={{
              padding: '14px 32px',
              borderRadius: 999,
              background: 'rgba(255,253,251,0.95)',
              border: `1.5px solid ${theme.cardBorder}`,
              boxShadow: softShadow(8, { color: '#241016', strength: 0.48 }),
            }}
          >
            <span style={{ fontSize: 25, fontWeight: 800, color: theme.accent }}>
              受寒痛经 · 体质虚寒 · 产后恢复 · 温和外用
            </span>
          </div>
        </div>
      )}

      {/* 6. s08 Vector-Locked Registration Verification (`sc_reg_magnifier_focus`) */}
      {sc.recipeId === 'sc_reg_magnifier_focus' && sc.boxFrontSrc && !isPlaceholderPreview && (
        <AbsoluteFill style={{ zIndex: 20 }}>
          {/* Warm translucent editorial veil over clean sunlit wood-table background */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: theme.dark
                ? 'rgba(22,12,16,0.72)'
                : 'linear-gradient(180deg, rgba(250,244,239,0.76) 0%, rgba(244,233,225,0.68) 100%)',
            }}
          />
          {/* Top editorial eyebrow */}
          <div
            style={{
              position: 'absolute',
              left: 72,
              top: 128,
              opacity: pCard,
            }}
          >
            <div style={{ fontSize: 25, fontWeight: 760, color: theme.accent, letterSpacing: '0.06em' }}>
              {brandName} · 国家二类医疗器械备案可查
            </div>
            <div style={{ marginTop: 10, fontSize: 54, fontWeight: 820, color: theme.ink }}>
              认准器械注册证号
            </div>
          </div>

          {/* Crisp Official A-Version Front Packshot */}
          <div
            style={{
              position: 'absolute',
              left: 72,
              top: 390,
              width: 468,
              height: Math.round(468 / BOX_FRONT_ASPECT),
              transform: `scale(${mix(0.95, 1.0, pCard).toFixed(4)})`,
            }}
          >
            <Img
              src={staticFile(sc.boxFrontSrc)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'contain',
                filter: 'drop-shadow(0 24px 38px rgba(42,18,24,0.24))',
              }}
            />
            {/* Vector focus reticle directly over lower-left registration area on box */}
            <div
              style={{
                position: 'absolute',
                left: 18,
                bottom: 24,
                width: 214,
                height: 68,
                borderRadius: 12,
                border: `3px solid ${theme.accent}`,
                background: 'rgba(255,224,102,0.16)',
                boxShadow: '0 0 0 6px rgba(169,29,77,0.12)',
                opacity: ramp(localFrame, Math.max(6, (sc.regCalloutFrame ?? 10) - 4), 12, EASE.emilOut),
              }}
            />
          </div>

          {/* Connected Vector Callout Card */}
          <div
            style={{
              position: 'absolute',
              right: 60,
              top: 530,
              width: 454,
              padding: '36px 32px',
              borderRadius: 28,
              background: theme.cardBg,
              border: `2px solid ${theme.accent}`,
              boxShadow: softShadow(12, { color: '#281018', strength: 0.68 }),
              opacity: ramp(localFrame, Math.max(8, sc.regCalloutFrame ?? 10), 15, EASE.emilOut),
              transform: `translateY(${((1 - ramp(localFrame, Math.max(8, sc.regCalloutFrame ?? 10), 15, EASE.emilOut)) * 20).toFixed(1)}px)`,
            }}
          >
            <div style={{ fontSize: 23, fontWeight: 780, color: theme.accent }}>二类医疗器械注册证号</div>
            <div
              style={{
                marginTop: 14,
                fontFamily: FONT.mono,
                fontSize: 33,
                fontWeight: 850,
                color: theme.ink,
                letterSpacing: '-0.01em',
              }}
            >
              {approvalNo}
            </div>
            <div
              style={{
                marginTop: 16,
                paddingTop: 14,
                borderTop: `1px solid ${theme.cardBorder}`,
                fontSize: 25,
                color: theme.ink2,
                lineHeight: 1.5,
              }}
            >
              品牌：{brandName}（外用）
              <br />
              规格：{specText}
            </div>
          </div>
        </AbsoluteFill>
      )}

      {/* 7. Top Subtle Brand Title on Hero (s02) & Outro (s09) */}
      {(sc.recipeId === 'sc_family_lockup_outro' || sc.headline) && !isPlaceholderPreview && (
        <div
          style={{
            position: 'absolute',
            left: 68,
            right: 68,
            top: 104,
            padding: hasClip ? '24px 30px' : '0',
            borderRadius: 26,
            background: hasClip ? 'rgba(255,252,249,0.88)' : 'transparent',
            border: hasClip ? `1.5px solid ${theme.cardBorder}` : undefined,
            boxShadow: hasClip ? softShadow(8, { color: '#241016', strength: 0.35 }) : undefined,
            opacity: ramp(localFrame, 4, 14, EASE.emilOut),
            transform: `translateY(${((1 - ramp(localFrame, 4, 14, EASE.emilOut)) * 14).toFixed(1)}px)`,
            zIndex: 22,
          }}
        >
          {sc.eyebrow && (
            <div style={{ fontSize: 23, fontWeight: 760, color: theme.accent, letterSpacing: '0.05em' }}>
              {sc.eyebrow}
            </div>
          )}
          {sc.headline && (
            <div
              style={{
                marginTop: 8,
                fontSize: 56,
                fontWeight: 830,
                color: theme.ink,
                lineHeight: 1.15,
              }}
            >
              {sc.headline}
              {sc.headlineAccent && <span style={{ color: theme.accent }}>{sc.headlineAccent}</span>}
            </div>
          )}
        </div>
      )}

      {/* 8. Soft Dissolve Veil & Warm Light-Leak Cut Overlay */}
      {dissolveVeilAlpha > 0.01 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            background: theme.dark
              ? `rgba(24,14,18,${dissolveVeilAlpha.toFixed(3)})`
              : `rgba(250,244,239,${dissolveVeilAlpha.toFixed(3)})`,
            zIndex: 27,
          }}
        />
      )}
      {leakAlpha > 0.01 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            mixBlendMode: 'screen',
            background: `radial-gradient(ellipse at 75% 25%, ${alpha('#FFE3C2', 0.72 * leakAlpha)} 0%, ${alpha('#FF7A45', 0.38 * leakAlpha)} 45%, transparent 75%)`,
            zIndex: 28,
          }}
        />
      )}

      {/* 9. Dialogue Subtitles — Cleanly gated off when `plate: true` for Jianying Pro export! */}
      {!plate && sc.cues && sc.cues.length > 0 && (
        <SceneSubtitleLayer cues={sc.cues} localFrame={localFrame} directionId={directionId} />
      )}

      <Grain opacity={0.022} />
    </AbsoluteFill>
  );
};

export const ProjectTimeline: React.FC<TimelineInputProps> = (props) => {
  const plate = Boolean(props.plate);
  return (
    <AbsoluteFill style={{ background: '#F3EAE4' }}>
      {props.scenes.map((sc) => (
        <Sequence
          key={sc.sceneId}
          from={sc.startFrame}
          durationInFrames={Math.max(1, sc.endFrame - sc.startFrame)}
        >
          <SingleSceneView
            sc={sc}
            directionId={props.directionId}
            plate={plate}
            isPlaceholderPreview={Boolean(props.isPlaceholderPreview)}
            brandName={props.brandName}
            approvalNo={props.approvalNo}
            specText={props.specText}
          />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
