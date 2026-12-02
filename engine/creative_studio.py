"""ShotCraft E-Commerce Recipe Catalog, Emil Motion Audit & Three-Direction Studio (T03).

Provides:
  - Curated 9 ShotCraft e-commerce recipes (adapted from SaaS UI to physical medical/health products,
    strictly forbidding unverified efficacy charts or fabricated numbers).
  - Validation, real Remotion keyframe rendering (`3 directions x 3 keyframes = 9 PNGs`),
    composite comparison board generation, and direction locking (`directions select`).
"""

from __future__ import annotations

import os
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from engine.project_store import (
    PROJECTS_ROOT,
    commit_v3_transaction,
    load_v3_bundle,
)
from engine.remotion_backend import render_still, stage_public_asset

SHOTCRAFT_ECOM_RECIPES: list[dict[str, Any]] = [
    {
        "recipe_id": "sc_spotlight_hero",
        "upstream_card": "opening/spotlight-hero-card",
        "upstream_demo": "demos/opening/spotlight-hero-card/SpotlightHeroCard.tsx",
        "category": "product_reveal",
        "name_zh": "聚光主角登场",
        "ecom_adaptation": "将原暗场网页单卡聚光改造为实体外盒+独立内袋聚光台面，保留暖白光池与单次裁边香槟光，严禁群发闪光。",
    },
    {
        "recipe_id": "sc_contact_shadow_lift",
        "upstream_card": "ui-entrance/element-body-moves",
        "upstream_demo": "demos/ui-entrance/element-body-moves/ContactShadowLift.tsx",
        "category": "product_closeup",
        "name_zh": "台面双层接触影抬升",
        "ecom_adaptation": "外盒离面微抬时，桌面接触核阴影与环境软影反向扩散变淡，赋予白底抠图真实的物理重量与厚度。",
    },
    {
        "recipe_id": "sc_blur_slide_title",
        "upstream_card": "typography/blur-slide",
        "upstream_demo": "demos/typography/blur-slide/BlurSlide.tsx",
        "category": "typography_reveal",
        "name_zh": "三通道耦合标题显影",
        "ecom_adaptation": "位移、模糊与不透明度绑定同一强减速曲线，主副标题错峰重叠，克制专业不抢产品风头。",
    },
    {
        "recipe_id": "sc_hero_park_pill_deal",
        "upstream_card": "ui-entrance/doc-park-left-pill-deal",
        "upstream_demo": "demos/ui-entrance/doc-park-left-pill-deal/DocParkLeftPillDeal.tsx",
        "category": "selling_points",
        "name_zh": "主视觉驻留＋卖点胶囊慢发牌",
        "ecom_adaptation": "产品保持在画面内作为事实来源锚点，按口播节奏非均匀错峰发牌核准适用范围胶囊，绝不引入虚构折线图。",
    },
    {
        "recipe_id": "sc_live_clip_stage",
        "upstream_card": "assets/lib/ClipCard.tsx",
        "upstream_demo": "assets/lib/ClipCard.tsx",
        "category": "live_scene",
        "name_zh": "实景视频视窗与无缝续播",
        "ecom_adaptation": "封装 9:16 即梦/实拍片段，支持黄金入点裁剪、交叉淡化续播与微推偏移防穿帮。",
    },
    {
        "recipe_id": "sc_warm_light_leak_cut",
        "upstream_card": "transition/transition-hidden-cut (light-leak-burn)",
        "upstream_demo": "demos/transition/transition-hidden-cut/LightLeakBurn.tsx",
        "category": "transition",
        "name_zh": "三段色温暖光无痕切镜",
        "ecom_adaptation": "以右上至左下远红外暖色光峰掩护实景切入桌面产品镜头，全片限用 1–2 处章节转折。",
    },
    {
        "recipe_id": "sc_quad_scene_grid",
        "upstream_card": "rhythm/quad-split-parallel-scenes",
        "upstream_demo": "demos/rhythm/quad-split-parallel-scenes/QuadSplitParallelScenes.tsx",
        "category": "multi_scene",
        "name_zh": "2×2 四象限适用人群网格",
        "ecom_adaptation": "以圆角留白网格展示多类日常适用场景，保持画面秩序感。",
    },
    {
        "recipe_id": "sc_reg_magnifier_focus",
        "upstream_card": "ui-entrance/draw-svg-trace",
        "upstream_demo": "demos/ui-entrance/draw-svg-trace/DrawSvgTrace.tsx",
        "category": "qualification_proof",
        "name_zh": "器械注册证精准矢量检视",
        "ecom_adaptation": "以真实原盒正面抠图搭配矢量核验框聚焦左下角注册证号，彻底替代易跑偏变形的 AI 放大镜生成动作。",
    },
    {
        "recipe_id": "sc_family_lockup_outro",
        "upstream_card": "outro/outro-group-photo-launch",
        "upstream_demo": "demos/outro/outro-group-photo-launch/OutroGroupPhotoLaunch.tsx",
        "category": "brand_outro",
        "name_zh": "盒袋全家福景深收束落版",
        "ecom_adaptation": "前景真包装盒+内袋刚体定格，后景温馨居家微笑轻呼吸，尾部留足 >=1.0s 静止记忆点 (R1)。",
    },
]

