---
name: ecom-tvc-studio
description: 高定电商短视频创意、声音设计与剪映可编辑交付引擎（v3.0）：融合 Video ShotCraft 镜头/声音配方、Emil 动效与排版审查及 Remotion 确定性渲染；支持素材哈希入库与事实核对、同脚本三套视觉方向关键帧比稿、免费/本地离线多音色试听与逐句定轴、统一毫秒级音画事件编译、人声闪避 BGM 与双偏移对齐音效、即梦防比例失真分镜卡、分段缓存增量重渲、事务撤销及 Windows/macOS 剪映专业版多轨可编辑草稿导出。
---

# ecom-tvc-studio v3.0（创意比稿 · 精细配音混音 · 剪映多轨可编辑交付工作流）

本仓库通过 **聊天 Agent + JSON CLI (`cli.py`) + Remotion 确定性渲染后端 (`renderer_remotion`) + Web 审片台 (`http://127.0.0.1:18765`)** 协同完成 9:16 竖屏电商短视频生产。

---

## 环境准备与 CLI 约定

在仓库根目录使用内置虚拟环境执行所有命令（请勿写死个人本机绝对路径）：

```powershell
# 检查或一键初始化 Python .venv + Remotion 渲染依赖
python scripts/prepare_env.py

# 查看完整命令帮助与硬件/依赖诊断
.\.venv\Scripts\python.exe cli.py --help
.\.venv\Scripts\python.exe cli.py doctor
```

---

## 核心铁律（Agent 必须严格遵守）

1. **事实隔离与官方包装零篡改**：
   - 先逐张读取用户提供的真实资料图（`assets inspect` / `assets import`），区分**已核实事实**（品名、注册证/备案号、规格、适用范围）与**待确认缺项**（如物理厘米尺寸、特定部件实拍参照图），严禁套用仓库内置示例项目的卖点或文号。
   - 官方产品图原样保存在 `assets/official/`，透明裁边派生图单独记录在 `assets/derived/`，严禁让生图模型重绘涂改包装上的注册文号与品牌字样。
2. **同脚本三套视觉方向真实关键帧比稿**：
   - 先对齐一份合规脚本草案，调用 `directions render` 实际渲染 **3 套构图与视觉语言实质不同的方案 × 每套 3 张 `1080×1920` 关键画面**（严禁只换背景色或拿不可复现的 AI 海报冒充可制作方案）。
   - 应用 Emil 动效与排版审查规则（父容器静止仅子胶囊错落入场、字号对比与产品保护区避让）；`directions select` 切换方案绝不改动已确认台词。
3. **诚实配音评测、同句三音色试听与局部单句重做**：
   - 运行 `voice audition` 输出响度对齐的三音色试听 WAV（默认含免费 `edge-tts` 与本地离线 `sherpa-onnx` 对照），如实声明提供方能力（不支持情绪旋钮绝不虚标）。
   - `voice build` 以 `+0%` 自然语速逐句合成并记录静音裁剪量与 `WordBoundary`；后续修改单句使用 `voice update-line` 仅重做该句并报告时长变化，**严禁静默倍速拉伸整条音轨**（超预算时返回明确取舍选项交用户决定）。
4. **统一事件表与双偏移音画同步**：
   - 字幕重点词高亮、卡片/核验框动效与拟音统一由 `events compile` 编译自同一份 `events.json`（支持同名重复词 `occurrence`、跨词关键词与人工毫秒覆盖；未匹配锚点显式告警，绝不静默落回句首）。
   - 声音方案（`sound plan` / `sound render`）分别核验 BGM 与 SFX 来源许可、SHA-256 与 `sync_anchor_ms`，执行口播段 BGM 自动闪避、连发音效交替递减与 `-1.0 dBFS` 防削波保护；纯声音修订（`sound revise`）不触发任何视频帧重渲。
