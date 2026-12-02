---
name: ecom-tvc-studio
description: 高定电商短视频创意、声音设计与剪映可编辑交付引擎（v3.0）：融合 Video ShotCraft 镜头/声音配方、Emil 动效与排版审查及 Remotion 确定性渲染；支持素材哈希入库与事实核对、同脚本三套视觉方向关键帧比稿、免费/本地离线多音色试听与逐句定轴、统一毫秒级音画事件编译、人声闪避 BGM 与双偏移对齐音效、即梦防比例失真分镜卡、分段缓存增量重渲、事务撤销及 Windows/macOS 剪映专业版多轨可编辑草稿导出。
---

# ecom-tvc-studio v3.0（创意比稿 · 精细配音混音 · 剪映多轨可编辑交付工作流）

本仓库通过 **聊天 Agent + JSON CLI (`cli.py`) + Remotion 确定性渲染后端 (`renderer_remotion`) + Web 审片台 (`http://127.0.0.1:18765`)** 协同完成 9:16 竖屏电商短视频生产。完整规范与命令说明请同参仓库根目录 [`SKILL.md`](../../../SKILL.md) 与 [`AGENTS.md`](../../../AGENTS.md)。

## 快速命令准则（使用仓库相对路径虚拟环境）

1. 环境自检与初始化：`python scripts/prepare_env.py` ➔ `.\.venv\Scripts\python.exe cli.py doctor`
2. 建项与真实资料入库：`cli.py project init-v3` ➔ `cli.py assets import`（官方包装原图与抠图分离记录，严禁套用示例项目卖点）
3. 同脚本三套方向比稿：`cli.py directions render`（9 张真实 `1080×1920` 关键帧）➔ 用户确认后 `cli.py directions select`
4. 同句三音色试听与逐句定轴：`cli.py voice audition` ➔ 用户选定后 `cli.py voice build`（单句修改用 `voice update-line`，严禁静默倍速拉伸）
5. 统一事件与整片声音方案：`cli.py events compile` ➔ `cli.py sound plan` ➔ `cli.py sound render`（人声自动闪避、双偏移对齐、`-1.0 dBFS` 防削波）
6. 两阶段样片与双质检图：`cli.py shots cards` ➔ `cli.py preview --mode placeholder` ➔ `cli.py preview --mode lowres` ➔ `cli.py review collect`（必读 `preview_9x16.jpg` 与 `preview_transitions_9x16.jpg`）
7. 正式高清与剪映可编辑工程交付：`cli.py render --mode hd` ➔ `cli.py render --mode plate` ➔ `cli.py export jianying --install`（先退出剪映，使用全新唯一草稿名，绝不覆盖用户草稿）➔ `cli.py export deliverables`
