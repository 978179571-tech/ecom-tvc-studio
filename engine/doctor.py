"""System, Dependency, Browser, Renderer, TTS & Jianying Environment Doctor (v3)."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import shutil
import subprocess
import sys
from typing import Any

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cmd_first_line(cmd: list[str]) -> str | None:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=8)
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        return lines[0] if lines else ""
    except Exception:
        return None


def _detect_windows_memory() -> dict[str, Any]:
    if os.name != "nt":
        return {}
    try:
        out = subprocess.check_output(
            [
                "powershell", "-NoProfile", "-Command",
                "$os = Get-CimInstance Win32_OperatingSystem; "
                "\"$($os.TotalVisibleMemorySize)|$($os.FreePhysicalMemory)|$($os.FreeVirtualMemory)\"",
            ],
            text=True,
            timeout=8,
        ).strip()
        tot_kb, free_kb, commit_kb = [int(x) for x in out.split("|")]
        return {
            "total_ram_gb": round(tot_kb / (1024 * 1024), 2),
            "free_ram_gb": round(free_kb / (1024 * 1024), 2),
            "free_commit_gb": round(commit_kb / (1024 * 1024), 2),
        }
    except Exception:
        return {}


def _detect_jianying_windows() -> dict[str, Any]:
    if os.name != "nt":
        return {"installed": False, "platform": sys.platform}
    draft_candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\JianyingPro\User Data\Projects\com.lveditor.draft"),
        os.path.expanduser(r"~\JianyingPro Drafts"),
    ]
    draft_root = next((p for p in draft_candidates if os.path.isdir(p)), "")
    version = ""
    install_dir = ""
    try:
        out = subprocess.check_output(
            [
                "powershell", "-NoProfile", "-Command",
                "$p = Get-ItemProperty 'HKCU:\\Software\\Bytedance\\JianyingPro' -ErrorAction SilentlyContinue; "
                "if ($p) { \"$($p.ver)|$($p.installDir)\" }",
            ],
            text=True,
            timeout=6,
        ).strip()
        if "|" in out:
            version, install_dir = out.split("|", 1)
    except Exception:
        pass
    return {
        "installed": bool(version or draft_root),
        "version": version,
        "install_dir": install_dir,
        "draft_root_found": bool(draft_root),
        "draft_root": draft_root,
    }


def _pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def run_doctor() -> dict[str, Any]:
    warnings: list[dict[str, str]] = []
    node_ver = _cmd_first_line(["node", "--version"])
    ffmpeg_ver = _cmd_first_line(["ffmpeg", "-version"])
    ffprobe_ver = _cmd_first_line(["ffprobe", "-version"])

    browser_candidates = [
        os.path.join(
            REPO_ROOT, "renderer_remotion", "node_modules", ".remotion",
            "chrome-headless-shell", "win64", "chrome-headless-shell-win64", "chrome-headless-shell.exe"
        ),
        os.path.join(
            REPO_ROOT, "experiments", "g1_benchmark", "remotion_app", "node_modules", ".remotion",
            "chrome-headless-shell", "win64", "chrome-headless-shell-win64", "chrome-headless-shell.exe"
        ),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    browsers_found = [os.path.basename(p) for p in browser_candidates if os.path.exists(p)]

    mem = _detect_windows_memory()
    if mem.get("free_commit_gb", 99) < 2.0:
        warnings.append({
            "code": "LOW_WINDOWS_COMMIT_MEMORY",
            "message": f"当前 Windows 可用虚拟内存提交量较低 ({mem.get('free_commit_gb')} GB)，渲染自动启用单 worker 安全模式 (--concurrency=1)。",
        })

    remotion_cli = os.path.join(REPO_ROOT, "renderer_remotion", "node_modules", "@remotion", "cli", "remotion-cli.js")
    g1_remotion_cli = os.path.join(
        REPO_ROOT, "experiments", "g1_benchmark", "remotion_app", "node_modules", "@remotion", "cli", "remotion-cli.js"
    )
    remotion_ready = os.path.exists(remotion_cli) or os.path.exists(g1_remotion_cli)
    if not remotion_ready:
        warnings.append({
            "code": "REMOTION_NOT_INSTALLED",
            "message": "尚未初始化 renderer_remotion/ 依赖，请运行安装脚本或 npm.cmd install。",
        })

    if not node_ver:
        warnings.append({"code": "MISSING_NODE", "message": "未检测到 Node.js (建议 >= 22.x)。"})
    if not ffmpeg_ver:
        warnings.append({"code": "MISSING_FFMPEG", "message": "未检测到 FFmpeg / FFprobe，请加入系统 PATH。"})

    py_pkgs = {
        "edge-tts": _pkg_version("edge-tts"),
        "numpy": _pkg_version("numpy"),
        "pillow": _pkg_version("pillow"),
        "opencv-python": _pkg_version("opencv-python"),
        "pyJianYingDraft": _pkg_version("pyJianYingDraft"),
        "kokoro-onnx": _pkg_version("kokoro-onnx"),
        "sherpa-onnx": _pkg_version("sherpa-onnx"),
    }

    jy = _detect_jianying_windows()
    # Mask local username paths if exported publicly; keep boolean & version clarity
    ok = bool(node_ver and ffmpeg_ver and ffprobe_ver)

    return {
        "ok": ok,
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "cpu_logical_cores": os.cpu_count() or 1,
            **mem,
        },
        "python": {
            "version": platform.python_version(),
            "packages": py_pkgs,
        },
        "node": {
            "available": bool(node_ver),
            "version": node_ver or "",
            "npm_cmd": bool(shutil.which("npm.cmd") or shutil.which("npm")),
        },
        "ffmpeg": {
            "available": bool(ffmpeg_ver and ffprobe_ver),
            "ffmpeg": ffmpeg_ver or "",
            "ffprobe": ffprobe_ver or "",
        },
        "browsers": {
            "available": len(browsers_found) > 0,
            "detected_binaries": browsers_found,
        },
        "renderer_remotion": {
            "ready": remotion_ready,
            "production_dir_ready": os.path.exists(remotion_cli),
        },
        "jianying_pro": {
            "installed": jy["installed"],
            "version": jy["version"],
            "draft_root_found": jy["draft_root_found"],
        },
        "warnings": warnings,
    }
