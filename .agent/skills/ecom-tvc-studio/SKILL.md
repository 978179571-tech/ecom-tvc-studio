---
name: ecom-tvc-studio
description: 高定电商主图与短视频 AI 编导引擎（2.3）：面向医疗器械/蓝帽滋补、功能性食品、功效护肤与通用电商，内置开机对齐（含目标时长/口播简称/手持实拍比例图/音色选择）、先出极简纯台词表+多音字预警、独立防比例失真两段式提示词模块（prompt-studio）、56px 单行白字黑边+亮金/红重点词高亮、竖屏原生 1080x1920 切帧与超长素材 12 帧密集抽帧选段（inspect-clip）、转场自然混搭与双图边界自检。
---

# ecom-tvc-studio 2.3（黄金三关 · 高定电商视频生产工作流）

本引擎位于 `D:\CCJ\github\ecom-tvc-studio`，遵循 **「先对齐再动笔 ➔ 先定纯台词与音色再出两段提示词 ➔ 智能选段入库、双图自检与极速重渲」** 理念。

---

## 环境解释器约定（所有命令必须使用内置虚拟环境）

```powershell
Set-Location "D:\CCJ\github\ecom-tvc-studio"
.\.venv\Scripts\python.exe cli.py --help
```

---

## 核心铁律（Agent 必须严格遵守）

1. **开机极简前置对齐（严禁未对齐就自说自话出长文）**：
   - 拿到产品事实库与参考片后，先做快速拉片（`analyze-ref`），**在写脚本之前**，先一次性向用户确认以下要点：
     1. **投放平台与画幅**：9:16 普通商品 / 淘宝超短视频 / 抖音挂车 / 小红书种草？
     2. **画面形态与参考片**：纯复刻参考片、真人面对镜头口播，还是纯实拍/3D 混剪？
     3. **挂件与底条需求**：是否要左上角 Logo / 底部常驻产品资质卡 / 底部法规声明条？（**全部默认关闭**，明确需要才开）
     4. **时长节奏与口播简称**：紧贴参考片时长（±15% 内短促节奏），还是允许 50–60 秒讲透细节？口播品名用全称还是更顺口的简称？
     5. **已有素材与实拍比例图**：是否全新生成？工作区**是否已有带人手/水杯等参照物的实拍图**（若只有纯白底图，先提醒补 1–2 张手持照以防比例失真）？
     6. **配音音色**：前置提供免费 `edge-tts` 音色试听挑选（如晓晓/云扬/云希/晓伊），或由用户导入外部真人感配音（剪映/豆包/MiniMax）。
2. **先出极简纯台词表 + 多音字预警（确认后再配音）**：
   - 对齐开机问题后，**先发一版精简的纯台词表**（每镜画面动作 + 对应短句），让用户 30 秒内确认节奏与字句；
   - 运行 `cli.py check --project <项目ID>` 自动扫描广告法违禁词与 **TTS 多音字高危词**（如「成长期」「长身体」「调理」「重要」等），发现即提前替换或试听确认；
   - 确认台词与音色后再运行 `cli.py build-vo` 以 `+0%` 原速生成语音并反推精确秒数。
3. **独立防比例失真两段式提示词模块（`prompt-studio`）**：
   - 含产品的镜头一律走 **「① 首帧生图（清晰包装图 + 手持实拍比例图 + 物理尺寸锚点）➔ ② 图生视频 I2V（只写自然动作与运镜）」** 两段式流程，彻底杜绝白底图直生视频导致的比例失真与中文乱码；
   - 独立模块既可整项目调用，也可脱离主流程单独给任意单镜出提示词或做风控自检（防小物体放大词「大圆片/厚实」与海外平台儿童风控词「年龄+身体/能量」）：
     ```powershell
     .\.venv\Scripts\python.exe cli.py prompt-studio --project <项目ID> --size "高约10厘米掌心小盒，单手可握"
     .\.venv\Scripts\python.exe cli.py prompt-studio --product "<产品名>" --scene "<画面描述>" --size "<物理锚点>" --duration 5
     .\.venv\Scripts\python.exe cli.py prompt-studio --lint-text "<待检提示词>"
     ```
