import fs from 'node:fs';
import path from 'node:path';

const BOX_3Q_ASPECT = 550 / 699;
const BOX_FRONT_ASPECT = 552 / 688;
const POUCH_ASPECT = 555 / 725;

export const COPY = {
  brandEyebrow: '黄金搭档® · 二类医疗器械 · 外用',
  productTitleA: '医用',
  productTitleB: '远红外贴',
  subtitle: 'I型远红外温敷 · 经期与日常暖护',
  pills: [
    { code: '01', main: '促进局部的血液循环', tag: 'I型适用范围' },
    { code: '02', main: '暖宫 · 产后子宫恢复', tag: '温和外用贴敷' },
    { code: '03', main: '缓解体质虚寒与受寒痛经', tag: '2贴/袋×2袋/盒' },
  ],
  regFooter: '外用 · 医疗器械注册证编号：吉械注准20252090078',
  s2SceneCaptionA: '小腹受寒隐痛',
  s2SceneCaptionB: ' · 经期暖护别忽视',
  s2SpecLine: '2贴/袋 × 2袋/盒 · I型促进局部血液循环',
};

const S1_VARIANTS = {
  v1: {
    id: 's1_v1',
    eyebrowSize: 26,
    eyebrowAlpha: 0.88,
    h1Size: 78,
    h1Weight: 700,
    h2Size: 36,
    h2Alpha: 0.85,
    boxHeight: 530,
    pouchHeight: 356,
    stageTop: 438,
    stageHeight: 680,
    heroEnterStart: 0.33,
    heroEnterDur: 0.62,
    heroStartScale: 0.92,
    heroRisePx: 38,
    heroEase: 'back.out(1.28)',
    pillEase: 'back.out(1.22)',
    pillsTop: 1172,
    pillStarts: [2.42, 2.83, 3.17],
    pillTagAlpha: 0.88,
    pillBorderAlpha: 0.16,
    footerAlpha: 0.82,
  },
  v2: {
    id: 's1_v2',
    eyebrowSize: 23,
    eyebrowAlpha: 0.56,
    h1Size: 88,
    h1Weight: 800,
    h2Size: 31,
    h2Alpha: 0.58,
    boxHeight: 610,
    pouchHeight: 410,
    stageTop: 406,
    stageHeight: 756,
    heroEnterStart: 0.25,
    heroEnterDur: 1.08,
    heroStartScale: 0.955,
    heroRisePx: 20,
    heroEase: 'quint.out',
    pillEase: 'power3.out',
    pillsTop: 1212,
    pillStarts: [1.75, 2.08, 2.33],
    pillTagAlpha: 0.52,
    pillBorderAlpha: 0.09,
    footerAlpha: 0.54,
  },
};

const S2_VARIANTS = {
  v1: {
    id: 's2_v1',
    cutSec: 2.75,
    boxHeight: 560,
    pouchHeight: 380,
    heroTop: 520,
    heroSettleDur: 0.67,
    heroStartScale: 1.05,
    h1Size: 78,
    h1Weight: 700,
    subMetaSize: 35,
    subMetaAlpha: 0.86,
    copyStartOffset: 0.58,
    footerAlpha: 0.82,
  },
  v2: {
    id: 's2_v2',
    cutSec: 2.58,
    boxHeight: 644,
    pouchHeight: 437,
    heroTop: 476,
    heroSettleDur: 1.16,
    heroStartScale: 1.028,
    h1Size: 88,
    h1Weight: 800,
    subMetaSize: 30,
    subMetaAlpha: 0.56,
    copyStartOffset: 0.25,
    footerAlpha: 0.54,
  },
};

