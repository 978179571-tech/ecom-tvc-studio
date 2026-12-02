import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { Grain, alpha, softShadow, FONT } from './shotcraft/Polish';
import { KeyframeInputProps } from './types';

const BOX_3Q_ASPECT = 550 / 699;
const BOX_FRONT_ASPECT = 552 / 688;
const POUCH_ASPECT = 555 / 725;

/* ─────────────────────────────────────────────────────────────────────────────
 * DIRECTION A: Warm Editorial Paper (`dir_editorial`)
 * Asymmetric left-aligned magazine grid, floating warm linen plinth with
 * decoupled contact/ambient shadows, generous negative space, restrained rose-plum accent.
 * ───────────────────────────────────────────────────────────────────────────── */
const EditorialKeyframe: React.FC<{ p: KeyframeInputProps }> = ({ p }) => {
  const boxH = p.slotIndex === 0 ? 640 : 480;
  const boxW = Math.round(boxH * (p.slotIndex === 2 ? BOX_FRONT_ASPECT : BOX_3Q_ASPECT));
  const pouchH = p.slotIndex === 0 ? 430 : 330;
  const pouchW = Math.round(pouchH * POUCH_ASPECT);

  return (
    <AbsoluteFill
      style={{
        background: 'linear-gradient(180deg, #FAF5F1 0%, #F3EAE4 55%, #EADCD4 100%)',
        fontFamily: FONT.sans,
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background:
            'radial-gradient(ellipse 70% 48% at 78% 24%, rgba(255,253,249,0.95) 0%, rgba(232,141,103,0.15) 48%, transparent 78%)',
        }}
      />

      {/* Editorial Header */}
      <div style={{ position: 'absolute', left: 76, right: 76, top: 96 }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            paddingBottom: 18,
            borderBottom: '1.5px solid rgba(110,84,91,0.16)',
            fontSize: 23,
            fontWeight: 600,
            letterSpacing: '0.08em',
            color: 'rgba(169,29,77,0.72)',
          }}
        >
          <span>● {p.eyebrow}</span>
          <span style={{ fontFamily: FONT.mono, color: 'rgba(110,84,91,0.65)' }}>DIR-A · EDITORIAL</span>
        </div>

        <div
          style={{
            marginTop: 28,
            fontSize: p.slotIndex === 0 ? 90 : 80,
            fontWeight: 820,
            lineHeight: 1.06,
            letterSpacing: '-0.025em',
            color: '#261519',
          }}
        >
          {p.slotIndex === 2 ? p.brandName : p.productTitlePrefix}
          <span style={{ color: '#A91D4D', marginLeft: 8 }}>{p.productTitleAccent}</span>
        </div>
        <div
          style={{
            marginTop: 14,
            fontSize: 32,
            fontWeight: 480,
            color: 'rgba(110,84,91,0.74)',
          }}
        >
          {p.slotIndex === 0
            ? p.subtitle
            : p.slotIndex === 1
            ? '远红外温和贴敷 · 盒面核实三大适用范围'
            : `二类医疗器械注册证核验 · ${p.approvalNo}`}
        </div>
      </div>

      {/* Slot 0: Hero Plinth + Decoupled Contact Shadows */}
      {p.slotIndex === 0 && (
        <>
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              top: 410,
              height: 980,
              borderRadius: 44,
              background: 'linear-gradient(165deg, rgba(255,253,251,0.88) 0%, rgba(248,235,228,0.70) 100%)',
              border: '1.5px solid rgba(169,29,77,0.11)',
              boxShadow: softShadow(14, { color: '#381820', strength: 0.78 }),
              overflow: 'hidden',
            }}
          >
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
                background: 'radial-gradient(circle, rgba(232,141,103,0.24) 0%, transparent 70%)',
              }}
            />
            <div
              style={{
                position: 'absolute',
                left: 56,
                right: 56,
                bottom: 138,
                height: 1.5,
                background: 'linear-gradient(90deg, transparent 0%, rgba(110,84,91,0.18) 50%, transparent 100%)',
              }}
            />
            <div
              style={{
                position: 'absolute',
                left: '50%',
                bottom: 92,
                width: boxW + 170,
                height: 70,
                marginLeft: -(boxW + 170) / 2 + 18,
                borderRadius: '50%',
                background: 'rgba(56,24,32,0.20)',
                filter: 'blur(26px)',
              }}
            />
            <Img
              src={staticFile(p.box3qSrc)}
              style={{
                position: 'absolute',
                left: Math.round(928 / 2 - boxW * 0.66),
                bottom: 120,
                width: boxW,
                height: boxH,
                objectFit: 'contain',
              }}
            />
            <Img
              src={staticFile(p.pouchSrc)}
              style={{
                position: 'absolute',
                left: Math.round(928 / 2 + boxW * 0.04),
                bottom: 102,
                width: pouchW,
                height: pouchH,
                objectFit: 'contain',
                filter: 'drop-shadow(-14px 12px 20px rgba(56,24,32,0.18))',
              }}
            />
            <div
              style={{
                position: 'absolute',
                left: 48,
                bottom: 36,
                fontSize: 25,
                fontWeight: 600,
                color: 'rgba(110,84,91,0.75)',
              }}
            >
              外用 · {p.specText}
            </div>
          </div>
          {/* Editorial Subtitle Sample */}
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              bottom: 220,
              textAlign: 'center',
              fontSize: 56,
              fontWeight: 780,
              color: '#261519',
            }}
          >
            试试<span style={{ color: '#A91D4D' }}>黄金搭档</span>医用远红外贴
          </div>
        </>
      )}

      {/* Slot 1: Hero Parked Top + 3 Dealt Selling-Point Pills */}
      {p.slotIndex === 1 && (
        <>
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              top: 396,
              height: 610,
              borderRadius: 38,
              background: 'rgba(255,253,251,0.82)',
              border: '1.5px solid rgba(169,29,77,0.10)',
              boxShadow: softShadow(10, { color: '#381820', strength: 0.65 }),
              overflow: 'hidden',
            }}
          >
            {p.bgClipFrameSrc && (
              <Img
                src={staticFile(p.bgClipFrameSrc)}
                style={{
                  position: 'absolute',
                  inset: 0,
                  width: '100%',
                  height: '100%',
                  objectFit: 'cover',
                  opacity: 0.34,
                }}
              />
            )}
            <Img
              src={staticFile(p.box3qSrc)}
              style={{
                position: 'absolute',
                left: Math.round(928 / 2 - boxW * 0.65),
                bottom: 48,
                width: boxW,
                height: boxH,
                objectFit: 'contain',
              }}
            />
            <Img
              src={staticFile(p.pouchSrc)}
              style={{
                position: 'absolute',
                left: Math.round(928 / 2 + boxW * 0.06),
                bottom: 36,
                width: pouchW,
                height: pouchH,
                objectFit: 'contain',
                filter: 'drop-shadow(-10px 8px 16px rgba(56,24,32,0.18))',
              }}
            />
          </div>

          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              top: 1054,
              display: 'flex',
              flexDirection: 'column',
              gap: 22,
            }}
          >
            {p.pills.map((pill) => (
              <div
                key={pill.code}
                style={{
                  height: 124,
                  borderRadius: 28,
                  background: '#FFFDFB',
                  border: '1.5px solid rgba(169,29,77,0.11)',
                  boxShadow: softShadow(6, { color: '#381820', strength: 0.55 }),
                  padding: '0 36px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
                  <div
                    style={{
                      width: 50,
                      height: 50,
                      borderRadius: 16,
                      background: 'rgba(169,29,77,0.09)',
                      color: '#A91D4D',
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
                  <span style={{ fontSize: 41, fontWeight: 760, color: '#261519' }}>{pill.main}</span>
                </div>
                <span
                  style={{
                    fontSize: 24,
                    fontWeight: 500,
                    color: 'rgba(110,84,91,0.68)',
                    background: 'rgba(234,220,212,0.55)',
                    padding: '8px 18px',
                    borderRadius: 999,
                  }}
                >
                  {pill.tag}
                </span>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Slot 2: Optical Registration Callout + Warm Finale */}
      {p.slotIndex === 2 && (
        <>
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              top: 396,
              height: 820,
              borderRadius: 40,
              background: '#FFFDFB',
              border: '1.5px solid rgba(169,29,77,0.12)',
              boxShadow: softShadow(12, { color: '#381820', strength: 0.7 }),
              overflow: 'hidden',
            }}
          >
            <Img
              src={staticFile(p.boxFrontSrc)}
              style={{
                position: 'absolute',
                left: 72,
                top: 90,
                width: 430,
                height: Math.round(430 / BOX_FRONT_ASPECT),
                objectFit: 'contain',
              }}
            />
            {/* Optical Callout Card pointing cleanly to bottom-left Registration No */}
            <div
              style={{
                position: 'absolute',
                right: 48,
                top: 170,
                width: 368,
                padding: '34px 30px',
                borderRadius: 28,
                background: 'linear-gradient(180deg, #FAF3EE 0%, #F4E6DE 100%)',
                border: '2px solid rgba(169,29,77,0.28)',
                boxShadow: softShadow(10, { color: '#381820', strength: 0.6 }),
              }}
            >
              <div style={{ fontSize: 23, fontWeight: 700, color: '#A91D4D', letterSpacing: '0.06em' }}>
                国家二类器械核验
              </div>
              <div
                style={{
                  marginTop: 14,
                  fontFamily: FONT.mono,
                  fontSize: 31,
                  fontWeight: 800,
                  color: '#261519',
                  lineHeight: 1.25,
                }}
              >
                {p.approvalNo}
              </div>
              <div style={{ marginTop: 16, fontSize: 25, color: '#6E545B', lineHeight: 1.45 }}>
                外用 · I型远红外贴敷
                <br />
                规格：{p.specText}
              </div>
            </div>
            {/* Highlight bracket on bottom-left of box */}
            <div
              style={{
                position: 'absolute',
                left: 84,
                bottom: 192,
                width: 268,
                height: 44,
                borderRadius: 10,
                border: '2.5px solid #A91D4D',
                background: 'rgba(169,29,77,0.06)',
              }}
            />
          </div>

          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              bottom: 220,
              textAlign: 'center',
              fontSize: 54,
              fontWeight: 780,
              color: '#261519',
            }}
          >
            <span style={{ color: '#A91D4D' }}>二类医疗器械</span>认证 · 日常外用更放心
          </div>
        </>
      )}

      {/* Footer */}
      <div
        style={{
          position: 'absolute',
          left: 76,
          right: 76,
          bottom: 72,
          paddingTop: 18,
          borderTop: '1.5px solid rgba(110,84,91,0.16)',
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: 24,
          color: 'rgba(110,84,91,0.68)',
        }}
      >
        <span>外用 · 医疗器械注册证编号：{p.approvalNo}</span>
        <span>{p.specText}</span>
      </div>
      <Grain opacity={0.028} />
    </AbsoluteFill>
  );
};

