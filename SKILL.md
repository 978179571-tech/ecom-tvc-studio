---
name: ecom-tvc-studio
description: 高定电商主图与短视频 AI 编导引擎（2.1）：面向医疗器械/蓝帽滋补、功能性食品、功效护肤与通用电商，内置开机极简5问前置对齐、像素级参考片版式拆解、+0%原速配音与<=11字单行白字黑边字幕、素材库标清预警与严选打回、Logo/单外盒自动裁边去底、转场防闪帧与边界抽帧自检及单镜秒级增量重渲。
---

# ecom-tvc-studio 2.1（黄金三关 · 高定电商视频生产工作流）

本引擎位于 `D:\CCJ\github\ecom-tvc-studio`，遵循 **「先对齐 5 问再动笔 ➔ 原速定轴与导演级提示词 ➔ 严选入库、边界自检与极速重渲」** 理念，默认**不限制视频总时长**，一律以把产品卖点讲透、`+0%` 自然沉稳语速与舒适气口为准。

---

## 环境解释器约定（所有命令必须使用内置虚拟环境）

```powershell
Set-Location "D:\CCJ\github\ecom-tvc-studio"
.\.venv\Scripts\python.exe cli.py --help
```

---

## 核心铁律（Agent 必须严格遵守）

1. **开机极简 5 问前置对齐（严禁未对齐就自说自话出长文）**：
   - 拿到产品事实库与参考片后，先做快速拉片（`analyze-ref`），**在写完整脚本和提示词之前**，先一次性向用户确认以下 5 项：
     1. **投放平台**：淘宝超短视频 / 抖音挂车 / 小红书种草？（淘宝/挂车可开启结尾左下角 `cta_arrow: "finale_only"`）
     2. **画面形态**：真人面对镜头口播讲解，还是纯实拍/3D 场景混剪？
     3. **挂件需求**：是否要左上角品牌 Logo？是否要底部常驻产品+资质卡？
     4. **钩子策略**：前 5–10 秒尽量沿用参考片高转化原话/结构（仅做合规微调），还是完全原创重写？
     5. **已有素材**：工作区 `AI素材库` 里的旧素材是否复用，还是全新生成？
2. **默认简洁单行大字幕（`clean_bold` 为默认基准）**：
   - 除非用户主动要求特效花字，全片默认使用 **`clean_bold`**（`68px` 纯白字体 + 黑色粗描边 + 痛点词警示红放大 / 卖点词亮金放大）；
   - `build-vo` 底层自动将每条 `sub_cues` 严格切分至 **`≤ 11 汉字`**，CSS 锁死 `white-space: nowrap` + 超宽自动微缩兜底，**绝不允许出现单字折行**；全屏带底卡模式默认字幕位置 `sub_bottom: 525`。
3. **视觉挂件克制原则与自动预处理**：
   - **右上角黑底数据角标（`counter_badge`）**：**默认关闭**，禁止 Agent 擅自堆砌；
   - **底部常驻产品与资质卡（`footer_card`）**：**默认不添加**，等用户明确要求时再加（批文原文由用户提供）；开启时默认放**单外盒**，模板按 4/5/6 行自动适配字号防裁切；
   - **结尾左下角引导箭头（`cta_arrow`）**：默认关闭；淘宝超短视频/挂车模式设为 `"finale_only"`（仅在最后一镜弹出，前中段画面保持干净）；
   - **素材自动预处理**：收到用户品牌 Logo 或产品盒图后，使用 `cli.py prep-asset --project <项目ID> --role <logo|box> --file "<图路径>"`，自动裁切 Logo 透明边距或无损去除产品图纯黑/纯白底。
4. **原速音频先行与纯净人声默认策略（Audio-First，严禁二次倍速赶拍）**：
   - 确认脚本后，**必须在出视频提示词之前**先运行 `cli.py build-vo --project <项目ID>`，以 `+0%` 标准自然播音原速生成语音，提取 `WordBoundary` 词级毫秒时间戳并自动反推每镜精确秒数与建议生视频时长（`5s` 或 `10s`）；
   - **默认音频开关**：`enable_vo=True`（开启配音），`enable_bgm=False`（默认关闭背景音乐），`enable_sfx=False`（默认关闭内置合成音效），输出纯净人声，需要加 BGM 或音效时再按需开启。
