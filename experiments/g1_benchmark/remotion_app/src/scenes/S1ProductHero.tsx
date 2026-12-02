import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { S1Params, VERIFIED_COPY } from '../brief';
import { EASE, FONT, Grain, alpha, mix, ramp, softShadow } from '../shotcraft/Polish';

// Exact alpha-trimmed dimensions from local_assets/asset_manifest.json
const BOX_ASPECT = 550 / 699;   // 0.7868
const POUCH_ASPECT = 555 / 725; // 0.7655

const PALETTE = {
  bgTop: '#FAF5F1',
  bgMid: '#F3EAE4',
  bgBot: '#EADCD4',
  ink: '#261519',
  ink2: '#6E545B',
  ink3: '#947880',
  accent: '#A91D4D',
  warmGlow: '#E88D67',
  surface: '#FFFDFB',
  shadow: '#381820',
};

export const S1ProductHero: React.FC<{ params: S1Params }> = ({ params }) => {
  const frame = useCurrentFrame();

  // 1. ShotCraft `blur-slide` coupled single-curve reveal (opacity + translateY + blur)
  const pEyebrow = ramp(frame, 2, 14, EASE.out);
  const pH1a = ramp(frame, 6, 18, EASE.out);
  const pH1b = ramp(frame, 10, 20, EASE.out);
  const pH2 = ramp(frame, 16, 18, EASE.out);

  // 2. ShotCraft `element-body-moves (contact-shadow-lift)` hero stage
  const heroEase = params.useSoftCurve ? EASE.softOut : EASE.softOvershoot;
  const pHero = ramp(frame, params.heroEnterStart, params.heroEnterDur, heroEase);
  const pHeroOpacity = ramp(frame, params.heroEnterStart, Math.min(12, params.heroEnterDur * 0.6), EASE.out);

  // Subtle park shift as pills deal in (ShotCraft `doc-park-left-pill-deal` adapted vertically)
  const pPark = ramp(frame, params.pillStarts[0] - 8, 16, EASE.smooth);
  const breathe = frame > params.heroEnterStart + params.heroEnterDur
    ? Math.sin((frame - 30) / 22) * 3.0 * ramp(frame, 30, 18, EASE.smooth)
    : 0;

  // Lift factor [0 -> 1] proves tabletop separation via decoupled contact & ambient shadows
  const lift = Math.max(0, Math.min(1.15, pHero));
  const heroScale = mix(params.heroStartScale, 1.0, pHero) * mix(1.0, 0.985, pPark);
  const heroY = (1 - pHero) * params.heroRisePx - pPark * 10 + breathe;

  // Single clipped sheen sweep across hero plinth (ShotCraft Q4: once only, clipped inside border-radius)
  const pSheen = ramp(frame, params.heroEnterStart + 10, 26, EASE.swift);

  // Exact proportional dimensions (zero aspect distortion)
  const boxW = Math.round(params.boxHeight * BOX_ASPECT);
  const boxH = params.boxHeight;
  const pouchW = Math.round(params.pouchHeight * POUCH_ASPECT);
  const pouchH = params.pouchHeight;

  // Footer hairline & regulatory lockup
  const pFooter = ramp(frame, params.pillStarts[2] + 6, 18, EASE.out);

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, ${PALETTE.bgTop} 0%, ${PALETTE.bgMid} 54%, ${PALETTE.bgBot} 100%)`,
        fontFamily: FONT.sans,
        overflow: 'hidden',
      }}
    >
      {/* Warm upper-right infrared key light */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `radial-gradient(ellipse 68% 46% at 76% 26%, ${alpha('#FFFDF9', 0.92)} 0%, ${alpha(PALETTE.warmGlow, 0.14)} 46%, transparent 78%)`,
        }}
      />

      {/* Top Editorial Header (Safe zone left/right 76px) */}
      <div style={{ position: 'absolute', left: 76, right: 76, top: 108 }}>
        {/* Eyebrow */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            fontSize: params.eyebrowSize,
            fontWeight: 600,
            letterSpacing: '0.08em',
            color: alpha(PALETTE.accent, params.eyebrowAlpha),
            opacity: pEyebrow,
            transform: `translateY(${((1 - pEyebrow) * 14).toFixed(2)}px)`,
            filter: pEyebrow >= 0.999 ? undefined : `blur(${((1 - pEyebrow) * 6).toFixed(2)}px)`,
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 5,
              background: PALETTE.accent,
              opacity: params.eyebrowAlpha,
            }}
          />
          <span>{VERIFIED_COPY.brandEyebrow}</span>
        </div>

        {/* H1 Primary Title: blur-slide two semantic tokens */}
        <div
          style={{
            display: 'flex',
            alignItems: 'baseline',
            gap: 6,
            marginTop: 18,
            fontSize: params.h1Size,
            fontWeight: params.h1Weight,
            lineHeight: 1.08,
            letterSpacing: '-0.025em',
            color: PALETTE.ink,
          }}
        >
          <span
            style={{
              display: 'inline-block',
              opacity: pH1a,
              transform: `translateY(${((1 - pH1a) * 28).toFixed(2)}px)`,
              filter: pH1a >= 0.999 ? undefined : `blur(${((1 - pH1a) * 12).toFixed(2)}px)`,
            }}
          >
            医用
          </span>
          <span
            style={{
              display: 'inline-block',
              color: PALETTE.accent,
              opacity: pH1b,
              transform: `translateY(${((1 - pH1b) * 32).toFixed(2)}px)`,
              filter: pH1b >= 0.999 ? undefined : `blur(${((1 - pH1b) * 14).toFixed(2)}px)`,
            }}
          >
            远红外贴
          </span>
        </div>

        {/* H2 Secondary Subtitle */}
        <div
          style={{
            marginTop: 14,
            fontSize: params.h2Size,
            fontWeight: 450,
            color: alpha(PALETTE.ink2, params.h2Alpha),
            letterSpacing: '0.01em',
            opacity: pH2,
            transform: `translateY(${((1 - pH2) * 16).toFixed(2)}px)`,
            filter: pH2 >= 0.999 ? undefined : `blur(${((1 - pH2) * 7).toFixed(2)}px)`,
          }}
        >
          {VERIFIED_COPY.subtitle}
        </div>
      </div>

      {/* Center Hero Plinth + Decoupled Contact Shadows + Untouched Official Packshots */}
      <div
        style={{
          position: 'absolute',
          left: 76,
          right: 76,
          top: params.stageTop,
          height: params.stageHeight,
          borderRadius: 40,
          background: `linear-gradient(165deg, rgba(255,253,251,0.86) 0%, rgba(249,237,231,0.68) 100%)`,
          border: `1.5px solid ${alpha(PALETTE.accent, 0.10)}`,
          boxShadow: softShadow(12, { color: PALETTE.shadow, strength: 0.75 }),
          overflow: 'hidden',
        }}
      >
        {/* Warm infrared radial halo behind product */}
        <div
          style={{
            position: 'absolute',
            left: '50%',
            top: '48%',
            width: 620,
            height: 620,
            marginLeft: -310,
            marginTop: -310,
            borderRadius: '50%',
            background: `radial-gradient(circle, ${alpha(PALETTE.warmGlow, 0.22 * pHeroOpacity)} 0%, ${alpha(PALETTE.accent, 0.06 * pHeroOpacity)} 48%, transparent 72%)`,
          }}
        />

        {/* Single clipped sheen sweep on plinth (ShotCraft Q4) */}
        {pSheen > 0 && pSheen < 1 && (
          <div
            style={{
              position: 'absolute',
              top: -120,
              bottom: -120,
              width: 240,
              left: mix(-280, 1060, pSheen),
              transform: 'rotate(22deg)',
              background: 'linear-gradient(90deg, transparent 0%, rgba(255,250,245,0.52) 50%, transparent 100%)',
              pointerEvents: 'none',
            }}
          />
        )}

        {/* Tabletop Surface Horizon Line */}
        <div
          style={{
            position: 'absolute',
            left: 48,
            right: 48,
            bottom: 92,
            height: 1.5,
            background: `linear-gradient(90deg, transparent 0%, ${alpha(PALETTE.ink2, 0.16)} 50%, transparent 100%)`,
          }}
        />

        {/* Decoupled Ambient Shadow on Table (expands & shifts right-down as product lifts) */}
        <div
          style={{
            position: 'absolute',
            left: '50%',
            bottom: 48,
            width: boxW + 150,
            height: 66,
            marginLeft: -(boxW + 150) / 2 + 18 * lift,
            borderRadius: '50%',
            background: alpha(PALETTE.shadow, 0.10 + 0.11 * lift),
            filter: `blur(${(16 + 18 * lift).toFixed(1)}px)`,
            transform: `scale(${(0.94 + 0.10 * lift).toFixed(4)})`,
          }}
        />
        {/* Decoupled Tight Contact Shadow Core on Table */}
        <div
          style={{
            position: 'absolute',
            left: '50%',
            bottom: 62,
            width: boxW + 70,
            height: 30,
            marginLeft: -(boxW + 70) / 2 + 8 * lift,
            borderRadius: '50%',
            background: alpha(PALETTE.shadow, 0.28 - 0.10 * lift),
            filter: `blur(${(5 + 9 * lift).toFixed(1)}px)`,
          }}
        />

        {/* Product Group: Official 3/4 Box + Official Inner Pouch */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            opacity: pHeroOpacity,
            transform: `translateY(${heroY.toFixed(2)}px) scale(${heroScale.toFixed(4)})`,
            transformOrigin: '50% 62%',
          }}
        >
          {/* Outer Box (left-center hero) */}
          <Img
            src={staticFile('assets/box_3q.png')}
            style={{
              position: 'absolute',
              left: Math.round(928 / 2 - boxW * 0.66),
              bottom: 74,
              width: boxW,
              height: boxH,
              objectFit: 'contain',
            }}
          />
          {/* Inner Pouch (front-right staggered depth) */}
          <Img
            src={staticFile('assets/pouch_front.png')}
            style={{
              position: 'absolute',
              left: Math.round(928 / 2 + boxW * 0.04),
              bottom: 58,
              width: pouchW,
              height: pouchH,
              objectFit: 'contain',
              filter: `drop-shadow(-12px 10px 18px ${alpha(PALETTE.shadow, 0.18)})`,
            }}
          />
        </div>
      </div>

      {/* Selling-Point Pills (Emil Choreograph: static parent, non-uniform deal, never scale(0)) */}
      <div
        style={{
          position: 'absolute',
          left: 76,
          right: 76,
          top: params.pillsTop,
          display: 'flex',
          flexDirection: 'column',
          gap: 20,
        }}
      >
        {VERIFIED_COPY.pills.map((pill, idx) => {
          const st = params.pillStarts[idx];
          const pOp = ramp(frame, st, 8, EASE.out);
          const pMove = ramp(frame, st, 15, params.useSoftCurve ? EASE.emilOut : EASE.softOvershoot);
          return (
            <div
              key={pill.code}
              style={{
                height: 118,
                borderRadius: 26,
                background: PALETTE.surface,
                border: `1.5px solid ${alpha(PALETTE.accent, params.pillBorderAlpha)}`,
                boxShadow: softShadow(6, { color: PALETTE.shadow, strength: 0.55 }),
                padding: '0 34px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                opacity: pOp,
                transform: `translateY(${((1 - pMove) * 22).toFixed(2)}px) scale(${mix(0.95, 1.0, pMove).toFixed(4)})`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 15,
                    background: alpha(PALETTE.accent, 0.09),
                    color: PALETTE.accent,
                    fontFamily: FONT.mono,
                    fontSize: 22,
                    fontWeight: 700,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {pill.code}
                </div>
                <div
                  style={{
                    fontSize: 40,
                    fontWeight: 700,
                    color: PALETTE.ink,
                    letterSpacing: '-0.01em',
                  }}
                >
                  {pill.main}
                </div>
              </div>
              <div
                style={{
                  fontSize: 25,
                  fontWeight: 500,
                  color: alpha(PALETTE.ink2, params.pillTagAlpha),
                  background: alpha(PALETTE.bgBot, 0.55),
                  padding: '8px 18px',
                  borderRadius: 999,
                }}
              >
                {pill.tag}
              </div>
            </div>
          );
        })}
      </div>

      {/* Bottom Regulatory Lockup */}
      <div
        style={{
          position: 'absolute',
          left: 76,
          right: 76,
          bottom: 74,
          opacity: pFooter,
        }}
      >
        <div
          style={{
            height: 1.5,
            background: alpha(PALETTE.ink2, 0.16),
            transform: `scaleX(${pFooter.toFixed(4)})`,
            transformOrigin: '0% 50%',
            marginBottom: 18,
          }}
        />
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontSize: 24,
            fontWeight: 500,
            color: alpha(PALETTE.ink2, params.footerAlpha),
          }}
        >
          <span>{VERIFIED_COPY.regFooter}</span>
          <span>2贴/袋×2袋/盒</span>
        </div>
      </div>

      <Grain opacity={0.03} />
    </AbsoluteFill>
  );
};
