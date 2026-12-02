# Third-Party Notices

`ecom-tvc-studio` is licensed under the MIT License (`LICENSE`). Specific integrated modules, recipes, and optional rendering backends carry the following upstream notices and conditions:

---

## 1. Video ShotCraft
- **Repository**: https://github.com/Vincentwei1021/video-shotcraft
- **Pinned Commit**: `28c4648da7ad101cfdce7dd0576d646dca8dc439`
- **License**: Apache License 2.0
- **Used Components**:
  - Shot recipes & adapted fixture primitives (`demos/_fixtures/Polish.tsx`, `demos/_fixtures/Look.tsx`, `blur-slide`, `element-body-moves`, `doc-park-left-pill-deal`, `transition-hidden-cut`, `assets/lib/ClipCard.tsx`)
  - Sound design & Freesound CC0/CC-BY sourcing workflow (`assets/scripts/sfx-source.py`, `references/sound-design.md`, `references/sfx-sourcing.md`)
  - Jianying draft installer & track export architecture (`jianying-export/windows_draft.py`, `references/jianying-export.md`)
- **Modification Notice**: Adapted from landscape SaaS/web promo layouts to `1080×1920` (`9:16`) physical e-commerce product photography, Chinese medical-device typography hierarchy, and parameterized JSON-driven props.
- **Separate Media / Runtime Conditions**:
  - Historical audio files inside upstream `template/public/audio/` are **not** redistributed or used as a general SFX pool.
  - When rendering via **Remotion** (`remotion`, `@remotion/cli`), Remotion's own license applies (free for individuals and companies with 3 or fewer employees; commercial company license required otherwise: https://github.com/remotion-dev/remotion/blob/main/LICENSE.md).

---

## 2. Emil Kowalski Skills (`emil-skills`)
- **Repository**: https://github.com/emilkowalski/skills
- **Pinned Commit**: `cdc447ac47ade70daa931b5134a56f9ba0b26e95`
- **License**: MIT License (Copyright (c) 2026 Emil Kowalski)
- **Used Components**: Motion choreography casting rules (`skills/choreograph`), physicality & easing review standards (`skills/review-animations/STANDARDS.md`, `skills/animate`).

---

## 3. HyperFrames
- **Repository**: https://github.com/heygen-com/hyperframes
- **Pinned Commit**: `f3aad750f96436be8c35e9419951ea3cd3929981` (`hyperframes@0.10.4`)
- **License**: Apache License 2.0
- **Used Components**: Local deterministic HTML/CSS/GSAP composition specification, layout & timeline validator (`hyperframes check`), still capture, and local MP4 renderer (`hyperframes render`).
- **Separate Media / Font / GSAP Conditions**:
  - GSAP (`gsap@3.15.0`) is governed by the Webflow/GSAP Standard "No Charge" License.
  - Bundled fonts or external sound assets must have their respective font/audio licenses verified independently of the Apache-2.0 code license.
