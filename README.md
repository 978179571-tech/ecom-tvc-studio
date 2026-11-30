# ecom-tvc-studio (v2.3)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E.svg)](LICENSE)
[![Aspect Ratio](https://img.shields.io/badge/Output-9%3A16%20%26%2016%3A9-F59E0B)]()
[![Zero Node.js](https://img.shields.io/badge/Node.js-Not%20Required-10B981)]()
[![Agent Skill](https://img.shields.io/badge/AI%20Agent-Skill%20v2.3-8B5CF6)](SKILL.md)

> **高定电商主图 & 短视频 AI 编导工作台（Agent Skill v2.3 + 独立防比例失真提示词模块 + 分段极速重渲引擎）**
>
> 面向 **医疗器械 / 蓝帽滋补 / 功能性食品 / 功效护肤 / 通用电商**：先让 AI 吃进你的 **参考视频** 自动拉片拆解，先出极简纯台词表 + 多音字预警 + 音色挑选，再调用独立 **`prompt-studio`** 模块输出两段式防比例失真提示词（首帧锁比例 ➔ 图生视频 I2V），搭配 **原生 `1080×1920` 切帧 + 12 帧高光选段（`inspect-clip`）+ `56px` 单行白字黑边亮金/红重点词字幕 + 双预览图防闪帧自检**，一键输出 1080P 商用成片。

无需 Node.js、无需复杂前端构建、零付费生图 API 绑定，纯 Python + 本地 Edge/Chrome CDP + FFmpeg 开箱即用。

---

## v2.3 核心升级亮点

- **🎯 独立防比例失真提示词模块（`engine/prompt_studio.py` / `cli.py prompt-studio`）**：
  - 彻底解决纯白底图直生视频导致的「产品比例失真」「药片放大成饼干」「海外平台儿童风控误杀」三大顽疾；
  - 强制输出 **「① 首帧生图（清晰包装图 + 手持实拍比例图 + 物理尺寸锚点）➔ ② 图生视频 I2V（只写自然动作与运镜）」** 两段式提示词，内置 `lint_prompt` 自动预警；可整项目调用，也可脱离主流程单独给任意单镜出词。
- **🎬 竖屏原生 `1080×1920` 切帧 + 12 帧高光选段（`cli.py inspect-clip`）**：
  - `ingest-video` 自动探测竖屏项目与竖屏素材，原生按 `1080×1920` 切帧，告别误裁；
  - 新增 `inspect-clip` 一键拉出 12 帧带时间戳密集图条，超长素材直接挑出最鲜活无穿模的 `--trim-start` 黄金入点，**不重生成也能靠剪辑救活镜头**。
- **✨ 全屏精致字幕默认基准（`56px` + 亮金/珊瑚红重点词放大强调）**：
  - 默认 `clean_bold` `56px` 白字黑边（`sub_bottom: 220`），单行 `≤ 11` 汉字零折行；
  - 支持 `sub_keywords`（亮金 `#FFE066` 放大）与 `sub_warn_keywords`（珊瑚红 `#FF6B57` 警示放大），并自动兼容 `highlight` 兜底；底部法规蓝条（`compliance_footer`）与挂件全部默认关闭，按需开启。
- **🗣️ 先出极简纯台词表 + TTS 多音字预警 + 音色前置选择**：
  - `cli.py check` 新增 **TTS 多音字高危词预警**（自动拦截提醒「成长期 / 长身体 / 调理 / 重要」等易误读词）；
  - `+0%` 原速纯净人声默认输出（`enable_vo=True, enable_bgm=False, enable_sfx=False`），支持按需开启 19 条 Mixkit 本地免费商用音效库与一句话自然语言调优（`cli.py sfx-feedback`）。

---

## 实战 Demo 效果展示

### Demo 1（v2.3 新增）：黄金搭档 · 钙铁锌咀嚼片（9:16 纯净全屏 · 37.4s 声画 1:1 踩点）

- **配置示例**：[`examples/demo_hjdd_project.json`](examples/demo_hjdd_project.json)
- **特点**：复刻参考片 10 镜节奏、两段式首帧锁比例、12 帧高光选段剪辑、`56px` 单行白字黑边 + 亮金/红重点词强调、零底条无挂件、`+0%` 原速纯净人声。

**全片 10 镜实装高清预览长图（`preview_9x16.jpg`）**

![黄金搭档 9:16 全镜实装预览](examples/demo_hjdd_9x16_storyboard.jpg)

**9 处切镜点前/中/后转场防闪帧自检图（`preview_transitions_9x16.jpg`）**

![黄金搭档 9:16 转场边界自检](examples/demo_hjdd_transitions_9x16.jpg)

---

### Demo 2（经典内置）：三金® 氨糖软骨素葛根胶囊（9:16 + 16:9 双画幅）

**9:16 手机竖屏（三段式信息流 + 逐条递进阅读节奏）**

![三金 9:16 竖屏分镜总览](examples/demo_9x16_storyboard.jpg)

**16:9 京东横屏主图（对称信息卡 + 暖阳实景大牌落版）**

![三金 16:9 横屏分镜总览](examples/demo_16x9_storyboard.jpg)

---

## 快速上手（Windows）

### 环境要求
- **Python 3.10+**
- **FFmpeg**（已加入系统 `PATH`，用于抽帧、拉片、高光选段、混音与封装）
- **Microsoft Edge** 或 **Google Chrome**（用于 Headless CDP 高清逐帧渲染）

### 一键初始化并启动工作台

```powershell
git clone https://github.com/978179571-tech/ecom-tvc-studio.git
cd ecom-tvc-studio

# 1. 自动检查环境并创建 .venv 安装依赖（输出 ENV_PY=<路径>）
python scripts/prepare_env.py

# 2. 启动可视化 Web 工作台（或直接双击 启动工作台.bat）
.\.venv\Scripts\python.exe app.py
```

启动后浏览器访问：**`http://127.0.0.1:18765`**。

---

## 黄金三关 Agent 协作流程（v2.3）

本仓库自带 [`SKILL.md`](SKILL.md)、[`.agent/skills/ecom-tvc-studio/SKILL.md`](.agent/skills/ecom-tvc-studio/SKILL.md)、[`AGENTS.md`](AGENTS.md) 与 [`agents/openai.yaml`](agents/openai.yaml)，可直接接入 **Antigravity / Codex / Claude Code**：

```mermaid
flowchart LR
    A["开机对齐<br/>时长/简称/实拍比例图/音色"] --> B["先出极简纯台词表<br/>+ 合规与多音字预警"]
    B -->|确认台词与音色| C["build-vo 原速定轴<br/>+ prompt-studio 两段提示词"]
    C -->|素材就绪| D["audit-lib 全量体检<br/>+ inspect-clip 12帧选高光"]
    D --> E["ingest-video 原生竖屏入库<br/>+ preview 双图防闪帧自检"]
    E -->|确认预览| F["render 分段缓存极速出片"]
```

---

## Agent CLI 命令速查（`cli.py`）

所有 CLI 命令均输出确定性 JSON，方便 AI Agent 自动化编排：

```powershell
# 1. 建项与参考片拉片
.\.venv\Scripts\python.exe cli.py init --id my-prod --name "产品名称" --category blue_hat --mode ref_frame
.\.venv\Scripts\python.exe cli.py analyze-ref --video path/to/ref.mp4 --project my-prod --extract-audio

# 2. 广告法合规校验 + TTS 多音字高危预警
.\.venv\Scripts\python.exe cli.py check --project my-prod

# 3. Audio-First 原速配音定轴（+0% 词级时间戳自动反推每镜秒数与 <=11 字单行字幕）
.\.venv\Scripts\python.exe cli.py build-vo --project my-prod --voice zh-CN-XiaoxiaoNeural

# 4. 独立防比例失真提示词模块（支持整项目 / 单镜独立调用 / 提示词风控自检）
.\.venv\Scripts\python.exe cli.py prompt-studio --project my-prod --size "高约10厘米掌心小盒，单手可握"
.\.venv\Scripts\python.exe cli.py prompt-studio --product "钙铁锌咀嚼片" --scene "原木桌面手拿小巧外盒" --size "高约10厘米掌心小盒" --duration 5
.\.venv\Scripts\python.exe cli.py prompt-studio --lint-text "待检测提示词文本"

# 5. 素材库全量体检 + 超长素材 12 帧高光选段 + 原生竖屏切帧入库
.\.venv\Scripts\python.exe cli.py audit-lib --dir "path/to/AI素材库" --project my-prod
.\.venv\Scripts\python.exe cli.py inspect-clip --file "path/to/clip.mp4" --project my-prod
.\.venv\Scripts\python.exe cli.py ingest-video --project my-prod --slot s01 --file "path/to/clip.mp4" --trim-start 2.1 --loop-tail auto

# 6. Logo/外盒自动裁边去底（可选）
.\.venv\Scripts\python.exe cli.py prep-asset --project my-prod --role logo --file "logo.png"

# 7. 生成双自检预览图（preview_9x16.jpg + preview_transitions_9x16.jpg）
.\.venv\Scripts\python.exe cli.py preview --project my-prod --ratio 9x16

# 8. 分段缓存极速渲染 1080P MP4
.\.venv\Scripts\python.exe cli.py render --project my-prod --ratio 9x16 --out "成片_9x16.mp4"

# 9. 本地免费商用音效库同步与一句话反馈调优（按需开启 enable_sfx）
.\.venv\Scripts\python.exe cli.py sfx-sync
.\.venv\Scripts\python.exe cli.py sfx-feedback --project my-prod --text "太像游戏了，转场太密，换柔一点的"
```

---

## 目录结构

```text
ecom-tvc-studio/
├── SKILL.md                     # Agent Skill 2.3 入口说明书
├── .agent/skills/ecom-tvc-studio/SKILL.md
├── AGENTS.md                    # AI Agent 协作协议与 CLI 参考
├── cli.py                       # Agent 原生 JSON CLI（15+ 子命令）
├── app.py                       # 轻量 Web 工作台服务（端口 18765）
├── engine/
│   ├── prompt_studio.py         # 【2.3 新增】独立防比例失真两段式提示词与风控自检模块
│   ├── ref_analyzer.py          # 参考视频智能拉片引擎（关键帧网格 + 切点 + 底乐提取）
│   ├── compliance.py            # 多品类广告法合规 + TTS 多音字高危预警引擎
│   ├── prompt_builder.py        # 通用分镜提示词生成器
│   ├── renderer.py              # CDP + FFmpeg 分段增量渲染 + 12 帧 inspect-clip + 双图预览
│   ├── audio_mixer.py           # +0% 原速 WordBoundary 配音定轴 + 音轨混音引擎
│   ├── sfx_library.py           # 本地 19 条 Mixkit 免费商用音效同步管理
│   ├── sfx_engine.py            # 按镜头事件选材与一句话自然语言反馈调优引擎
│   └── srt_sync.py              # SRT 字幕解析与动态分镜对齐引擎
├── templates/
│   ├── ref_frame_studio.html    # 9:16 全屏 / 三段式高定渲染模板（56px + 重点词高亮 + 防闪帧）
│   ├── dynamic_studio.html      # 通用自由分镜积木引擎
│   ├── tvc_16x9.html            # 内置三金 Demo 16:9 精修模板
│   └── tvc_9x16.html            # 内置三金 Demo 9:16 精修模板
├── examples/
│   ├── demo_hjdd_9x16_storyboard.jpg   # 【2.3 新增】黄金搭档 9:16 全镜实装预览
│   ├── demo_hjdd_transitions_9x16.jpg  # 【2.3 新增】黄金搭档 9 处转场防闪帧自检图
│   ├── demo_hjdd_project.json          # 【2.3 新增】黄金搭档 2.3 配置示例
│   ├── demo_9x16_storyboard.jpg        # 三金 9:16 分镜示例
│   ├── demo_16x9_storyboard.jpg        # 三金 16:9 分镜示例
│   └── sample_sanjin.srt               # SRT 字幕对齐示例
├── sfx_library/manifest.json    # Mixkit 免费商用音效清单（原始音频 gitignored）
├── tests/test_sfx_engine.py     # 音效引擎单元测试
└── projects/sanjin-antang/      # 内置可运行商业 Demo
```

---

## License

MIT License. See [LICENSE](LICENSE).
