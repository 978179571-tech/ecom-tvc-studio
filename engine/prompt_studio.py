"""Standalone Anti-Distortion Two-Stage Prompt Studio (2.3).

Solves the three most common AI e-commerce video failures:
1. Product scale distortion when generating directly from white-background packshots
   -> Enforces two-stage workflow: [Stage 1: First-Frame Keyframe with scale photo + physical size anchor]
      -> [Stage 2: Image-to-Video (I2V) motion & camera only].
2. Small-object over-inflation (e.g. chewable tablets turning into giant cookies)
   -> Lints against inflation adjectives ('大圆片', '厚实', etc.) and enforces fingertip/button anchors.
3. Overseas video platform minor-safety false positives (e.g. '10岁' + '身体周围' + '能量')
   -> Lints and suggests wholesome, fully-clothed lifestyle phrasing.

Can be used standalone via CLI (`cli.py prompt-studio ...`) or imported as a library.
"""

from __future__ import annotations

import re
from typing import Any

SMALL_OBJECT_KEYWORDS = ("咀嚼片", "药片", "钙片", "含片", "胶囊", "软糖", "片剂", "滴丸")
INFLATION_RISK_WORDS = ("大圆片", "厚实", "超大", "巨大", "大块", "特大")

MINOR_KEYWORDS = ("儿童", "孩子", "男孩", "女孩", "小孩", "小学生", "岁", "宝宝")
MINOR_RISK_PAIR_WORDS = ("身体", "躯干", "能量", "发光身体", "贴身", "紧身", "裸")

SCALE_ANCHOR_HINTS = ("厘米", "cm", "手掌", "单手", "指尖", "指甲盖", "纽扣", "硬币", "水杯", "手机", "掌心")


def lint_prompt(text: str, *, is_product_shot: bool = False) -> dict[str, Any]:
    """Audit a prompt for scale-distortion risks, small-object inflation, and minor-safety triggers."""
    warnings: list[dict[str, str]] = []
    txt = str(text or "").strip()

    # 1. Small-object inflation check
    if any(k in txt for k in SMALL_OBJECT_KEYWORDS):
        hit_inf = [w for w in INFLATION_RISK_WORDS if w in txt]
        if hit_inf:
            warnings.append({
                "code": "small_object_inflation",
                "level": "warning",
                "message": f"小物体镜头包含易导致放大的词 {hit_inf}，建议删掉并改用「仅小拇指指甲盖/小衬衫纽扣大小」锚定。",
            })

    # 2. Overseas minor-safety false-positive check
    if any(k in txt for k in MINOR_KEYWORDS):
        hit_minor = [w for w in MINOR_RISK_PAIR_WORDS if w in txt]
        if hit_minor:
            warnings.append({
                "code": "minor_safety_trigger",
                "level": "warning",
                "message": f"儿童镜头同时出现易触发海外平台风控的词 {hit_minor}，建议去掉并明确写「穿着宽松长袖长裤」，改用空间光晕描述。",
            })

    # 3. Missing physical scale anchor on product shots
    if is_product_shot and not any(h in txt for h in SCALE_ANCHOR_HINTS):
        warnings.append({
            "code": "missing_scale_anchor",
            "level": "warning",
            "message": "产品实拍镜缺少物理尺寸参照物（如「高约10厘米掌心大小」「单手可握」「与旁边水杯等高」），极易比例失真。",
        })

    return {
        "ok": len(warnings) == 0,
        "warning_count": len(warnings),
        "warnings": warnings,
    }