/* ─────────────────────────────────────────────────────────────────────────────
 * DIRECTION B: Clinical Porcelain Swiss Grid (`dir_clinical_grid`)
 * Architectural 1px hairline Bento compartments, monospace technical indices,
 * top persistent regulatory status bar, crisp pill-bar captions, medical precision.
 * ───────────────────────────────────────────────────────────────────────────── */
const ClinicalGridKeyframe: React.FC<{ p: KeyframeInputProps }> = ({ p }) => {
  const boxH = p.slotIndex === 0 ? 590 : 460;
  const boxW = Math.round(boxH * BOX_FRONT_ASPECT);
  const pouchH = p.slotIndex === 0 ? 410 : 320;
  const pouchW = Math.round(pouchH * POUCH_ASPECT);

  return (
    <AbsoluteFill
      style={{
        background: '#F5F7FA',
        fontFamily: FONT.sans,
        overflow: 'hidden',
      }}
    >
      {/* Subtle architectural dot grid */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage: 'radial-gradient(circle, rgba(20,32,56,0.08) 1.5px, transparent 2px)',
          backgroundSize: '36px 36px',
        }}
      />

      {/* Outer Swiss Frame Container */}
      <div
        style={{
          position: 'absolute',
          left: 56,
          right: 56,
          top: 76,
          bottom: 76,
          background: '#FFFFFF',
          border: '2px solid #D8DFE9',
          borderRadius: 32,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          boxShadow: '0 18px 48px rgba(15,28,52,0.07)',
        }}
      >
        {/* Top Clinical Status Bar */}
        <div
          style={{
            height: 78,
            padding: '0 36px',
            borderBottom: '2px solid #D8DFE9',
            background: '#EEF2F7',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontFamily: FONT.mono,
            fontSize: 22,
            fontWeight: 700,
            color: '#2B3A55',
          }}
        >
          <span>CLASS II MEDICAL DEVICE · 外用</span>
          <span style={{ color: '#9E1B46' }}>{p.approvalNo}</span>
        </div>

        {/* Title Compartment */}
        <div style={{ padding: '36px 42px 30px', borderBottom: '2px solid #D8DFE9' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span
              style={{
                padding: '6px 16px',
                borderRadius: 8,
                background: '#9E1B46',
                color: '#FFFFFF',
                fontSize: 22,
                fontWeight: 700,
              }}
            >
              {p.brandName}
            </span>
            <span style={{ fontFamily: FONT.mono, fontSize: 22, color: '#64748B' }}>
              SPEC · {p.specText}
            </span>
          </div>
          <div
            style={{
              marginTop: 18,
              fontSize: 76,
              fontWeight: 820,
              color: '#0F172A',
              letterSpacing: '-0.025em',
              lineHeight: 1.08,
            }}
          >
            {p.productTitlePrefix}
            <span style={{ color: '#9E1B46' }}>{p.productTitleAccent}</span>
          </div>
          <div style={{ marginTop: 10, fontSize: 29, color: '#475569', fontWeight: 500 }}>
            {p.subtitle}
          </div>
        </div>

        {/* Main Bento Body */}
        {p.slotIndex === 0 && (
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
            <div style={{ flex: 1, position: 'relative', background: 'linear-gradient(180deg, #FFFFFF 0%, #F8F4F6 100%)' }}>
              {/* Crosshair calibration marks */}
              <div style={{ position: 'absolute', left: 32, top: 28, fontFamily: FONT.mono, fontSize: 20, color: '#94A3B8' }}>
                FIG.01 / PACKSHOT
              </div>
              <Img
                src={staticFile(p.boxFrontSrc)}
                style={{
                  position: 'absolute',
                  left: Math.round(968 / 2 - boxW * 0.65),
                  top: 96,
                  width: boxW,
                  height: boxH,
                  objectFit: 'contain',
                  filter: 'drop-shadow(0 18px 28px rgba(15,23,42,0.12))',
                }}
              />
              <Img
                src={staticFile(p.pouchSrc)}
                style={{
                  position: 'absolute',
                  left: Math.round(968 / 2 + boxW * 0.06),
                  top: 256,
                  width: pouchW,
                  height: pouchH,
                  objectFit: 'contain',
                  filter: 'drop-shadow(-10px 14px 22px rgba(15,23,42,0.14))',
                }}
              />
            </div>
            {/* Bottom 3-Column Spec Strip */}
            <div style={{ height: 210, borderTop: '2px solid #D8DFE9', display: 'flex' }}>
              {[
                ['型号分类', 'I型远红外贴'],
                ['包装规格', '2贴/袋×2袋'],
                ['使用属性', '医疗器械外用'],
              ].map(([k, v], idx) => (
                <div
                  key={k}
                  style={{
                    flex: 1,
                    padding: '34px 28px',
                    borderLeft: idx > 0 ? '2px solid #D8DFE9' : undefined,
                    background: '#FAFBFD',
                  }}
                >
                  <div style={{ fontSize: 22, color: '#64748B', fontWeight: 600 }}>{k}</div>
                  <div style={{ marginTop: 12, fontSize: 32, color: '#0F172A', fontWeight: 800 }}>{v}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {p.slotIndex === 1 && (
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
            {/* Upper 2-Column Split: Product Anchor Left + Scope Summary Right */}
            <div style={{ height: 540, display: 'flex', borderBottom: '2px solid #D8DFE9' }}>
              <div
                style={{
                  width: '48%',
                  borderRight: '2px solid #D8DFE9',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: '#FCF8FA',
                }}
              >
                <Img
                  src={staticFile(p.box3qSrc)}
                  style={{ width: Math.round(420 * BOX_3Q_ASPECT), height: 420, objectFit: 'contain' }}
                />
              </div>
              <div style={{ flex: 1, padding: '42px 34px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
                <div style={{ fontFamily: FONT.mono, fontSize: 21, color: '#9E1B46', fontWeight: 700 }}>
                  INDICATIONS · 适用范围
                </div>
                <div style={{ marginTop: 16, fontSize: 38, fontWeight: 800, color: '#0F172A', lineHeight: 1.3 }}>
                  温和远红外作用
                  <br />
                  日常规范暖护
                </div>
                <div style={{ marginTop: 18, fontSize: 25, color: '#475569', lineHeight: 1.5 }}>
                  严格依据盒面核准适用范围呈现，零夸大承诺
                </div>
              </div>
            </div>
            {/* Lower Structured Numbered Rows */}
            <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
              {p.pills.map((pill, idx) => (
                <div
                  key={pill.code}
                  style={{
                    flex: 1,
                    borderBottom: idx < 2 ? '2px solid #E2E8F0' : undefined,
                    padding: '0 40px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
                    <span style={{ fontFamily: FONT.mono, fontSize: 28, fontWeight: 800, color: '#9E1B46' }}>
                      [{pill.code}]
                    </span>
                    <span style={{ fontSize: 40, fontWeight: 780, color: '#0F172A' }}>{pill.main}</span>
                  </div>
                  <span
                    style={{
                      fontSize: 24,
                      fontWeight: 600,
                      color: '#334155',
                      background: '#EEF2F7',
                      padding: '8px 18px',
                      borderRadius: 10,
                    }}
                  >
                    {pill.tag}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {p.slotIndex === 2 && (
          <div style={{ flex: 1, padding: 40, display: 'flex', flexDirection: 'column', gap: 28 }}>
            <div
              style={{
                flex: 1,
                borderRadius: 24,
                border: '2px solid #D8DFE9',
                background: '#FAFBFD',
                position: 'relative',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0 44px',
              }}
            >
              <Img
                src={staticFile(p.boxFrontSrc)}
                style={{ width: boxW, height: boxH, objectFit: 'contain' }}
              />
              <div style={{ width: 410 }}>
                <div style={{ fontFamily: FONT.mono, fontSize: 22, color: '#64748B', fontWeight: 700 }}>
                  REGISTRATION VERIFIED
                </div>
                <div style={{ marginTop: 12, fontSize: 42, fontWeight: 820, color: '#9E1B46' }}>
                  二类医疗器械认证
                </div>
                <div
                  style={{
                    marginTop: 18,
                    padding: '20px 22px',
                    borderRadius: 14,
                    background: '#FFFFFF',
                    border: '2px solid #9E1B46',
                    fontFamily: FONT.mono,
                    fontSize: 29,
                    fontWeight: 800,
                    color: '#0F172A',
                  }}
                >
                  {p.approvalNo}
                </div>
                <div style={{ marginTop: 18, fontSize: 26, color: '#475569', lineHeight: 1.5 }}>
                  独立扁平袋装 · {p.specText}
                  <br />
                  居家、通勤、经期日常便捷外用
                </div>
              </div>
            </div>
            {/* High-Contrast Pill Subtitle Bar */}
            <div
              style={{
                height: 112,
                borderRadius: 56,
                background: '#0F172A',
                color: '#FFFFFF',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 46,
                fontWeight: 760,
              }}
            >
              黄金搭档出品 · <span style={{ color: '#FDA4AF', marginLeft: 8 }}>器械准字号更安心</span>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ─────────────────────────────────────────────────────────────────────────────
 * DIRECTION C: Warm Infrared Spotlight Theater (`dir_infrared_theater`)
 * Adapted from ShotCraft `spotlight-hero-card`: dramatic deep warm-espresso dark stage,
 * volumetric warm amber-rose spotlight cone, luminous far-infrared aura rings,
 * centered monumental symmetry + frosted glass floating cards.
 * ───────────────────────────────────────────────────────────────────────────── */
const InfraredTheaterKeyframe: React.FC<{ p: KeyframeInputProps }> = ({ p }) => {
  const boxH = p.slotIndex === 0 ? 640 : 490;
  const boxW = Math.round(boxH * (p.slotIndex === 2 ? BOX_FRONT_ASPECT : BOX_3Q_ASPECT));
  const pouchH = p.slotIndex === 0 ? 430 : 340;
  const pouchW = Math.round(pouchH * POUCH_ASPECT);

  return (
    <AbsoluteFill
      style={{
        background: 'linear-gradient(180deg, #180E12 0%, #241319 52%, #12090C 100%)',
        fontFamily: FONT.sans,
        overflow: 'hidden',
      }}
    >
      {/* Volumetric Spotlight Cone from Top-Right (ShotCraft `spotlight-hero-card`) */}
      <div
        style={{
          position: 'absolute',
          left: -120,
          right: -120,
          top: -180,
          height: 1450,
          background:
            'conic-gradient(from 198deg at 72% 0%, transparent 0deg, rgba(255,168,128,0.22) 18deg, rgba(255,224,198,0.30) 28deg, rgba(224,78,118,0.16) 40deg, transparent 58deg)',
          filter: 'blur(34px)',
        }}
      />

      {/* Concentric Far-Infrared Warm Aura Rings */}
      {[520, 720, 920].map((d, idx) => (
        <div
          key={d}
          style={{
            position: 'absolute',
            left: '50%',
            top: p.slotIndex === 1 ? 690 : 880,
            width: d,
            height: d,
            marginLeft: -d / 2,
            marginTop: -d / 2,
            borderRadius: '50%',
            border: `1.5px solid rgba(255,182,148,${(0.22 - idx * 0.06).toFixed(2)})`,
            background: idx === 0 ? 'radial-gradient(circle, rgba(238,108,118,0.26) 0%, transparent 70%)' : undefined,
          }}
        />
      ))}

      {/* Centered Monumental Header */}
      <div style={{ position: 'absolute', left: 72, right: 72, top: 108, textAlign: 'center' }}>
        <div
          style={{
            display: 'inline-block',
            padding: '8px 24px',
            borderRadius: 999,
            background: 'rgba(255,190,160,0.12)',
            border: '1px solid rgba(255,190,160,0.28)',
            fontSize: 23,
            fontWeight: 600,
            letterSpacing: '0.10em',
            color: '#FFC6AC',
          }}
        >
          {p.eyebrow}
        </div>
        <div
          style={{
            marginTop: 24,
            fontSize: 88,
            fontWeight: 820,
            color: '#FFF7F3',
            letterSpacing: '-0.02em',
            lineHeight: 1.08,
            textShadow: '0 8px 36px rgba(232,98,118,0.35)',
          }}
        >
          {p.productTitlePrefix}
          <span style={{ color: '#FFB08E', marginLeft: 6 }}>{p.productTitleAccent}</span>
        </div>
        <div style={{ marginTop: 14, fontSize: 32, color: 'rgba(255,228,216,0.72)' }}>{p.subtitle}</div>
      </div>

      {/* Slot 0: Dramatic Floating Packshot + Champagne Floor Pool */}
      {p.slotIndex === 0 && (
        <>
          {/* Warm Floor Light Pool */}
          <div
            style={{
              position: 'absolute',
              left: '50%',
              top: 1260,
              width: 680,
              height: 110,
              marginLeft: -340,
              borderRadius: '50%',
              background: 'radial-gradient(ellipse, rgba(255,184,142,0.42) 0%, rgba(212,68,102,0.14) 52%, transparent 78%)',
              filter: 'blur(16px)',
            }}
          />
          <Img
            src={staticFile(p.box3qSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 - boxW * 0.65),
              top: 560,
              width: boxW,
              height: boxH,
              objectFit: 'contain',
              filter: 'drop-shadow(0 28px 46px rgba(0,0,0,0.62))',
            }}
          />
          <Img
            src={staticFile(p.pouchSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 + boxW * 0.04),
              top: 790,
              width: pouchW,
              height: pouchH,
              objectFit: 'contain',
              filter: 'drop-shadow(-16px 24px 36px rgba(0,0,0,0.65))',
            }}
          />
          {/* Frosted Glass Subtitle Dock */}
          <div
            style={{
              position: 'absolute',
              left: 84,
              right: 84,
              bottom: 205,
              padding: '26px 36px',
              borderRadius: 30,
              background: 'rgba(38,20,26,0.74)',
              border: '1.5px solid rgba(255,194,166,0.26)',
              textAlign: 'center',
              fontSize: 52,
              fontWeight: 760,
              color: '#FFF7F3',
            }}
          >
            远红外<span style={{ color: '#FFB08E' }}>温和贴敷</span> · 暖宫更舒缓
          </div>
        </>
      )}

      {/* Slot 1: Luminous Product + Frosted Glass Benefit Cards */}
      {p.slotIndex === 1 && (
        <>
          <Img
            src={staticFile(p.box3qSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 - boxW * 0.65),
              top: 430,
              width: boxW,
              height: boxH,
              objectFit: 'contain',
              filter: 'drop-shadow(0 24px 40px rgba(0,0,0,0.58))',
            }}
          />
          <Img
            src={staticFile(p.pouchSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 + boxW * 0.05),
              top: 590,
              width: pouchW,
              height: pouchH,
              objectFit: 'contain',
              filter: 'drop-shadow(-14px 18px 32px rgba(0,0,0,0.62))',
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              top: 1030,
              display: 'flex',
              flexDirection: 'column',
              gap: 22,
            }}
          >
            {p.pills.map((pill) => (
              <div
                key={pill.code}
                style={{
                  height: 124,
                  borderRadius: 28,
                  background: 'linear-gradient(90deg, rgba(56,28,36,0.86) 0%, rgba(38,19,25,0.78) 100%)',
                  border: '1.5px solid rgba(255,186,152,0.24)',
                  padding: '0 36px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  boxShadow: '0 14px 32px rgba(0,0,0,0.36)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
                  <span
                    style={{
                      width: 48,
                      height: 48,
                      borderRadius: 24,
                      background: 'rgba(255,176,142,0.18)',
                      color: '#FFB08E',
                      fontFamily: FONT.mono,
                      fontSize: 22,
                      fontWeight: 700,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    {pill.code}
                  </span>
                  <span style={{ fontSize: 40, fontWeight: 760, color: '#FFF7F3' }}>{pill.main}</span>
                </div>
                <span style={{ fontSize: 24, color: '#FFC6AC', opacity: 0.85 }}>{pill.tag}</span>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Slot 2: Spotlight Finale Lockup + Glowing Certification Crest */}
      {p.slotIndex === 2 && (
        <>
          <Img
            src={staticFile(p.boxFrontSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 - boxW * 0.68),
              top: 470,
              width: boxW,
              height: boxH,
              objectFit: 'contain',
              filter: 'drop-shadow(0 26px 44px rgba(0,0,0,0.62))',
            }}
          />
          <Img
            src={staticFile(p.pouchSrc)}
            style={{
              position: 'absolute',
              left: Math.round(1080 / 2 + boxW * 0.06),
              top: 620,
              width: pouchW,
              height: pouchH,
              objectFit: 'contain',
              transform: 'rotate(4deg)',
              filter: 'drop-shadow(-14px 20px 34px rgba(0,0,0,0.65))',
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: 76,
              right: 76,
              bottom: 205,
              padding: '36px 40px',
              borderRadius: 32,
              background: 'linear-gradient(135deg, rgba(64,30,38,0.88) 0%, rgba(34,16,22,0.88) 100%)',
              border: '1.5px solid rgba(255,186,152,0.34)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <div>
              <div style={{ fontSize: 24, color: '#FFB08E', fontWeight: 700, letterSpacing: '0.08em' }}>
                二类医疗器械准字号核验
              </div>
              <div style={{ marginTop: 10, fontFamily: FONT.mono, fontSize: 38, fontWeight: 800, color: '#FFF7F3' }}>
                {p.approvalNo}
              </div>
              <div style={{ marginTop: 8, fontSize: 26, color: 'rgba(255,228,216,0.72)' }}>
                外用 · {p.specText} · 黄金搭档正品守护
              </div>
            </div>
            <div
              style={{
                padding: '16px 24px',
                borderRadius: 20,
                background: 'rgba(255,176,142,0.18)',
                border: '1px solid rgba(255,176,142,0.38)',
                color: '#FFD7C2',
                fontSize: 28,
                fontWeight: 800,
              }}
            >
              安心贴敷
            </div>
          </div>
        </>
      )}

      {/* Theater Footer */}
      <div
        style={{
          position: 'absolute',
          left: 76,
          right: 76,
          bottom: 72,
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: 23,
          color: 'rgba(255,218,202,0.52)',
        }}
      >
        <span>外用 · 医疗器械注册证编号：{p.approvalNo}</span>
        <span>DIR-C · INFRARED THEATER</span>
      </div>
      <Grain opacity={0.045} />
    </AbsoluteFill>
  );
};

export const DirectionKeyframe: React.FC<KeyframeInputProps> = (props) => {
  if (props.directionId === 'dir_clinical_grid') {
    return <ClinicalGridKeyframe p={props} />;
  }
  if (props.directionId === 'dir_infrared_theater') {
    return <InfraredTheaterKeyframe p={props} />;
  }
  return <EditorialKeyframe p={props} />;
};
