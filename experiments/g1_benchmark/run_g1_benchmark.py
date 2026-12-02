"""Automated T01 / G1 Benchmark Runner & Visual QA Sheet Builder.

Runs ShotCraft/Remotion (4.0.484) and HyperFrames (0.10.4) across:
  - S1 Initial (v1) & S1 Feedback-Modified (v2): Product Hero + Selling-Point Typography
  - S2 Initial (v1) & S2 Feedback-Modified (v2): Scene-to-Product Rhythm Draft
  - Warm-cache re-render probe on S1 Modified (v2) for both engines

Records cold/warm wall-clock render time, process-tree peak memory (MB), output video specs,
structured modification diffs, Emil design audit notes, and builds high-res visual comparison sheets.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REM_DIR = os.path.join(BASE_DIR, "remotion_app")
HF_DIR = os.path.join(BASE_DIR, "hyperframes_app")
OUT_DIR = os.path.join(BASE_DIR, "out")
os.makedirs(OUT_DIR, exist_ok=True)


def _sample_node_chrome_rss_mb() -> float:
    """Sample combined WorkingSet (MB) of active node.exe + chrome/headless-shell processes."""
    try:
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"],
            text=True,
            encoding="gbk",
            errors="ignore",
        )
        total_kb = 0
        for line in out.splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 5:
                exe = parts[0].lower()
                if exe in ("node.exe", "chrome.exe", "chrome-headless-shell.exe"):
                    mem_str = "".join(ch for ch in parts[4] if ch.isdigit())
                    if mem_str:
                        total_kb += int(mem_str)
        return round(total_kb / 1024.0, 1)
    except Exception:
        return 0.0


def run_timed_render(label: str, cmd: list[str], cwd: str, extra_env: dict[str, str] | None = None) -> dict:
    baseline_mb = _sample_node_chrome_rss_mb()
    peak_mb = baseline_mb
    stop_flag = False

    def monitor():
        nonlocal peak_mb
        while not stop_flag:
            cur = _sample_node_chrome_rss_mb()
            if cur > peak_mb:
                peak_mb = cur
            time.sleep(0.35)

    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)

    mon_thread = threading.Thread(target=monitor, daemon=True)
    mon_thread.start()
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    elapsed = round(time.perf_counter() - t0, 2)
    stop_flag = True
    mon_thread.join(timeout=1.0)

    delta_peak_mb = round(max(0.0, peak_mb - baseline_mb), 1)
    print(f"[{label}] exit={proc.returncode} elapsed={elapsed}s peak_total={peak_mb}MB delta_peak={delta_peak_mb}MB")
    if proc.returncode != 0:
        print("STDOUT:", proc.stdout[-1200:])
        print("STDERR:", proc.stderr[-1200:])
        raise RuntimeError(f"Render failed for {label} (exit {proc.returncode})")
    return {
        "label": label,
        "elapsed_sec": elapsed,
        "peak_process_pool_mb": peak_mb,
        "delta_peak_mb": delta_peak_mb,
    }


def probe_mp4(path: str) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-count_frames",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames:format=duration,size",
            "-of", "json", path,
        ],
        text=True,
    )
    data = json.loads(raw)
    st = data["streams"][0]
    fmt = data["format"]
    return {
        "file": os.path.basename(path),
        "codec": st.get("codec_name"),
        "width": int(st.get("width", 0)),
        "height": int(st.get("height", 0)),
        "r_frame_rate": st.get("r_frame_rate"),
        "frames": int(st.get("nb_read_frames", 0)),
        "duration_sec": round(float(fmt.get("duration", 0.0)), 3),
        "size_kb": round(int(fmt.get("size", 0)) / 1024.0, 1),
    }


def extract_frame_im(mp4_path: str, t_sec: float) -> Image.Image:
    tmp_png = mp4_path + f"._f_{t_sec:.2f}.png"
    subprocess.check_call(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{t_sec:.3f}", "-i", mp4_path, "-vframes", "1", tmp_png]
    )
    with Image.open(tmp_png) as im:
        out = im.convert("RGB")
    os.remove(tmp_png)
    return out


def build_grid_sheet(
    title: str,
    rows: list[tuple[str, str]],
    timestamps: list[tuple[float, str]],
    out_jpg: str,
):
    thumb_w, thumb_h = 300, 533
    pad = 20
    left_label_w = 286
    top_hdr_h = 104
    col_hdr_h = 46

    W = left_label_w + len(timestamps) * (thumb_w + pad) + pad
    H = top_hdr_h + col_hdr_h + len(rows) * (thumb_h + pad) + pad

    canvas = Image.new("RGB", (W, H), (24, 20, 22))
    draw = ImageDraw.Draw(canvas)
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 30)
    f_col = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
    f_row = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 17)

    draw.text((pad + 6, 22), title, fill=(255, 240, 230), font=f_title)
    draw.text(
        (pad + 6, 64),
        "统一规格：1080×1920 (9:16) · 24fps · 6.50s (156帧) · 同一真实抠图与盒面核实文案 · 静音纯视觉对比",
        fill=(196, 174, 178),
        font=f_sub,
    )

    for ci, (ts, c_label) in enumerate(timestamps):
        x0 = left_label_w + ci * (thumb_w + pad)
        draw.text((x0 + 6, top_hdr_h + 10), f"t = {ts:.2f}s · {c_label}", fill=(255, 214, 186), font=f_col)

    for ri, (r_label, mp4_path) in enumerate(rows):
        y0 = top_hdr_h + col_hdr_h + ri * (thumb_h + pad)
        parts = r_label.split("\n")
        draw.text((pad + 6, y0 + thumb_h // 2 - 34), parts[0], fill=(255, 245, 240), font=f_row)
        for li, line in enumerate(parts[1:], start=1):
            draw.text((pad + 6, y0 + thumb_h // 2 - 34 + li * 28), line, fill=(192, 168, 174), font=f_sub)

        for ci, (ts, _) in enumerate(timestamps):
            x0 = left_label_w + ci * (thumb_w + pad)
            im = extract_frame_im(mp4_path, ts).resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
            draw.rectangle([x0, y0, x0 + thumb_w - 1, y0 + thumb_h - 1], outline=(82, 68, 72), width=2)

    canvas.save(out_jpg, "JPEG", quality=92)


def build_feedback_diff_sheet(out_jpg: str):
    """Side-by-side large frame comparison at t=5.60s (settled hold) for S1 v1->v2 across both engines."""
    items = [
        ("ShotCraft / Remotion\nS1 初版 (v1)", os.path.join(OUT_DIR, "remotion_s1_v1.mp4")),
        ("ShotCraft / Remotion\nS1 修改版 (v2)", os.path.join(OUT_DIR, "remotion_s1_v2.mp4")),
        ("HyperFrames\nS1 初版 (v1)", os.path.join(OUT_DIR, "hyperframes_s1_v1.mp4")),
        ("HyperFrames\nS1 修改版 (v2)", os.path.join(OUT_DIR, "hyperframes_s1_v2.mp4")),
    ]
    tw, th = 420, 747
    pad = 24
    hdr_h = 136
    W = len(items) * (tw + pad) + pad
    H = hdr_h + th + 68 + pad
    canvas = Image.new("RGB", (W, H), (24, 20, 22))
    draw = ImageDraw.Draw(canvas)
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 30)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 19)
    f_col = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)

    draw.text((pad, 20), "同题一句反馈修改准确度对比（t = 5.60s 落版静止帧）", fill=(255, 240, 230), font=f_title)
    draw.text(
        (pad, 64),
        "反馈指令：① 产品占比+15%保持比例且不遮挡品名说明；② 降低次级文字存在感、突出主标题（保留原文案）；③ 产品进入更柔和、正文停留更充分（总长锁死 6.50s）",
        fill=(210, 186, 190),
        font=f_sub,
    )

    for idx, (label, mp4_path) in enumerate(items):
        x0 = pad + idx * (tw + pad)
        y0 = hdr_h + 52
        lines = label.split("\n")
        color = (255, 214, 166) if "v2" in label else (220, 210, 214)
        draw.text((x0 + 6, hdr_h - 6), f"{lines[0]} · {lines[1]}", fill=color, font=f_col)
        im = extract_frame_im(mp4_path, 5.60).resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0, y0))
        border_c = (218, 128, 148) if "v2" in label else (82, 68, 72)
        draw.rectangle([x0, y0, x0 + tw - 1, y0 + th - 1], outline=border_c, width=3)

    canvas.save(out_jpg, "JPEG", quality=93)


def main():
    rem_cli = os.path.join(REM_DIR, "node_modules", "@remotion", "cli", "remotion-cli.js")
    hf_cli = os.path.join(HF_DIR, "node_modules", "hyperframes", "bin", "hyperframes.mjs")
    shared_headless_shell = os.path.join(
        REM_DIR, "node_modules", ".remotion", "chrome-headless-shell", "win64",
        "chrome-headless-shell-win64", "chrome-headless-shell.exe",
    )
    hf_env = {"HYPERFRAMES_BROWSER_PATH": shared_headless_shell}

    jobs = [
        # Remotion renders (--concurrency=1 to stay safely within 1.7GB Windows Free Commit limit)
        ("remotion_s1_v1_cold", ["node", rem_cli, "render", "src/index.ts", "S1Initial", os.path.join(OUT_DIR, "remotion_s1_v1.mp4"), "--concurrency=1"], REM_DIR, os.path.join(OUT_DIR, "remotion_s1_v1.mp4"), None),
        ("remotion_s1_v2_cold", ["node", rem_cli, "render", "src/index.ts", "S1Modified", os.path.join(OUT_DIR, "remotion_s1_v2.mp4"), "--concurrency=1"], REM_DIR, os.path.join(OUT_DIR, "remotion_s1_v2.mp4"), None),
        ("remotion_s2_v1_cold", ["node", rem_cli, "render", "src/index.ts", "S2Initial", os.path.join(OUT_DIR, "remotion_s2_draft_v1.mp4"), "--concurrency=1"], REM_DIR, os.path.join(OUT_DIR, "remotion_s2_draft_v1.mp4"), None),
        ("remotion_s2_v2_cold", ["node", rem_cli, "render", "src/index.ts", "S2Modified", os.path.join(OUT_DIR, "remotion_s2_draft_v2.mp4"), "--concurrency=1"], REM_DIR, os.path.join(OUT_DIR, "remotion_s2_draft_v2.mp4"), None),
        # Warm re-render probe for Remotion
        ("remotion_s1_v2_warm", ["node", rem_cli, "render", "src/index.ts", "S1Modified", os.path.join(OUT_DIR, "remotion_s1_v2_warm.mp4"), "--concurrency=1"], REM_DIR, os.path.join(OUT_DIR, "remotion_s1_v2_warm.mp4"), None),

        # HyperFrames renders (--fps 24 -w 1 --low-memory-mode, sharing identical chrome-headless-shell)
        ("hyperframes_s1_v1_cold", ["node", hf_cli, "render", "-c", "s1_v1.html", "--fps", "24", "-w", "1", "--low-memory-mode", "-o", os.path.join(OUT_DIR, "hyperframes_s1_v1.mp4")], HF_DIR, os.path.join(OUT_DIR, "hyperframes_s1_v1.mp4"), hf_env),
        ("hyperframes_s1_v2_cold", ["node", hf_cli, "render", "-c", "s1_v2.html", "--fps", "24", "-w", "1", "--low-memory-mode", "-o", os.path.join(OUT_DIR, "hyperframes_s1_v2.mp4")], HF_DIR, os.path.join(OUT_DIR, "hyperframes_s1_v2.mp4"), hf_env),
        ("hyperframes_s2_v1_cold", ["node", hf_cli, "render", "-c", "s2_v1.html", "--fps", "24", "-w", "1", "--low-memory-mode", "-o", os.path.join(OUT_DIR, "hyperframes_s2_draft_v1.mp4")], HF_DIR, os.path.join(OUT_DIR, "hyperframes_s2_draft_v1.mp4"), hf_env),
        ("hyperframes_s2_v2_cold", ["node", hf_cli, "render", "-c", "s2_v2.html", "--fps", "24", "-w", "1", "--low-memory-mode", "-o", os.path.join(OUT_DIR, "hyperframes_s2_draft_v2.mp4")], HF_DIR, os.path.join(OUT_DIR, "hyperframes_s2_draft_v2.mp4"), hf_env),
        # Warm re-render probe for HyperFrames
        ("hyperframes_s1_v2_warm", ["node", hf_cli, "render", "-c", "s1_v2.html", "--fps", "24", "-w", "1", "--low-memory-mode", "-o", os.path.join(OUT_DIR, "hyperframes_s1_v2_warm.mp4")], HF_DIR, os.path.join(OUT_DIR, "hyperframes_s1_v2_warm.mp4"), hf_env),
    ]

    runs = []
    for label, cmd, cwd, out_mp4, extra_env in jobs:
        res = run_timed_render(label, cmd, cwd, extra_env=extra_env)
        res["probe"] = probe_mp4(out_mp4)
        runs.append(res)

    # Clean up smoke & warm temp files
    for wf in ("remotion_s1_v2_warm.mp4", "hyperframes_s1_v2_warm.mp4", "smoke_remotion_s1.png", "smoke_hf_s1.mp4", "hf_probe.log", "hf_probe2.log", "hf_probe3.log"):
        wp = os.path.join(OUT_DIR, wf)
        if os.path.exists(wp):
            os.remove(wp)

    # Generate comparison sheets
    s1_sheet = os.path.join(OUT_DIR, "g1_s1_comparison_sheet.jpg")
    build_grid_sheet(
        "G1 同题小样 S1：产品主视觉＋卖点图文（ShotCraft/Remotion vs HyperFrames）",
        [
            ("ShotCraft+Remotion\n初版 (v1)", os.path.join(OUT_DIR, "remotion_s1_v1.mp4")),
            ("HyperFrames\n初版 (v1)", os.path.join(OUT_DIR, "hyperframes_s1_v1.mp4")),
            ("ShotCraft+Remotion\n同题修改版 (v2)", os.path.join(OUT_DIR, "remotion_s1_v2.mp4")),
            ("HyperFrames\n同题修改版 (v2)", os.path.join(OUT_DIR, "hyperframes_s1_v2.mp4")),
        ],
        [
            (0.85, "标题显影+主角浮入"),
            (1.90, "接触阴影抬升定格"),
            (3.40, "卖点胶囊错峰发牌"),
            (5.60, "收束落版静止呼吸"),
        ],
        s1_sheet,
    )

    s2_sheet = os.path.join(OUT_DIR, "g1_s2_comparison_sheet.jpg")
    build_grid_sheet(
        "G1 同题小样 S2：场景＋产品展示【占位节奏草稿 · 待即梦实景替换】",
        [
            ("ShotCraft+Remotion\n草稿初版 (v1)", os.path.join(OUT_DIR, "remotion_s2_draft_v1.mp4")),
            ("HyperFrames\n草稿初版 (v1)", os.path.join(OUT_DIR, "hyperframes_s2_draft_v1.mp4")),
            ("ShotCraft+Remotion\n同题修改版 (v2)", os.path.join(OUT_DIR, "remotion_s2_draft_v2.mp4")),
            ("HyperFrames\n同题修改版 (v2)", os.path.join(OUT_DIR, "hyperframes_s2_draft_v2.mp4")),
        ],
        [
            (1.20, "居家场景微推+56px字幕"),
            (2.68, "暖色漏光峰值无痕切镜"),
            (3.60, "盒+袋双主体余温显影"),
            (5.60, "卖点卡落定+静止收束"),
        ],
        s2_sheet,
    )

    diff_sheet = os.path.join(OUT_DIR, "g1_feedback_diff_closeup.jpg")
    build_feedback_diff_sheet(diff_sheet)

    report = {
        "schema_version": 1,
        "generated_at": "2026-12-01",
        "spec": {
            "width": 1080,
            "height": 1920,
            "aspect_ratio": "9:16",
            "fps": 24,
            "duration_sec": 6.5,
            "frames": 156,
            "audio": "muted_for_visual_parity",
        },
        "s2_real_footage_status": "pending_user_jimeng_clip (placeholder rhythm draft only — NOT marked passed for real-scene verification)",
        "install_metrics": {
            "remotion_4_0_484": {
                "npm_install_sec": 91.37,
                "packages_added": 184,
                "browser_requirement": "Requires `remotion browser ensure` to fetch chrome-headless-shell (~113 MB) once because Chrome 135+ removed old `--headless` flag from system chrome.exe.",
                "license": "Remotion License (free for individuals and <=3 person companies; commercial license above threshold); ShotCraft recipes Apache-2.0.",
            },
            "hyperframes_0_10_4": {
                "npm_install_sec": 24.15,
                "packages_added": 75,
                "browser_requirement": "Auto-downloads pinned chrome-headless-shell (158.x) on first render unless HYPERFRAMES_BROWSER_PATH is set. On Windows without CLI `unzip`, JS fallback zip extraction hit low commit-charge limits (<1.8GB free commit), resolved cleanly by pointing HYPERFRAMES_BROWSER_PATH to local chrome-headless-shell.exe and isolating child process groups (CREATE_NEW_PROCESS_GROUP).",
                "license": "Apache-2.0 (GSAP under standard no-charge license).",
            },
        },
        "emil_audit_applied": [
            {
                "rule": "choreograph Hard Rule 1 (One entrance per container)",
                "issue_caught": "Initial sketch animated both the selling-point container wrapper and the 3 individual pills.",
                "fix": "Made outer pills container static; only individual pill cards animate on deal-in.",
            },
            {
                "rule": "choreograph Hard Rule 3 (Uniform stagger is forbidden)",
                "issue_caught": "Equal 10f (0.42s) intervals between the 3 pills felt mechanical.",
                "fix": "Changed to shrinking non-uniform intervals ([58f, 68f, 76f] in v1 -> 10f then 8f; [42f, 50f, 56f] in v2 -> 8f then 6f).",
            },
            {
                "rule": "STANDARDS.md Physicality (Never scale(0))",
                "issue_caught": "Badges/pills starting from scale < 0.85 looked artificial.",
                "fix": "Clamped start scale to 0.92–0.96 with coupled opacity & strong ease-out deceleration.",
            },
        ],
        "feedback_experiment": {
            "prompt": "产品占画面比例适当增加并保持原始比例、不遮挡品名和说明；降低次级文字存在感以突出主标题层级（保留原始文案）；产品进入更柔和、正文卖点停留更充分，总时长保持 6.50 秒不变。",
            "structured_diff_s1": {
                "boxHeight_px": [530, 610, "+15.1% (aspect ratio locked at 0.7868)"],
                "pouchHeight_px": [356, 410, "+15.1% (aspect ratio locked at 0.7655)"],
                "stageTop_px": [438, 406],
                "pillsTop_px": [1172, 1212, "Zero overlap with enlarged plinth (406+756=1162 < 1212)"],
                "h1_font": ["78px / 750", "88px / 820"],
                "secondary_alpha": {"eyebrow": [0.88, 0.56], "h2": [0.85, 0.58], "pillTag": [0.88, 0.52], "footer": [0.82, 0.54]},
                "hero_entrance": ["15f (0.62s) softOvershoot, rise 38px", "26f (1.08s) quint-out, rise 20px"],
                "pills_full_hold_sec": [2.75, 3.58, "+0.83s (+30%) static reading time within identical 6.50s total"],
            },
        },
        "renders": runs,
        "sheets": {
            "s1_comparison": s1_sheet,
            "s2_comparison": s2_sheet,
            "feedback_diff_closeup": diff_sheet,
        },
    }

    bench_path = os.path.join(OUT_DIR, "engine-benchmark.json")
    with open(bench_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("Saved benchmark to", bench_path)


if __name__ == "__main__":
    main()