function renderS1Html(p) {
  const boxW = Math.round(p.boxHeight * BOX_3Q_ASPECT);
  const boxH = p.boxHeight;
  const pouchW = Math.round(p.pouchHeight * POUCH_ASPECT);
  const pouchH = p.pouchHeight;
  const boxLeft = Math.round(928 / 2 - boxW * 0.66);
  const pouchLeft = Math.round(928 / 2 + boxW * 0.04);
  const footerStart = +(p.pillStarts[2] + 0.25).toFixed(2);
  const parkStart = +(p.pillStarts[0] - 0.33).toFixed(2);

  return `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="assets/gsap.min.js"></script>
    <style>
      @font-face {
        font-family: 'EditorialSansSC';
        src: local('Microsoft YaHei UI'), local('Microsoft YaHei'), local('SimHei');
        font-weight: 400 500;
      }
      @font-face {
        font-family: 'EditorialSansSC';
        src: local('Microsoft YaHei UI Bold'), local('Microsoft YaHei Bold'), local('SimHei');
        font-weight: 600 900;
      }
      :root {
        --bg-top: #FAF5F1;
        --bg-mid: #F3EAE4;
        --bg-bot: #EADCD4;
        --ink: #261519;
        --ink2: #6E545B;
        --accent: #A91D4D;
        --surface: #FFFDFB;
      }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body {
        width: 1080px;
        height: 1920px;
        overflow: hidden;
        background: var(--bg-mid);
        font-family: 'EditorialSansSC', Inter, sans-serif;
      }
      #root {
        position: relative;
        width: 1080px;
        height: 1920px;
        overflow: hidden;
      }
      .bg-fill {
        position: absolute;
        inset: 0;
        background: linear-gradient(180deg, var(--bg-top) 0%, var(--bg-mid) 54%, var(--bg-bot) 100%);
      }
      .key-light {
        position: absolute;
        inset: 0;
        background: radial-gradient(ellipse 68% 46% at 76% 26%, rgba(255,253,249,0.92) 0%, rgba(232,141,103,0.14) 46%, transparent 78%);
      }
      .pill-card {
        height: 118px;
        border-radius: 26px;
        background: var(--surface);
        border: 1.5px solid rgba(169, 29, 77, ${p.pillBorderAlpha});
        box-shadow: 0 2px 5px rgba(56,24,32,0.06), 0 10px 24px -4px rgba(56,24,32,0.09);
        padding: 0 34px;
        display: flex;
        align-items: center;
        justify-content: space-between;
      }
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="6.5"
      data-fps="24"
      data-width="1080"
      data-height="1920"
    >
      <div class="bg-fill" data-layout-ignore></div>
      <div class="key-light" data-layout-ignore></div>

      <!-- Header Clip -->
      <div id="header-clip" class="clip" data-start="0" data-duration="6.5" data-track-index="0" style="position:absolute;left:76px;right:76px;top:108px;">
        <div id="eyebrow-inner" style="display:flex;align-items:center;gap:14px;font-size:${p.eyebrowSize}px;font-weight:600;letter-spacing:0.08em;color:rgba(169,29,77,${p.eyebrowAlpha});">
          <span style="width:10px;height:10px;border-radius:5px;background:#A91D4D;opacity:${p.eyebrowAlpha};" data-layout-ignore></span>
          <span>${COPY.brandEyebrow}</span>
        </div>
        <div style="display:flex;align-items:baseline;gap:6px;margin-top:18px;font-size:${p.h1Size}px;font-weight:${p.h1Weight};line-height:1.08;letter-spacing:-0.025em;color:#261519;">
          <span id="h1-a" style="display:inline-block;">${COPY.productTitleA}</span>
          <span id="h1-b" style="display:inline-block;color:#A91D4D;">${COPY.productTitleB}</span>
        </div>
        <div id="h2-inner" style="margin-top:14px;font-size:${p.h2Size}px;font-weight:500;color:rgba(110,84,91,${p.h2Alpha});letter-spacing:0.01em;">
          ${COPY.subtitle}
        </div>
      </div>

      <!-- Hero Plinth + Untouched Official Packshots -->
      <div id="hero-clip" class="clip" data-start="0" data-duration="6.5" data-track-index="1" style="position:absolute;left:76px;right:76px;top:${p.stageTop}px;height:${p.stageHeight}px;">
        <div id="hero-plinth" style="position:relative;width:100%;height:100%;border-radius:40px;background:linear-gradient(165deg, rgba(255,253,251,0.86) 0%, rgba(249,237,231,0.68) 100%);border:1.5px solid rgba(169,29,77,0.10);box-shadow:0 3px 8px rgba(56,24,32,0.07), 0 16px 34px -6px rgba(56,24,32,0.12);overflow:hidden;" data-layout-allow-overflow>
          <div id="hero-halo" data-layout-ignore style="position:absolute;left:50%;top:48%;width:620px;height:620px;margin-left:-310px;margin-top:-310px;border-radius:50%;background:radial-gradient(circle, rgba(232,141,103,0.22) 0%, rgba(169,29,77,0.06) 48%, transparent 72%);"></div>
          <div id="hero-sheen" data-layout-ignore style="position:absolute;top:-120px;bottom:-120px;width:240px;left:0px;background:linear-gradient(90deg, transparent 0%, rgba(255,250,245,0.52) 50%, transparent 100%);pointer-events:none;"></div>
          <div data-layout-ignore style="position:absolute;left:48px;right:48px;bottom:92px;height:1.5px;background:linear-gradient(90deg, transparent 0%, rgba(110,84,91,0.16) 50%, transparent 100%);"></div>

          <!-- Decoupled Ambient & Contact Shadows -->
          <div id="shadow-ambient" data-layout-ignore style="position:absolute;left:50%;bottom:48px;width:${boxW + 150}px;height:66px;margin-left:${-(boxW + 150) / 2}px;border-radius:50%;background:rgba(56,24,32,0.18);filter:blur(26px);"></div>
          <div id="shadow-contact" data-layout-ignore style="position:absolute;left:50%;bottom:62px;width:${boxW + 70}px;height:30px;margin-left:${-(boxW + 70) / 2}px;border-radius:50%;background:rgba(56,24,32,0.20);filter:blur(10px);"></div>

          <!-- Product Group -->
          <div id="hero-packshots" style="position:absolute;inset:0;transform-origin:50% 62%;">
            <img src="assets/box_3q.png" alt="黄金搭档医用远红外贴外盒" style="position:absolute;left:${boxLeft}px;bottom:74px;width:${boxW}px;height:${boxH}px;object-fit:contain;" />
            <img src="assets/pouch_front.png" alt="黄金搭档医用远红外贴内袋" style="position:absolute;left:${pouchLeft}px;bottom:58px;width:${pouchW}px;height:${pouchH}px;object-fit:contain;filter:drop-shadow(-12px 10px 18px rgba(56,24,32,0.18));" data-layout-allow-overlap />
          </div>
        </div>
      </div>

      <!-- Selling-Point Pills (Static outer positioning, each pill animated via inner card) -->
      <div id="pills-clip" class="clip" data-start="0" data-duration="6.5" data-track-index="2" style="position:absolute;left:76px;right:76px;top:${p.pillsTop}px;display:flex;flex-direction:column;gap:20px;">
        ${COPY.pills.map((pill, idx) => `
        <div id="pill-${idx}" class="pill-card">
          <div style="display:flex;align-items:center;gap:22px;">
            <div style="width:48px;height:48px;border-radius:15px;background:rgba(169,29,77,0.09);color:#A91D4D;font-family:'JetBrains Mono',monospace;font-size:22px;font-weight:700;display:flex;align-items:center;justify-content:center;">${pill.code}</div>
            <div style="font-size:40px;font-weight:700;color:#261519;letter-spacing:-0.01em;">${pill.main}</div>
          </div>
          <div style="font-size:25px;font-weight:500;color:rgba(110,84,91,${p.pillTagAlpha});background:rgba(234,220,212,0.55);padding:8px 18px;border-radius:999px;">${pill.tag}</div>
        </div>`).join('')}
      </div>

      <!-- Bottom Regulatory Lockup -->
      <div id="footer-clip" class="clip" data-start="0" data-duration="6.5" data-track-index="3" style="position:absolute;left:76px;right:76px;bottom:74px;" data-layout-allow-caption-zone>
        <div id="footer-inner">
          <div id="footer-line" data-layout-ignore style="height:1.5px;background:rgba(110,84,91,0.16);transform-origin:0% 50%;margin-bottom:18px;"></div>
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:24px;font-weight:500;color:rgba(110,84,91,${p.footerAlpha});">
            <span>${COPY.regFooter}</span>
            <span>2贴/袋×2袋/盒</span>
          </div>
        </div>
      </div>
    </div>

    <script>
      const tl = gsap.timeline({ paused: true });

      // 1. Coupled blur-slide title hierarchy
      tl.fromTo("#eyebrow-inner", { opacity: 0, y: 14, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.58, ease: "power3.out" }, 0.08);
      tl.fromTo("#h1-a", { opacity: 0, y: 28, filter: "blur(12px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.75, ease: "power3.out" }, 0.25);
      tl.fromTo("#h1-b", { opacity: 0, y: 32, filter: "blur(14px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.83, ease: "power3.out" }, 0.42);
      tl.fromTo("#h2-inner", { opacity: 0, y: 16, filter: "blur(7px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.75, ease: "power3.out" }, 0.67);

      // 2. Hero packshot lift & decoupled tabletop shadow separation
      tl.fromTo("#hero-packshots",
        { opacity: 0, y: ${p.heroRisePx}, scale: ${p.heroStartScale} },
        { opacity: 1, y: 0, scale: 1, duration: ${p.heroEnterDur}, ease: "${p.heroEase}" },
        ${p.heroEnterStart}
      );
      tl.to("#hero-packshots",
        { y: -10, scale: 0.985, duration: 0.67, ease: "power2.inOut" },
        ${parkStart}
      );
      tl.fromTo("#shadow-ambient",
        { opacity: 0.45, x: 0, scale: 0.92 },
        { opacity: 1, x: 18, scale: 1.04, duration: ${p.heroEnterDur}, ease: "power2.out" },
        ${p.heroEnterStart}
      );
      tl.fromTo("#shadow-contact",
        { opacity: 0.95, x: 0 },
        { opacity: 0.68, x: 8, duration: ${p.heroEnterDur}, ease: "power2.out" },
        ${p.heroEnterStart}
      );

      // Single clipped sheen sweep
      tl.fromTo("#hero-sheen",
        { x: -320, rotation: 22, opacity: 0 },
        { x: 1120, rotation: 22, opacity: 1, duration: 1.08, ease: "power2.inOut" },
        ${+(p.heroEnterStart + 0.42).toFixed(2)}
      );

      // 3. Non-uniform Emil stagger selling-point pills (never scale(0))
      tl.fromTo("#pill-0", { opacity: 0, y: 22, scale: 0.95 }, { opacity: 1, y: 0, scale: 1, duration: 0.62, ease: "${p.pillEase}" }, ${p.pillStarts[0]});
      tl.fromTo("#pill-1", { opacity: 0, y: 22, scale: 0.95 }, { opacity: 1, y: 0, scale: 1, duration: 0.62, ease: "${p.pillEase}" }, ${p.pillStarts[1]});
      tl.fromTo("#pill-2", { opacity: 0, y: 22, scale: 0.95 }, { opacity: 1, y: 0, scale: 1, duration: 0.62, ease: "${p.pillEase}" }, ${p.pillStarts[2]});

      // 4. Regulatory footer lockup + calm hold until 6.50s
      tl.fromTo("#footer-inner", { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.72, ease: "power2.out" }, ${footerStart});
      tl.fromTo("#footer-line", { scaleX: 0 }, { scaleX: 1, duration: 0.72, ease: "power3.out" }, ${footerStart});

      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
`;
}