5. **中文包装真品亮相必做动态视频 + `AI素材库` 严选与标清预警**：
   - 产品出场镜头严禁只放静态图缩放充数，默认指导用户上传 `产品事实库` 原图开启即梦/可灵「多图主体参考」；
   - 运行 `cli.py audit-lib --dir "<AI素材库>" --project <项目ID>` 并用 `read_file` 逐条审片：若触发**短边 `< 720px` 标清预警**，主动提醒用户在平台导出 1080P 超清版；若发现比例错误、穿模或包装字糊，主动指出并附优化版提示词打回重跑。
6. **转场防闪帧与边界帧强制自检**：
   - 模板底层已将转场期间上一镜帧号锁死在 `prevDur` 以内，彻底杜绝叠化越界闪出废帧；
   - 运行 `cli.py preview` 会同步输出 **`preview_9x16.jpg`（每镜中段图）** 与 **`preview_transitions_9x16.jpg`（每个切镜点前/中/后转场边界图）**，Agent 必须用 `read_file` 两张都复核无误后，再交付用户确认出片。

---

## 标准「黄金三关」人机协作流程

### 【第一关 · 开机 5 问对齐、脚本定轴与导演级提示词】
1. **初始化、拉片与开机 5 问**：
   ```powershell
   Set-Location "D:\CCJ\github\ecom-tvc-studio"
   .\.venv\Scripts\python.exe cli.py init --id <项目ID> --name "<产品名称>" --category <medical_device|blue_hat|functional_food|skincare|general> --mode ref_frame
   .\.venv\Scripts\python.exe cli.py analyze-ref --video "<参考视频.mp4>" --project <项目ID> --extract-audio
   ```
   读图拆解 `out/_ref/ref_storyboard.jpg` 后，先向用户发出 **开机极简 5 问** 对齐方向。
2. **合规校验 + 原速配音定轴 + 导演提示词生成**：
   ```powershell
   .\.venv\Scripts\python.exe cli.py check --project <项目ID>
   .\.venv\Scripts\python.exe cli.py build-vo --project <项目ID>
   .\.venv\Scripts\python.exe cli.py prompts --project <项目ID>
   ```
   **⏸ 关卡 ① 对齐**：将《分镜表（含原速精确秒数）+ 版式契约 + 分段导演级带参提示词》发给用户确认。

---

### 【第二关 · 审片选段、挂件预处理与双预览自检】
1. **素材库全量体检、挂件预处理与切帧入库**：
   ```powershell
   .\.venv\Scripts\python.exe cli.py audit-lib --dir "<AI素材库路径>" --project <项目ID>
   .\.venv\Scripts\python.exe cli.py prep-asset --project <项目ID> --role logo --file "<品牌Logo.png>"
   .\.venv\Scripts\python.exe cli.py ingest-video --project <项目ID> --slot s01 --file "<视频路径>" --loop-tail auto
   ```
2. **生成实装预览长图 + 转场边界自检图（双图必看）**：
   ```powershell
   .\.venv\Scripts\python.exe cli.py preview --project <项目ID> --ratio 9x16
   ```
   Agent 必须用 `read_file` 复核 `out/preview_9x16.jpg` 与 `out/preview_transitions_9x16.jpg`，确认单行字幕无折行、挂件对齐、转场零闪帧。
   **⏸ 关卡 ② 对齐**：向用户展示《全镜实装高清预览长图》确认出片。

---

### 【第三关 · 分段极速重渲与双件套标准交付】
```powershell
.\.venv\Scripts\python.exe cli.py render --project <项目ID> --ratio 9x16 --out "<工作区目录>\<产品名>_成片_9x16.mp4"
```
- 渲染完成后 Agent 必须复核最终 MP4 音画气口，在用户项目工作区干净交付：
  1. **高清最终成片 MP4**
  2. **全镜实装高清预览长图 JPG**

---

## 后续迭代备忘（下次迭代主动提醒用户）
- **独立音效库 / 音效编排 Skill**：待规划一套可复用的电商短视频音效库与触发规范（如 CTA 气泡叮咚、转场 Whoosh、痛点提示音等），本次 2.1 暂不内置，下次迭代时主动提醒用户启动建设。