4. **默认精致单行大字幕（`56px` + 重点词亮金/红放大强调）**：
   - 全屏模式默认使用 **`clean_bold` + `sub_font_size: 56` + `sub_bottom: 220`**（纯白字体 + 比例黑描边，单行 `≤ 11` 汉字零折行）；
   - 每镜必须同步配置 **`sub_keywords`（卖点词亮金 `#FFE066` 放大）** 与 **`sub_warn_keywords`（痛点词珊瑚红 `#FF6B57` 放大）**（模板同时兜底兼容 `highlight`）；
   - **底部法规声明条（`compliance_footer`）、Logo、底卡、角标、引导箭头全部默认关闭**，需要时按需开启；
   - **音频默认纯净人声**：`enable_vo=True`，`enable_bgm=False`，`enable_sfx=False`。
5. **竖屏原生 1080×1920 入库 + 超长素材自动选高光（`inspect-clip`）+ 自然转场**：
   - `cli.py ingest-video` 默认已自动识别竖屏全屏项目与竖屏素材，原生按 **`1080×1920`** 切帧（不再误裁成 1280×720）；
   - 凡是 **素材时长 > 该镜口播时长 + 1.5s**，入库前必须运行 `cli.py inspect-clip --file "<视频>" --project <项目ID>` 拉出 12 帧带时间戳密集图条，由 Agent 主动选出最鲜活、无穿模、无僵硬开头的最佳 `--trim-start` 黄金入点；
   - 转场告别全片单一 `dissolve`：连续动作镜优先利落硬切 `none`，生活衔接用轻柔 `dissolve`，大章节转折按需用 `optical_flash` / 轻推，让节奏更自然灵动。
6. **转场防闪帧与双预览图强制自检**：
   - 运行 `cli.py preview` 输出 **`preview_9x16.jpg`** 与 **`preview_transitions_9x16.jpg`**，Agent 必须用 `read_file` 两张都复核无误后，再交付用户确认出片。

---

## 标准「黄金三关」人机协作流程

### 【第一关 · 开机对齐 ➔ 纯台词确认 ➔ 原速定轴与两段式提示词】
```powershell
Set-Location "D:\CCJ\github\ecom-tvc-studio"
.\.venv\Scripts\python.exe cli.py init --id <项目ID> --name "<产品名称>" --category <medical_device|blue_hat|functional_food|skincare|general> --mode ref_frame
.\.venv\Scripts\python.exe cli.py analyze-ref --video "<参考视频.mp4>" --project <项目ID> --extract-audio
```
1. 读图拆解 `out/_ref/ref_storyboard.jpg` 后发出开机对齐问题；
2. **先发极简纯台词表** + 音色选项确认；
3. 确认后运行合规/多音字校验、原速配音定轴与 `prompt-studio`：
   ```powershell
   .\.venv\Scripts\python.exe cli.py check --project <项目ID>
   .\.venv\Scripts\python.exe cli.py build-vo --project <项目ID> --voice <选定音色>
   .\.venv\Scripts\python.exe cli.py prompt-studio --project <项目ID> --size "<实拍物理尺寸锚点>"
   ```
   **⏸ 关卡 ① 对齐**：交付《精确分镜表 + 两段式防失真提示词》。

### 【第二关 · 审片选段、自动挑高光入库与双预览自检】
```powershell
.\.venv\Scripts\python.exe cli.py audit-lib --dir "<AI素材库路径>" --project <项目ID>
.\.venv\Scripts\python.exe cli.py inspect-clip --file "<超长素材.mp4>" --project <项目ID>
.\.venv\Scripts\python.exe cli.py ingest-video --project <项目ID> --slot s01 --file "<视频路径>" --trim-start <最佳入点> --loop-tail auto
.\.venv\Scripts\python.exe cli.py preview --project <项目ID> --ratio 9x16
```
Agent 必须用 `read_file` 复核 `preview_9x16.jpg` 与 `preview_transitions_9x16.jpg`，确认 `56px` 字幕与重点词高亮无误、无误裁、零闪帧。
**⏸ 关卡 ② 对齐**：向用户展示预览长图确认出片。

### 【第三关 · 分段极速重渲与双件套标准交付】
```powershell
.\.venv\Scripts\python.exe cli.py render --project <项目ID> --ratio 9x16 --out "<工作区目录>\<产品名>_成片_9x16.mp4"
```
在用户工作区交付：**高清最终成片 MP4 + 全镜实装高清预览长图 JPG**。

---

## 本地免费音效库与一句话反馈（按需开启）
- 默认 `enable_sfx: false`；仅当用户主动需要音效时开启，支持 `cli.py sfx-sync` 同步 19 条 Mixkit 免费商用库，并用 `cli.py sfx-feedback --project <项目ID> --text "<自然语言反馈>"` 一句话调优。