VALID_DIRECTION_IDS = {"dir_editorial", "dir_clinical_grid", "dir_infrared_theater"}


def validate_directions_spec(spec: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    dirs = spec.get("directions") or []
    if len(dirs) != 3:
        errors.append(f"必须提供同一脚本下的 3 套视觉方向，当前数量={len(dirs)}")

    seen_ids: set[str] = set()
    seen_layouts: set[str] = set()
    for d in dirs:
        did = str(d.get("direction_id") or "")
        if did not in VALID_DIRECTION_IDS:
            errors.append(f"未知的 direction_id: {did}（支持 {sorted(VALID_DIRECTION_IDS)}）")
        if did in seen_ids:
            errors.append(f"重复的 direction_id: {did}")
        seen_ids.add(did)
        layout_arch = str(d.get("layout_archetype") or "")
        if layout_arch:
            seen_layouts.add(layout_arch)

    if len(seen_layouts) < 3 and len(dirs) == 3:
        errors.append("三套视觉方向必须具有不同的构图骨架 (layout_archetype)，禁止仅换颜色充当三个方向。")

    script = spec.get("script_draft") or []
    if not script:
        errors.append("script_draft 不能为空。")

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}


def render_three_directions_keyframes(
    project_id: str,
    spec: dict[str, Any],
    *,
    box_3q_asset_id: str,
    box_front_asset_id: str,
    pouch_asset_id: str,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    val = validate_directions_spec(spec)
    if not val["ok"]:
        raise ValueError(f"视觉方向配置校验未通过: {val['errors']}")

    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    assets_by_id = {a["asset_id"]: a for a in bundle["assets"].get("assets") or []}

    for req_aid in (box_3q_asset_id, box_front_asset_id, pouch_asset_id):
        if req_aid not in assets_by_id:
            raise KeyError(f"项目资产清单不存在 {req_aid}")

    box3q_rel = stage_public_asset(os.path.join(pdir, assets_by_id[box_3q_asset_id]["rel_path"]), project_id)
    boxf_rel = stage_public_asset(os.path.join(pdir, assets_by_id[box_front_asset_id]["rel_path"]), project_id)
    pouch_rel = stage_public_asset(os.path.join(pdir, assets_by_id[pouch_asset_id]["rel_path"]), project_id)

    kf_dir = os.path.join(pdir, "out", "directions")
    os.makedirs(kf_dir, exist_ok=True)

    common = spec["common_copy"]
    rendered_dirs: list[dict[str, Any]] = []
    all_pngs: list[str] = []

    for d in spec["directions"]:
        did = d["direction_id"]
        kf_entries: list[dict[str, Any]] = []
        for slot_idx, slot_label in enumerate(["kf1_hero", "kf2_selling_points", "kf3_reg_finale"]):
            out_rel = f"out/directions/{did}_{slot_label}.png"
            out_abs = os.path.join(pdir, out_rel)
            props = {
                "directionId": did,
                "slotIndex": slot_idx,
                "brandName": common["brandName"],
                "productTitlePrefix": common["productTitlePrefix"],
                "productTitleAccent": common["productTitleAccent"],
                "eyebrow": common["eyebrow"],
                "subtitle": common["subtitle"],
                "approvalNo": common["approvalNo"],
                "specText": common["specText"],
                "pills": common["pills"],
                "captionSample": common["captionSample"],
                "box3qSrc": box3q_rel,
                "boxFrontSrc": boxf_rel,
                "pouchSrc": pouch_rel,
            }
            res = render_still("DirectionKeyframe", props, out_abs, frame=0)
            kf_entries.append({
                "slot": slot_idx + 1,
                "label": slot_label,
                "rel_path": out_rel,
                "dependency_hash": res["dependency_hash"],
                "elapsed_sec": res["elapsed_sec"],
            })
            all_pngs.append(out_abs)

        d_out = dict(d)
        d_out["keyframes"] = kf_entries
        rendered_dirs.append(d_out)

    # Build a 3x3 overview contact board (`out/directions/directions_3x3_board.jpg`)
    board_rel = "out/directions/directions_3x3_board.jpg"
    board_abs = os.path.join(pdir, board_rel)
    _build_3x3_board(rendered_dirs, pdir, board_abs)

    directions_doc = {
        "schema_version": 3,
        "recipe_catalog": SHOTCRAFT_ECOM_RECIPES,
        "script_draft": spec["script_draft"],
        "common_copy": common,
        "directions": rendered_dirs,
        "overview_board_rel": board_rel,
        "selected_direction_id": bundle["project"].get("selected_direction_id") or "",
        "emil_reviews": spec.get("emil_reviews") or [],
    }

    tx = commit_v3_transaction(
        project_id,
        intent="Render 3 visual directions x 3 keyframes (9 real Remotion keyframes)",
        base_revision=base_revision,
        projects_root=projects_root,
        updates={"directions": directions_doc},
    )
    return {
        "revision": tx["revision"],
        "keyframe_count": len(all_pngs),
        "overview_board": board_abs,
        "directions": rendered_dirs,
    }


def select_direction(
    project_id: str,
    direction_id: str,
    *,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    if direction_id not in VALID_DIRECTION_IDS:
        raise ValueError(f"无效的 direction_id: {direction_id}")
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    dirs_doc = dict(bundle["directions"])
    dirs_doc["selected_direction_id"] = direction_id
    tx = commit_v3_transaction(
        project_id,
        intent=f"Lock visual direction '{direction_id}' (preserving script unchanged)",
        base_revision=base_revision,
        projects_root=projects_root,
        updates={
            "project": {"selected_direction_id": direction_id},
            "directions": dirs_doc,
        },
    )
    return {"revision": tx["revision"], "selected_direction_id": direction_id}


def _build_3x3_board(rendered_dirs: list[dict[str, Any]], pdir: str, out_jpg: str) -> None:
    tw, th = 360, 640
    pad = 22
    left_w = 364
    top_h = 110
    col_h = 48
    W = left_w + 3 * (tw + pad) + pad
    H = top_h + col_h + len(rendered_dirs) * (th + pad) + pad

    canvas = Image.new("RGB", (W, H), (20, 18, 22))
    draw = ImageDraw.Draw(canvas)
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 32)
    f_col = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
    f_row = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 18)

    draw.text((pad + 6, 22), "同一份 ~35s 脚本 · 三套实质差异视觉方向 × 三张真实渲染关键帧 (共 9 帧)", fill=(255, 242, 232), font=f_title)
    draw.text(
        (pad + 6, 68),
        "全部基于 A 版真包装抠图原比例渲染（零 AI 重绘字迹）· 切换方向不改变脚本与旁白时长",
        fill=(196, 178, 184),
        font=f_sub,
    )

    col_titles = ["关键帧 1：产品主视觉亮相", "关键帧 2：核心作用与卖点卡", "关键帧 3：注册证核验与收束"]
    for ci, ct in enumerate(col_titles):
        x0 = left_w + ci * (tw + pad)
        draw.text((x0 + 8, top_h + 10), ct, fill=(255, 214, 178), font=f_col)

    for ri, d in enumerate(rendered_dirs):
        y0 = top_h + col_h + ri * (th + pad)
        draw.text((pad + 6, y0 + 180), d.get("name_zh", d["direction_id"]), fill=(255, 244, 238), font=f_row)
        summary_lines = str(d.get("summary_zh") or "").split("｜")
        for li, ln in enumerate(summary_lines[:4]):
            draw.text((pad + 6, y0 + 224 + li * 30), ln.strip(), fill=(188, 172, 178), font=f_sub)

        for ci, kf in enumerate(d["keyframes"]):
            x0 = left_w + ci * (tw + pad)
            fp = os.path.join(pdir, kf["rel_path"])
            with Image.open(fp) as im:
                im_r = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im_r, (x0, y0))
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + th - 1], outline=(88, 74, 80), width=2)

    canvas.save(out_jpg, "JPEG", quality=92)
