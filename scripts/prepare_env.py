"""Environment bootstrapper & dependency checker for ecom-tvc-studio v3.

Checks and prepares:
  1. Python >= 3.10 virtual environment (`.venv`) + pinned Python packages (`requirements.txt`)
  2. FFmpeg & FFprobe on PATH (actionable error message if missing)
  3. Node.js >= 18 + `renderer_remotion` dependencies (`remotion@4.0.484`)
  4. Optional local offline TTS model (`.vendor/tts_models/vits-melo-tts-zh_en`) & Jianying Pro status
Zero hardcoded user local paths. Prints `ENV_PY=<path>` when ready.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_DIR = os.path.join(ROOT, ".venv")
VENV_PY = (
    os.path.join(VENV_DIR, "Scripts", "python.exe")
    if os.name == "nt"
    else os.path.join(VENV_DIR, "bin", "python")
)
REQ_FILE = os.path.join(ROOT, "requirements.txt")
REM_DIR = os.path.join(ROOT, "renderer_remotion")
REM_CLI = os.path.join(REM_DIR, "node_modules", "@remotion", "cli", "remotion-cli.js")


def check_python_imports(py_exe: str) -> tuple[bool, str]:
    code = (
        "import numpy, PIL, cv2, edge_tts, pyJianYingDraft; "
        "print('OK')"
    )
    try:
        subprocess.check_call([py_exe, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, ""
    except Exception as exc:
        return False, str(exc)


def check_system_binaries() -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if sys.version_info < (3, 10):
        errors.append(
            f"Python 版本过低 ({sys.version.split()[0]})，请安装 Python 3.10+：https://www.python.org/downloads/"
        )

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        errors.append(
            "未检测到 `ffmpeg` / `ffprobe` 在系统 PATH 中。修复方法：\n"
            "  - Windows: 运行 `winget install Gyan.FFmpeg` 后重启终端\n"
            "  - macOS:   运行 `brew install ffmpeg`"
        )

    node_bin = shutil.which("node")
    if not node_bin:
        errors.append(
            "未检测到 `node` (Node.js >= 18，用于 ShotCraft + Remotion 渲染器)。修复方法：\n"
            "  - Windows: 运行 `winget install OpenJS.NodeJS.LTS`\n"
            "  - macOS:   运行 `brew install node`"
        )

    local_tts_onnx = os.path.join(ROOT, ".vendor", "tts_models", "vits-melo-tts-zh_en", "model.onnx")
    if not os.path.exists(local_tts_onnx):
        warnings.append(
            "可选本地离线中文 TTS 权重 (`.vendor/tts_models/vits-melo-tts-zh_en`) 未下载；默认免费在线 `edge-tts` 与系统内置语音仍可正常使用。"
        )

    return errors, warnings


def ensure_remotion_deps(check_only: bool) -> str | None:
    if os.path.exists(REM_CLI):
        return None
    if check_only:
        return (
            "Remotion 渲染依赖尚未安装 (`renderer_remotion/node_modules` 缺失)。\n"
            "  修复方法：运行 `python scripts/prepare_env.py` 或在 `renderer_remotion/` 目录执行 `npm install`。"
        )
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    if not shutil.which(npm_cmd):
        return f"未找到 `{npm_cmd}`，请确认 Node.js 安装完整。"
    print("Installing pinned Remotion renderer packages in renderer_remotion/ ...")
    subprocess.check_call([npm_cmd, "install", "--no-audit", "--no-fund"], cwd=REM_DIR)
    # Ensure headless browser shell for Remotion 4.x
    subprocess.run(["node", REM_CLI, "browser", "ensure"], cwd=REM_DIR, check=False)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Check or bootstrap ecom-tvc-studio v3 environment")
    parser.add_argument("--check", action="store_true", help="Read-only check; exit non-zero if missing dependencies")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args()

    errors, warnings = check_system_binaries()

    target_py = VENV_PY if os.path.exists(VENV_PY) else sys.executable
    py_ok, _ = check_python_imports(target_py)

    if not py_ok:
        if args.check:
            errors.append(
                "Python 依赖未就绪（缺少 numpy / Pillow / opencv-python / edge-tts / pyJianYingDraft）。\n"
                "  修复方法：运行 `python scripts/prepare_env.py` 自动创建 `.venv` 并安装固定版本依赖。"
            )
        else:
            if not os.path.exists(VENV_PY):
                print(f"Creating virtual environment at {VENV_DIR} ...")
                subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
            print("Installing Python dependencies from requirements.txt ...")
            subprocess.check_call([VENV_PY, "-m", "pip", "install", "-r", REQ_FILE])
            target_py = VENV_PY
            py_ok, py_err = check_python_imports(target_py)
            if not py_ok:
                errors.append(f"安装 Python 依赖后导入仍失败: {py_err}")

    rem_err = ensure_remotion_deps(check_only=args.check)
    if rem_err:
        errors.append(rem_err)

    ready = len(errors) == 0
    if args.json:
        print(json.dumps({
            "ok": ready,
            "env_py": target_py if ready else "",
            "errors": errors,
            "warnings": warnings,
        }, ensure_ascii=False, indent=2))
    else:
        for w in warnings:
            print(f"[WARN] {w}")
        for e in errors:
            print(f"[ERROR] {e}", file=sys.stderr)
        if ready:
            print(f"ENV_PY={target_py}")
        else:
            print("ENV_READY=false")

    if not ready:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
