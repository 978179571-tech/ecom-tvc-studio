import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { S2Params, VERIFIED_COPY } from '../brief';
import { ClipCard } from '../shotcraft/ClipCard';
import { EASE, FONT, Grain, alpha, mix, ramp, softShadow } from '../shotcraft/Polish';

const BOX_FRONT_ASPECT = 552 / 688; // 0.8023
const POUCH_ASPECT = 555 / 725;     // 0.7655

const PALETTE = {
  bgTop: '#FAF4EF',
  bgMid: '#F2E7DF',
  bgBot: '#E6D6CC',
  ink: '#261519',
  ink2: '#6E545B',
  accent: '#A91D4D',
  warmGlow: '#EA8A61',
  shadow: '#381820',
};

export const S2SceneToProduct: React.FC<{ params: S2Params }> = ({ params }) => {
  const frame = useCurrentFrame();
  const cut = params.cutFrame;
  const leakIn = cut - 18;
  const leakOut = cut + 26;
  const inSceneB = frame >= cut;

  // ShotCraft `transition-hidden-cut` Style C (`LightLeakBurn.tsx`):
  // Quadratic ease-in climb -> cut at peak frame -> smooth ease-out warm decay
  const leakIntensity = frame <= cut
    ? ramp(frame, leakIn, cut - leakIn, (t) => t * t)
    : 1 - ramp(frame, cut, leakOut - cut, EASE.out);

  const sweep = ramp(frame, leakIn, leakOut - leakIn, (t) => 1 - Math.pow(1 - t, 1.25));
  const leakCx = mix(1280, -240, sweep);
  const leakCy = mix(-220, 1780, sweep);

  // Scene A subtle push-in & brightness wash before peak cut
  const sceneAZoom = 1 + 0.035 * ramp(frame, 0, cut, EASE.smooth);
  const pSceneACap = ramp(frame, 4, 12, EASE.out) * (1 - 0.85 * Math.pow(leakIntensity, 1.5));

  // Scene B product reveal settling out of warm afterglow
  const pHeroSettle = ramp(frame, cut, params.heroSettleDur, EASE.softOut);
  const heroScale = mix(params.heroStartScale, 1.0, pHeroSettle);
  const heroY = (1 - pHeroSettle) * 22;

  const copyStart = cut + params.copyStartOffset;
  const pEyebrow = ramp(frame, copyStart, 14, EASE.out);
  const pH1 = ramp(frame, copyStart + 3, 18, EASE.out);
  const pSpec = ramp(frame, copyStart + 8, 18, EASE.emilOut);
  const pFooter = ramp(frame, copyStart + 12, 16, EASE.out);

  const boxW = Math.round(params.boxHeight * BOX_FRONT_ASPECT);
  const boxH = params.boxHeight;
  const pouchW = Math.round(params.pouchHeight * POUCH_ASPECT);
  const pouchH = params.pouchHeight;

  const burnFilter = `brightness(${(1 + leakIntensity * 0.65).toFixed(3)}) contrast(${(1 - leakIntensity * 0.28).toFixed(3)})`;

  return (
    <AbsoluteFill style={{ fontFamily: FONT.sans, overflow: 'hidden', background: PALETTE.bgMid }}>
      {!inSceneB ? (
        /* ── SEGMENT A: Lifestyle Scene Footage Slot (Rhythm Draft) ── */
        <AbsoluteFill style={{ filter: burnFilter }}>
          <div
            style={{
              position: 'absolute',
              inset: 0,
              transform: `scale(${sceneAZoom.toFixed(4)})`,
              transformOrigin: '55% 42%',
            }}
          >
            <ClipCard
              src="assets/s2_scene_real.mp4"
              width={1080}
              height={1920}
              muted
              loopDurationInFrames={96}
              durationInFrames={cut + 4}
            />
          </div>

          {/* Subtle bottom gradient scrim for 56px single-line subtitle readability (ShotCraft Q11) */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: 460,
              background: 'linear-gradient(180deg, transparent 0%, rgba(32,18,20,0.52) 100%)',
            }}
          />

          {/* 56px Readable Narrative Caption */}
          <div
            style={{
              position: 'absolute',
              left: 64,
              right: 64,
              bottom: 210,
              textAlign: 'center',
              fontSize: 56,
              fontWeight: 750,
              color: '#FFFFFF',
              letterSpacing: '0.01em',
              textShadow: '0 4px 18px rgba(24,10,14,0.55)',
              opacity: pSceneACap,
              transform: `translateY(${((1 - ramp(frame, 4, 12, EASE.out)) * 16).toFixed(2)}px)`,
            }}
          >
            <span style={{ color: '#FFB8A8' }}>小腹受寒隐痛</span> · 经期暖护别忽视
          </div>
        </AbsoluteFill>
      ) : (
        /* ── SEGMENT B: Warm Tabletop Product Hero Lockup ── */
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, ${PALETTE.bgTop} 0%, ${PALETTE.bgMid} 56%, ${PALETTE.bgBot} 100%)`,
            filter: burnFilter,
          }}
        >
          {/* Persistent Draft Badge so S2 draft is never mistaken for verified real-footage pass */}
          <div
            style={{
              position: 'absolute',
              right: 64,
              top: 64,
              padding: '10px 20px',
              borderRadius: 999,
              background: alpha('#261519', 0.08),
              border: `1px solid ${alpha('#261519', 0.14)}`,
              fontSize: 22,
              fontWeight: 600,
              color: alpha(PALETTE.ink2, 0.75),
            }}
          >
            吉械注准20252090078 · 实景核验
          </div>

          {/* Top Product Title Hierarchy */}
          <div style={{ position: 'absolute', left: 76, right: 76, top: 146 }}>
            <div
              style={{
                fontSize: 25,
                fontWeight: 600,
                letterSpacing: '0.08em',
                color: alpha(PALETTE.accent, params.subMetaAlpha),
                opacity: pEyebrow,
                transform: `translateY(${((1 - pEyebrow) * 14).toFixed(2)}px)`,
              }}
            >
              {VERIFIED_COPY.brandEyebrow}
            </div>
            <div
              style={{
                marginTop: 16,
                fontSize: params.h1Size,
                fontWeight: params.h1Weight,
                lineHeight: 1.08,
                letterSpacing: '-0.025em',
                color: PALETTE.ink,
                opacity: pH1,
                transform: `translateY(${((1 - pH1) * 24).toFixed(2)}px)`,
                filter: pH1 >= 0.999 ? undefined : `blur(${((1 - pH1) * 10).toFixed(2)}px)`,
              }}
            >
              黄金搭档 <span style={{ color: PALETTE.accent }}>医用远红外贴</span>
            </div>
            <div
              style={{
                marginTop: 14,
                fontSize: params.subMetaSize,
                fontWeight: 450,
                color: alpha(PALETTE.ink2, params.subMetaAlpha),
                opacity: pH1,
              }}
            >
              暖宫 · 产后子宫恢复 · 缓解腹部受寒痛经
            </div>
          </div>

          {/* Warm Sunlit Product Stage */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: params.heroTop,
              height: boxH + 130,
              transform: `translateY(${heroY.toFixed(2)}px) scale(${heroScale.toFixed(4)})`,
              transformOrigin: '50% 55%',
            }}
          >
            {/* Warm halo */}
            <div
              style={{
                position: 'absolute',
                left: '50%',
                top: '46%',
                width: 680,
                height: 680,
                marginLeft: -340,
                marginTop: -340,
                borderRadius: '50%',
                background: `radial-gradient(circle, ${alpha(PALETTE.warmGlow, 0.24)} 0%, transparent 70%)`,
              }}
            />
            {/* Tabletop Ground Shadow */}
            <div
              style={{
                position: 'absolute',
                left: '50%',
                bottom: 24,
                width: boxW + pouchW * 0.55,
                height: 54,
                marginLeft: -(boxW + pouchW * 0.55) / 2,
                borderRadius: '50%',
                background: alpha(PALETTE.shadow, 0.22),
                filter: 'blur(20px)',
              }}
            />
            {/* Front Box + Angled Inner Pouch */}
            <Img
              src={staticFile('assets/box_front.png')}
              style={{
                position: 'absolute',
                left: Math.round(1080 / 2 - boxW * 0.68),
                bottom: 42,
                width: boxW,
                height: boxH,
                objectFit: 'contain',
              }}
            />
            <Img
              src={staticFile('assets/pouch_front.png')}
              style={{
                position: 'absolute',
                left: Math.round(1080 / 2 + boxW * 0.05),
                bottom: 26,
                width: pouchW,
                height: pouchH,
                objectFit: 'contain',
                transform: 'rotate(3.5deg)',
                filter: `drop-shadow(-14px 12px 20px ${alpha(PALETTE.shadow, 0.20)})`,
              }}
            />
          </div>

          {/* Bottom Spec Summary Card + Registration Lockup */}
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              bottom: 186,
              padding: '32px 38px',
              borderRadius: 28,
              background: '#FFFDFB',
              border: `1.5px solid ${alpha(PALETTE.accent, 0.12)}`,
              boxShadow: softShadow(8, { color: PALETTE.shadow, strength: 0.6 }),
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              opacity: pSpec,
              transform: `translateY(${((1 - pSpec) * 20).toFixed(2)}px) scale(${mix(0.96, 1.0, pSpec).toFixed(4)})`,
            }}
          >
            <div>
              <div style={{ fontSize: 38, fontWeight: 750, color: PALETTE.ink }}>
                促进局部血液循环 · 温和暖宫
              </div>
              <div
                style={{
                  marginTop: 8,
                  fontSize: 26,
                  fontWeight: 500,
                  color: alpha(PALETTE.ink2, params.subMetaAlpha),
                }}
              >
                {VERIFIED_COPY.s2SpecLine}
              </div>
            </div>
            <div
              style={{
                padding: '12px 22px',
                borderRadius: 18,
                background: alpha(PALETTE.accent, 0.10),
                color: PALETTE.accent,
                fontSize: 26,
                fontWeight: 700,
              }}
            >
              二类器械
            </div>
          </div>

          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              bottom: 84,
              display: 'flex',
              justifyContent: 'space-between',
              fontSize: 24,
              color: alpha(PALETTE.ink2, params.footerAlpha),
              opacity: pFooter,
            }}
          >
            <span>{VERIFIED_COPY.regFooter}</span>
            <span>正品包装实拍抠图</span>
          </div>
        </AbsoluteFill>
      )}

      {/* ── Three-Temperature Diagonal Warm Light-Leak Overlay (ShotCraft LightLeakBurn) ── */}
      {leakIntensity > 0.004 && (
        <AbsoluteFill style={{ pointerEvents: 'none', mixBlendMode: 'screen' }}>
          {[
            { d: 2200, c: '#C2314B', a: 0.55, o: 260 },
            { d: 1700, c: '#FF7A45', a: 0.72, o: 90 },
            { d: 1250, c: '#FFE6C7', a: 0.88, o: -60 },
          ].map((b, i) => (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: leakCx + b.o - b.d / 2,
                top: leakCy - b.o * 0.7 - (b.d * 1.35) / 2,
                width: b.d,
                height: b.d * 1.35,
                transform: 'rotate(-34deg)',
                background: `radial-gradient(ellipse at center, ${alpha(b.c, b.a * leakIntensity)} 0%, ${alpha(b.c, b.a * 0.35 * leakIntensity)} 42%, transparent 72%)`,
              }}
            />
          ))}
          {/* Peak warm veil */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: alpha('#FFF3E6', 0.46 * Math.pow(leakIntensity, 2.4)),
            }}
          />
        </AbsoluteFill>
      )}

      <Grain opacity={0.03} />
    </AbsoluteFill>
  );
};
