# ecom-tvc-studio (v3.0)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Node.js 18+](https://img.shields.io/badge/Node.js-18%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E.svg)](LICENSE)
[![Aspect Ratio](https://img.shields.io/badge/Output-9%3A16%201080x1920-F59E0B)]()
[![Agent Skill](https://img.shields.io/badge/AI%20Agent-Skill%20v3.0-8B5CF6)](SKILL.md)

> **高定电商短视频创意比稿、精细声音设计与剪映多轨可编辑交付工作台（v3.0）**
>
> 面向 **医疗器械 / 蓝帽滋补 / 功能性食品 / 功效护肤 / 通用电商**：由 **聊天 AI Agent** 驱动创意与审片，通过确定性 JSON CLI（`cli.py`）与 **Video ShotCraft + Remotion** 渲染内核协同完成：**素材哈希入库与事实核对 ➔ 同脚本三套视觉方向真实关键帧比稿 ➔ 免费/本地离线多音色试听与逐句定轴 ➔ 统一音画事件编译与受控同步校准 ➔ 口播闪避 BGM 与双偏移拟音 ➔ 即梦两段式分镜卡与返回素材诊断 ➔ 占位/完整两阶段样片看片台 ➔ `1080×1920` 高清成片 + SRT + 独立配音 + Windows/macOS 剪映专业版多轨可编辑工程交付**。

---

## v3.0 核心能力升级

1. **🎨 同脚本三套实质差异视觉方向比稿（`engine/creative_studio.py` + `renderer_remotion/`）**
   - 适配 **Video ShotCraft** 实体电商化镜头配方与 **Emil** 动效/排版审查规则（父容器静止仅子元素错落入场、字号层级与产品保护区避让）；
   - 同一份确认脚本真实渲染 `3 方向 × 3 关键帧 = 9 张 1080×1920 PNG` 与 `3×3` 全景比稿板；切换方向绝不篡改已确认台词，官方包装原图与抠图派生严格分离，零 AI 重绘涂改文号。
2. **🎙️ 免费/本地离线配音评测与局部单句重做（`engine/voice_studio.py`）**
   - 内置免费在线 `edge-tts`、100% 本地离线可商用 `sherpa-onnx`（MeloTTS 中文 ONNX）及系统内置语音对比评测，如实暴露提供方能力表；
   - 按 `(文本, 音色, 引擎版本, 语速, 发音覆盖, 停顿)` 内容寻址缓存，保存静音裁剪偏移与 `WordBoundary`；修改单句仅重做该句并报告时长变化，**绝不静默倍速拉伸音频**。
3. **⚡ 统一毫秒级事件编译与双偏移声音设计（`engine/event_compiler.py` + `engine/sound_designer.py`）**
   - 单一 `events.json` 同时驱动重点词高亮、卡片/矢量核验框动效与拟音（支持同名重复词 `occurrence`、跨词关键词与人工毫秒覆盖，未匹配显式告警）；
   - 内置 24fps H.264+AAC 受控校准片自动实测（闪白帧与脉冲峰残差 `≤ 1` 帧）；
   - 复用 ShotCraft `sfx-source` 波形分析与 Mixkit 免费商用音效库，执行口播段 BGM 自动闪避、连发交替递减、110Hz 防浑浊高通与 `-1.0 dBFS` 防削波保护；纯声音修订零视频帧重渲。
4. **🎬 分镜提示词卡、两阶段样片、事务撤销与旧项目迁移（`T02 / T07 / T08`）**
   - 一镜一卡输出即梦防比例失真双阶段提示词（`out/shot_cards.md`），支持返回视频损坏探针拦截、高光选段与零重生成构图修复追溯；
   - `schema_version = 3` 原子保存、`base_revision` 乐观锁、完整快照 `undo` 一键撤销，并支持旧版 `v1/v2` 项目 `dry-run` 与安全副本迁移；
   - 升级 **Web Studio v3**（`http://127.0.0.1:18765`）：支持占位节奏片 / 完整样片 / 高清成片切换、实时显示 `第 X 镜 (s0X) · MM:SS.s`、点击分镜跳转、三方向与三音色试听对比及历史版本查看。
5. **✂️ 剪映专业版多轨可编辑草稿导出（`engine/jianying_exporter.py`）**
   - 先渲染无对白字幕与音轨的干净底片（`--mode plate`），再按微秒帧边界铁律导出独立 `底片_分镜`、`字幕ZH`、`VO_配音`、`BGM_音乐` 与 `SFX_1..N` 多轨草稿；
   - 自动发现 Windows 剪映专业版（实测 `12.0.x`）配置草稿目录、备份 `root_meta_info.json`、打包自包含 `Resources/` 媒体池，并以全新唯一草稿名安装，绝不覆盖用户既有草稿。

---

## 快速上手

### 环境要求
- **Python 3.10+**
- **Node.js 18+**（用于 `renderer_remotion` 确定性渲染器）
- **FFmpeg & FFprobe**（已加入系统 `PATH`）
- **剪映专业版（可选）**：如需本机直接打开导出的多轨可编辑草稿

### 一键检查与安装依赖

```powershell
git clone https://github.com/978179571-tech/ecom-tvc-studio.git
cd ecom-tvc-studio

# 1. 自动检测系统依赖、创建 .venv 并安装固定版本 Python 与 Remotion 依赖
python scripts/prepare_env.py

# 2. 查看硬件与工具链就绪状态
.\.venv\Scripts\python.exe cli.py doctor

# 3. 启动 Web 审片与交付工作台
.\.venv\Scripts\python.exe app.py
```

启动后浏览器访问：**`http://127.0.0.1:18765`**（旧版 v2 兼容入口保留于 `/legacy`）。

---

## 新版 10 步生产流程与 CLI 速查

```mermaid
flowchart LR
    A["1. 资料入库与事实核对<br/>assets import / facts.json"] --> B["2. 同脚本三方向关键帧<br/>directions render / select"]
    B --> C["3. 三音色试听与全片定轴<br/>voice audition / build"]
    C --> D["4. 事件编译与占位样片<br/>events compile / placeholder"]
    D --> E["5. 即梦分镜卡与素材诊断<br/>shots cards / assets import"]
    E --> F["6. 混音与 G2 完整样片<br/>sound render / lowres + QA"]
    F --> G["7. G3 高清成片与剪映工程<br/>render hd+plate / export jianying"]
```

```powershell
# 创建 v3 项目并导入官方图片/视频素材
.\.venv\Scripts\python.exe cli.py project init-v3 --id my_product_v3 --name "示例产品" --category medical_device --fps 24 --duration 35
.\.venv\Scripts\python.exe cli.py assets import --project my_product_v3 --path "<PATH_TO_PRODUCT_DIR>" --role official_packshot

# 渲染三套视觉方向关键帧并锁定方案
.\.venv\Scripts\python.exe cli.py directions render --project my_product_v3 --spec-file "<PATH_TO_SPEC_JSON>" --box-3q <ast_3q> --box-front <ast_front> --pouch <ast_pouch>
.\.venv\Scripts\python.exe cli.py directions select --project my_product_v3 --direction dir_editorial

# 三音色试听、全片逐句配音定轴与单句局部修改
.\.venv\Scripts\python.exe cli.py voice audition --project my_product_v3 --text "代表试听台词"
.\.venv\Scripts\python.exe cli.py voice build --project my_product_v3 --provider edge-tts --voice-id zh-CN-XiaoyiNeural
.\.venv\Scripts\python.exe cli.py voice update-line --project my_product_v3 --scene s03 --text "单句更新后台词"

# 统一事件编译、音画同步校准、声音混音与局部声音调优
.\.venv\Scripts\python.exe cli.py events compile --project my_product_v3 --regenerate-defaults
.\.venv\Scripts\python.exe cli.py events calibrate --project my_product_v3
.\.venv\Scripts\python.exe cli.py sound plan --project my_product_v3
.\.venv\Scripts\python.exe cli.py sound render --project my_product_v3
.\.venv\Scripts\python.exe cli.py sound revise --project my_product_v3 --bgm-delta-db -2.0

# 输出即梦分镜卡、占位/完整样片与自动化双图质检
.\.venv\Scripts\python.exe cli.py shots cards --project my_product_v3
.\.venv\Scripts\python.exe cli.py preview --project my_product_v3 --mode placeholder
.\.venv\Scripts\python.exe cli.py preview --project my_product_v3 --mode lowres
.\.venv\Scripts\python.exe cli.py review collect --project my_product_v3

# 正式交付：1080x1920 高清 MP4 + 无字幕干净底片 + 剪映多轨草稿 + 交付包核验
.\.venv\Scripts\python.exe cli.py render --project my_product_v3 --mode hd
.\.venv\Scripts\python.exe cli.py render --project my_product_v3 --mode plate
.\.venv\Scripts\python.exe cli.py export jianying --project my_product_v3 --draft-name "示例产品_v3可编辑工程" --install
.\.venv\Scripts\python.exe cli.py export deliverables --project my_product_v3

# 历史撤销与旧版 v1/v2 项目安全副本迁移
.\.venv\Scripts\python.exe cli.py project undo --project my_product_v3
.\.venv\Scripts\python.exe cli.py project migrate --project sanjin-antang --dry-run
```

---

## 上游开源复用与许可说明

- 锁定版本清单见 [`integrations/upstream-lock.json`](integrations/upstream-lock.json)，第三方版权与许可声明见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)，技术对比与架构取舍见 [`docs/integration-decisions.md`](docs/integration-decisions.md) 与 [`docs/performance-baseline.md`](docs/performance-baseline.md)。
- 注意：**Remotion** 运行时遵循 Remotion License（个人与符合条件的小团队免费，商业主体请核对其官方许可条款）。

---

## 自动化测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