function renderS2Html(p) {
  const boxW = Math.round(p.boxHeight * BOX_FRONT_ASPECT);
  const boxH = p.boxHeight;
  const pouchW = Math.round(p.pouchHeight * POUCH_ASPECT);
  const pouchH = p.pouchHeight;
  const boxLeft = Math.round(1080 / 2 - boxW * 0.68);
  const pouchLeft = Math.round(1080 / 2 + boxW * 0.05);

  const cut = p.cutSec;
  const leakIn = +(cut - 0.75).toFixed(2);
  const leakOut = +(cut + 1.08).toFixed(2);
  const sceneBDur = +(6.5 - cut).toFixed(2);
  const copyStart = +(cut + p.copyStartOffset).toFixed(2);

  return `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="assets/gsap.min.js"></script>
    <style>
      @font-face {
        font-family: 'EditorialSansSC';
        src: local('Microsoft YaHei UI'), local('Microsoft YaHei'), local('SimHei');
        font-weight: 400 500;
      }
      @font-face {
        font-family: 'EditorialSansSC';
        src: local('Microsoft YaHei UI Bold'), local('Microsoft YaHei Bold'), local('SimHei');
        font-weight: 600 900;
      }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body {
        width: 1080px;
        height: 1920px;
        overflow: hidden;
        background: #F2E7DF;
        font-family: 'EditorialSansSC', Inter, sans-serif;
      }
      #root {
        position: relative;
        width: 1080px;
        height: 1920px;
        overflow: hidden;
      }
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="6.5"
      data-fps="24"
      data-width="1080"
      data-height="1920"
    >
      <!-- SEGMENT A: Timed <video> inside untimed camera wrapper (HyperFrames contract compliant) -->
      <div id="scene-a-stage" style="position:absolute;inset:0;overflow:hidden;z-index:1;">
        <video
          id="scene-a-video"
          class="clip"
          data-start="0"
          data-duration="${cut}"
          data-track-index="0"
          src="assets/s2_scene_draft.mp4"
          muted
          playsinline
          style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover;"
        ></video>
      </div>

      <!-- Scene A Scrim & 56px Readable Caption -->
      <div id="scene-a-caption-clip" class="clip" data-start="0" data-duration="${cut}" data-track-index="1" style="position:absolute;inset:0;z-index:2;pointer-events:none;" data-layout-allow-caption-zone>
        <div data-layout-ignore style="position:absolute;left:0;right:0;bottom:0;height:460px;background:linear-gradient(180deg, transparent 0%, rgba(32,18,20,0.52) 100%);"></div>
        <div id="scene-a-cap" style="position:absolute;left:64px;right:64px;bottom:210px;text-align:center;font-size:56px;font-weight:700;color:#FFFFFF;letter-spacing:0.01em;text-shadow:0 4px 18px rgba(24,10,14,0.55);">
          <span style="color:#FFB8A8;">${COPY.s2SceneCaptionA}</span><span>${COPY.s2SceneCaptionB}</span>
        </div>
      </div>

      <!-- SEGMENT B: Warm Tabletop Product Hero Lockup -->
      <div id="scene-b-clip" class="clip" data-start="${cut}" data-duration="${sceneBDur}" data-track-index="0" style="position:absolute;inset:0;z-index:3;background:linear-gradient(180deg, #FAF4EF 0%, #F2E7DF 56%, #E6D6CC 100%);" data-layout-allow-caption-zone>
        <!-- Persistent Rhythm Draft Indicator -->
        <div style="position:absolute;right:64px;top:64px;padding:10px 20px;border-radius:999px;background:rgba(38,21,25,0.08);border:1px solid rgba(38,21,25,0.14);font-size:22px;font-weight:600;color:rgba(110,84,91,0.75);">
          S2 节奏草稿 · 待实景回填
        </div>

        <!-- Top Product Title Hierarchy -->
        <div style="position:absolute;left:76px;right:76px;top:146px;">
          <div id="sb-eyebrow" style="font-size:25px;font-weight:600;letter-spacing:0.08em;color:rgba(169,29,77,${p.subMetaAlpha});">
            ${COPY.brandEyebrow}
          </div>
          <div id="sb-h1" style="margin-top:16px;font-size:${p.h1Size}px;font-weight:${p.h1Weight};line-height:1.08;letter-spacing:-0.025em;color:#261519;">
            黄金搭档 <span style="color:#A91D4D;">医用远红外贴</span>
          </div>
          <div id="sb-sub" style="margin-top:14px;font-size:${p.subMetaSize}px;font-weight:500;color:rgba(110,84,91,${p.subMetaAlpha});">
            暖宫 · 产后子宫恢复 · 缓解腹部受寒痛经
          </div>
        </div>

        <!-- Warm Sunlit Product Stage -->
        <div id="sb-hero" style="position:absolute;left:0;right:0;top:${p.heroTop}px;height:${boxH + 130}px;transform-origin:50% 55%;">
          <div data-layout-ignore style="position:absolute;left:50%;top:46%;width:680px;height:680px;margin-left:-340px;margin-top:-340px;border-radius:50%;background:radial-gradient(circle, rgba(234,138,97,0.24) 0%, transparent 70%);"></div>
          <div data-layout-ignore style="position:absolute;left:50%;bottom:24px;width:${Math.round(boxW + pouchW * 0.55)}px;height:54px;margin-left:${-Math.round((boxW + pouchW * 0.55) / 2)}px;border-radius:50%;background:rgba(56,24,32,0.22);filter:blur(20px);"></div>
          <img src="assets/box_front.png" alt="黄金搭档医用远红外贴正面外盒" style="position:absolute;left:${boxLeft}px;bottom:42px;width:${boxW}px;height:${boxH}px;object-fit:contain;" />
          <div style="position:absolute;left:${pouchLeft}px;bottom:26px;width:${pouchW}px;height:${pouchH}px;transform:rotate(3.5deg);" data-layout-allow-overlap>
            <img src="assets/pouch_front.png" alt="黄金搭档医用远红外贴独立内袋" style="width:100%;height:100%;object-fit:contain;filter:drop-shadow(-14px 12px 20px rgba(56,24,32,0.20));" />
          </div>
        </div>

        <!-- Bottom Spec Card -->
        <div id="sb-spec" style="position:absolute;left:76px;right:76px;bottom:186px;padding:32px 38px;border-radius:28px;background:#FFFDFB;border:1.5px solid rgba(169,29,77,0.12);box-shadow:0 3px 8px rgba(56,24,32,0.06), 0 12px 28px -4px rgba(56,24,32,0.10);display:flex;align-items:center;justify-content:space-between;">
          <div>
            <div style="font-size:38px;font-weight:700;color:#261519;">促进局部血液循环 · 温和暖宫</div>
            <div style="margin-top:8px;font-size:26px;font-weight:500;color:rgba(110,84,91,${p.subMetaAlpha});">${COPY.s2SpecLine}</div>
          </div>
          <div style="padding:12px 22px;border-radius:18px;background:rgba(169,29,77,0.10);color:#A91D4D;font-size:26px;font-weight:700;">二类器械</div>
        </div>

        <div id="sb-footer" style="position:absolute;left:76px;right:76px;bottom:84px;display:flex;justify-content:space-between;font-size:24px;color:rgba(110,84,91,${p.footerAlpha});">
          <span>${COPY.regFooter}</span>
          <span>正品包装实拍抠图</span>
        </div>
      </div>

      <!-- Three-Temperature Diagonal Warm Light-Leak Overlay -->
      <div id="leak-clip" class="clip" data-start="${leakIn}" data-duration="${+(leakOut - leakIn).toFixed(2)}" data-track-index="2" style="position:absolute;inset:0;z-index:10;pointer-events:none;mix-blend-mode:screen;" data-layout-ignore>
        <div id="leak-sweep" style="position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;">
          <div style="position:absolute;left:-840px;top:-1660px;width:2200px;height:2970px;transform:rotate(-34deg);background:radial-gradient(ellipse at center, rgba(194,49,75,0.58) 0%, rgba(194,49,75,0.20) 42%, transparent 72%);"></div>
          <div style="position:absolute;left:-760px;top:-1200px;width:1700px;height:2295px;transform:rotate(-34deg);background:radial-gradient(ellipse at center, rgba(255,122,69,0.74) 0%, rgba(255,122,69,0.25) 42%, transparent 72%);"></div>
          <div style="position:absolute;left:-685px;top:-800px;width:1250px;height:1688px;transform:rotate(-34deg);background:radial-gradient(ellipse at center, rgba(255,230,199,0.90) 0%, rgba(255,230,199,0.32) 42%, transparent 72%);"></div>
        </div>
        <div id="leak-veil" style="position:absolute;inset:0;opacity:0;background:rgba(255,243,230,0.52);"></div>
      </div>
    </div>

    <script>
      const tl = gsap.timeline({ paused: true });

      // Segment A push-in & caption entrance
      tl.fromTo("#scene-a-stage", { scale: 1 }, { scale: 1.035, duration: ${cut}, ease: "power1.inOut" }, 0);
      tl.fromTo("#scene-a-cap", { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }, 0.16);
      tl.to("#scene-a-cap", { opacity: 0.15, duration: 0.55, ease: "power2.in" }, ${+(cut - 0.58).toFixed(2)});

      // Diagonal Warm Light-Leak Sweep & Peak Flash
      tl.fromTo("#leak-sweep",
        { x: 1180, y: -180, opacity: 0 },
        { x: 420, y: 680, opacity: 1, duration: ${+(cut - leakIn).toFixed(2)}, ease: "power2.in" },
        ${leakIn}
      );
      tl.to("#leak-sweep",
        { x: -320, y: 1580, opacity: 0, duration: ${+(leakOut - cut).toFixed(2)}, ease: "power2.out" },
        ${cut}
      );
      tl.fromTo("#leak-veil",
        { opacity: 0 },
        { opacity: 1, duration: ${+(cut - leakIn).toFixed(2)}, ease: "power3.in" },
        ${leakIn}
      );
      tl.to("#leak-veil",
        { opacity: 0, duration: ${+(leakOut - cut).toFixed(2)}, ease: "power2.out" },
        ${cut}
      );

      // Segment B product settle & copy hierarchy
      tl.fromTo("#sb-hero",
        { scale: ${p.heroStartScale}, y: 22 },
        { scale: 1, y: 0, duration: ${p.heroSettleDur}, ease: "quint.out" },
        ${cut}
      );
      tl.fromTo("#sb-eyebrow", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.58, ease: "power3.out" }, ${copyStart});
      tl.fromTo("#sb-h1", { opacity: 0, y: 24, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.75, ease: "power3.out" }, ${+(copyStart + 0.12).toFixed(2)});
      tl.fromTo("#sb-sub", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }, ${+(copyStart + 0.20).toFixed(2)});
      tl.fromTo("#sb-spec", { opacity: 0, y: 20, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.75, ease: "power3.out" }, ${+(copyStart + 0.33).toFixed(2)});
      tl.fromTo("#sb-footer", { opacity: 0 }, { opacity: 1, duration: 0.67, ease: "power2.out" }, ${+(copyStart + 0.50).toFixed(2)});

      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
`;
}

const outDir = process.cwd();
fs.writeFileSync(path.join(outDir, 's1_v1.html'), renderS1Html(S1_VARIANTS.v1), 'utf-8');
fs.writeFileSync(path.join(outDir, 's1_v2.html'), renderS1Html(S1_VARIANTS.v2), 'utf-8');
fs.writeFileSync(path.join(outDir, 's2_v1.html'), renderS2Html(S2_VARIANTS.v1), 'utf-8');
fs.writeFileSync(path.join(outDir, 's2_v2.html'), renderS2Html(S2_VARIANTS.v2), 'utf-8');
fs.writeFileSync(path.join(outDir, 'index.html'), renderS1Html(S1_VARIANTS.v2), 'utf-8');
fs.writeFileSync(path.join(outDir, 'variants.json'), JSON.stringify({ COPY, S1_VARIANTS, S2_VARIANTS }, null, 2), 'utf-8');
console.log('Generated s1_v1.html, s1_v2.html, s2_v1.html, s2_v2.html, index.html, variants.json');