5. **两阶段样片、双质检图强制自检与诚实审片边界**：
   - 先提供清晰标注占位状态的节奏样片（`preview --mode placeholder`），素材入库诊断后输出完整低清样片（`preview --mode lowres`）并运行 `review collect`。
   - Agent 必须用 `read_file` 亲自检查 `out/preview_9x16.jpg` 与 `out/preview_transitions_9x16.jpg`（核验无切点闪白、无重影、无字幕遮挡）；向用户汇报时明确区分**程序客观核验通过项**与**需真耳/真眼确认的主观项**。
6. **干净底片与安全剪映草稿交付**：
   - 导出剪映前先渲染 `render --mode plate`（剥离对白字幕与音轨、保留镜头内装饰动效），再运行 `export jianying` 按 `Timerange(f2us(f0), f2us(f1) - f2us(f0))` 切分独立分镜轨、原生中文可编辑字幕轨、分句配音轨、BGM 轨与分道音效轨。
   - 安装进本机剪映（`--install`）前自动检测剪映已退出、备份 `root_meta_info.json`，并始终使用**全新唯一草稿名**，绝不覆盖用户既有草稿。

---

## 标准 CLI 工作流速查

```powershell
# 1. 环境体检、建项与素材哈希入库
.\.venv\Scripts\python.exe cli.py doctor
.\.venv\Scripts\python.exe cli.py project init-v3 --id <project_id> --name "<产品名称>" --category medical_device --fps 24 --duration 35
.\.venv\Scripts\python.exe cli.py assets import --project <project_id> --path "<官方图片目录>" --role official_packshot

# 2. 三套视觉方向校验、9 张关键帧渲染与方向锁定
.\.venv\Scripts\python.exe cli.py directions validate --spec-file "<spec_input.json>"
.\.venv\Scripts\python.exe cli.py directions render --project <project_id> --spec-file "<spec_input.json>" --box-3q <ast_id> --box-front <ast_id> --pouch <ast_id>
.\.venv\Scripts\python.exe cli.py directions select --project <project_id> --direction dir_editorial

# 3. 三音色试听、全片逐句定轴与单句局部更新
.\.venv\Scripts\python.exe cli.py voice audition --project <project_id> --text "<代表句>"
.\.venv\Scripts\python.exe cli.py voice build --project <project_id> --provider edge-tts --voice-id zh-CN-XiaoyiNeural
.\.venv\Scripts\python.exe cli.py voice update-line --project <project_id> --scene s03 --text "<修改后台词>"

# 4. 统一事件编译、音画校准验证、整片混音与声音局部微调
.\.venv\Scripts\python.exe cli.py events compile --project <project_id> --regenerate-defaults
.\.venv\Scripts\python.exe cli.py events calibrate --project <project_id>
.\.venv\Scripts\python.exe cli.py sound plan --project <project_id>
.\.venv\Scripts\python.exe cli.py sound render --project <project_id>
.\.venv\Scripts\python.exe cli.py sound revise --project <project_id> --bgm-delta-db -2.0

# 5. 分镜提示词卡、两阶段样片、自动化质检与 Web 看片台
.\.venv\Scripts\python.exe cli.py shots cards --project <project_id>
.\.venv\Scripts\python.exe cli.py preview --project <project_id> --mode placeholder
.\.venv\Scripts\python.exe cli.py preview --project <project_id> --mode lowres
.\.venv\Scripts\python.exe cli.py review collect --project <project_id>
.\.venv\Scripts\python.exe cli.py studio --port 18765

# 6. 高清成片、干净底片、剪映多轨可编辑工程与正式交付包（及旧项目安全迁移/撤销）
.\.venv\Scripts\python.exe cli.py render --project <project_id> --mode hd
.\.venv\Scripts\python.exe cli.py render --project <project_id> --mode plate
.\.venv\Scripts\python.exe cli.py export jianying --project <project_id> --draft-name "<唯一草稿名>" --install
.\.venv\Scripts\python.exe cli.py export deliverables --project <project_id>
.\.venv\Scripts\python.exe cli.py project undo --project <project_id>
.\.venv\Scripts\python.exe cli.py project migrate --project sanjin-antang --dry-run
```