def build_two_stage_shot_prompt(
    *,
    product_name: str,
    scene_desc: str,
    scale_anchor: str = "",
    ratio: str = "9:16",
    duration_sec: int = 5,
    clean_packshot_ref: str = "官方清晰包装图",
    scale_photo_ref: str = "手持/桌面实拍比例图",
    has_product: bool = True,
    motion_desc: str = "",
) -> dict[str, Any]:
    """Generate a standalone two-stage (Keyframe Image -> I2V Video) director prompt with lint report."""
    dur = 10 if int(duration_sec) >= 7 else 5
    anchor = scale_anchor.strip() or "严格参照实拍图真实小巧体量（与成人手掌/常见水杯比例自然协调，切勿放大成大盒大罐）"
    motion = motion_desc.strip() or (
        "手部动作轻快自然、有真实生活节奏，摄影机带轻微手持呼吸感平稳微距推进并柔和定格，"
        "全程严格锁死首帧产品真实大小比例与中文排版 100% 清晰零变形"
    )

    if has_product:
        ref_guide = f"必传【{clean_packshot_ref}（锁中文清字）+ {scale_photo_ref}（锁真实物理比例）】"
        stage1_image = (
            f"写实温暖商业广告摄影，{ratio} 画幅。{scene_desc.strip()}。"
            f"画面中的「{product_name}」{anchor}。"
            f"严格保持参考图包装上的品牌标识与全部中文排版 100% 清晰锐利零畸变，"
            f"自然电影柔光、浅景深质感，无多余文字无水印。"
        )
        stage2_video = (
            f"【图生视频 I2V｜上传上方确认比例无误的首帧图｜选 {dur}s · 1080P 导出】\n"
            f"写实商业广告微动态，{dur}秒，{ratio}。{motion}，无字幕无水印。"
        )
        workflow = "two_stage_keyframe_to_i2v"
    else:
        ref_guide = "无需传产品包装图（避免小物体微距图干扰比例）"
        stage1_image = (
            f"写实电影级商业摄影/高定视觉首帧，{ratio} 画幅。{scene_desc.strip()}。"
            f"构图自然通透、光影高级有呼吸感，无文字无水印。"
        )
        stage2_video = (
            f"【图生视频 I2V 或直接文生视频｜选 {dur}s · 1080P 导出】\n"
            f"写实/高定商业动态镜头，{dur}秒，{ratio}。{scene_desc.strip()}。{motion}，无字幕无水印。"
        )
        workflow = "direct_or_i2v"

    lint_img = lint_prompt(stage1_image, is_product_shot=has_product)
    lint_vid = lint_prompt(stage2_video, is_product_shot=False)

    return {
        "workflow": workflow,
        "ratio": ratio,
        "duration_sec": dur,
        "reference_guide": ref_guide,
        "stage1_keyframe_image_prompt": stage1_image,
        "stage2_i2v_video_prompt": stage2_video,
        "lint": {
            "passed": lint_img["ok"] and lint_vid["ok"],
            "warnings": lint_img["warnings"] + lint_vid["warnings"],
        },
    }


def build_project_prompt_studio(
    cfg: dict[str, Any],
    *,
    scale_anchor: str = "",
    clean_packshot_ref: str = "官方清晰包装图",
    scale_photo_ref: str = "手持/桌面实拍比例图",
) -> dict[str, Any]:
    """Generate two-stage anti-distortion prompts for all scenes in a project config."""
    brand = cfg.get("brand") or {}
    product_name = str(brand.get("product_name") or cfg.get("project_name") or "产品").strip()
    ratio = str(cfg.get("viewport_ratio") or "9:16")
    if cfg.get("layout_mode") == "fullscreen":
        ratio = "9:16"

    shots: list[dict[str, Any]] = []
    for idx, sc in enumerate(cfg.get("scenes") or [], start=1):
        sid = str(sc.get("id") or f"s{idx:02d}")
        stype = str(sc.get("type") or "")
        title = str(sc.get("title") or f"第 {idx} 镜")
        vo = str(sc.get("vo_text") or sc.get("subtitle") or "")
        dur = max(1.0, float(sc.get("end", 4.0)) - float(sc.get("start", 0.0)))
        rec_sec = 10 if dur > 4.6 else 5
        has_prod = stype in ("proof_spec", "brand_finale") or any(
            k in title for k in ("盒", "瓶", "产品", "包装", "放大镜", "蓝帽", "倒出", "落版")
        )
        scene_desc = f"围绕「{title}」（对应口播：{vo}）呈现自然真实的生活化商业画面"
        shot = build_two_stage_shot_prompt(
            product_name=product_name,
            scene_desc=scene_desc,
            scale_anchor=scale_anchor,
            ratio=ratio,
            duration_sec=rec_sec,
            clean_packshot_ref=clean_packshot_ref,
            scale_photo_ref=scale_photo_ref,
            has_product=has_prod,
        )
        shots.append({
            "id": sid,
            "title": title,
            "scene_dur": round(dur, 2),
            "has_product": has_prod,
            **shot,
        })

    return {
        "ok": True,
        "module": "prompt_studio",
        "product_name": product_name,
        "ratio": ratio,
        "shot_count": len(shots),
        "shots": shots,
    }
