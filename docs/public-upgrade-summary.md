# `ecom-tvc-studio` v3 架构升级与迁移公开说明（脱敏版）

本文档说明 `feat/creative-audio-studio` 分支完成的 v3 架构升级、上游开源复用、数据契约、旧项目迁移方式与已知边界（不含任何个人本机路径与私有商业素材）。

---

## 1. 解决的核心问题

1. **视觉同质化与重绘篡改风险**：旧版以固定网页模板切帧为主，难以围绕同一脚本快速给出构图实质不同的三套可复现方案；v3 引入 **Video ShotCraft** 镜头配方与 **Emil** 动效/排版审查规则，官方包装原图与透明抠图分离管理，杜绝 AI 生图篡改注册文号。
2. **配音机械感、倍速失真与局部重做成本高**：v3 支持免费神经配音（`edge-tts`）与本地离线商用友好模型（`sherpa-onnx` MeloTTS）同句响度对齐试听；单句修改仅重合成变更句并重算帧边界，绝不静默倍速拉伸整轨音频。
3. **音画事件脱节与声音堆叠遮挡人声**：v3 建立单一 `events.json` 编译表（支持同名重复词 `occurrence`、跨词关键词与人工毫秒覆盖），并通过受控校准片验证 `≤ 1` 帧同步精度；`sound_designer` 实施口播段 BGM 自动闪避、连发交替递减、110Hz 防浑浊高通与 `-1.0 dBFS` 峰值保护。
4. **成片交付后难以在剪映二次精修**：v3 新增 `--mode plate` 干净无字幕底片渲染与 `export jianying` 多轨导出器，在 Windows / macOS 剪映专业版生成独立分镜轨、原生中文可编辑字幕轨、分句配音轨、BGM 轨与分道音效轨。

---

## 2. 实际复用的上游模块与锁定版本

详见 [`integrations/upstream-lock.json`](../integrations/upstream-lock.json) 与 [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)：

- **Video ShotCraft** (`Vincentwei1021/video-shotcraft`, commit `28c4648da7ad101cfdce7dd0576d646dca8dc439`, Apache-2.0)：复用 `ClipCard`/`Polish` 视觉原语、`sfx-source` 10ms 能量峰与活跃窗口分析、§4.6 双偏移同步公式及 `jianying-export` 多轨切段与媒体打包架构。
- **Emil Skills** (`emilkowalski/skills`, commit `cdc447ac47ade70daa931b5134a56f9ba0b26e95`, MIT)：内化父容器静止/子元素错落入场、曲线克制与层级对比审查规则。
- **HyperFrames** (`heygen-com/hyperframes`, commit `f3aad750f96436be8c35e9419951ea3cd3929981` / `0.10.4`, Apache-2.0)：完成 G1 同题初版+修改版双路线基准对比（详见 [`docs/integration-decisions.md`](integration-decisions.md)）。
- **pyJianYingDraft** (`0.3.1`, MIT) 与 **Remotion** (`4.0.484`, Remotion License)。

---

## 3. 旧版项目迁移与回退机制

- **安全副本迁移**：运行 `python cli.py project migrate --project <legacy_id> --dry-run` 可预览字段映射与未自动转换项；去掉 `--dry-run` 后将生成独立的 `<legacy_id>_v3` 新项目副本，**绝不原地覆盖或删除旧版 `v1/v2` 目录**。
- **乐观并发与一键撤销**：所有 v3 写入均校验 `base_revision`，变更前自动写入 `history/snapshots/rev_<NNNN>.json` 与 `history/transactions.jsonl`；运行 `python cli.py project undo --project <id>` 即可恢复上一版配置与资产引用。

---

## 4. 已知边界与使用提示

1. **主观质量需人工最终把关**：自动化 `review collect` 与音频探针可验证帧连续性、切点闪白、音画脉冲残差与峰值防削波，但不能替代真耳听感与人物动作自然度审阅。
2. **剪映单向加密保存特性**：新版剪映专业版打开明文草稿并保存后会自动升级加密（单向转换）；如需通过 CLI 大幅重构时间线，请从源 v3 项目重新导出新的唯一草稿名，不承诺逆向读回剪映内手工修改。
3. **Remotion 商业许可核对**：Remotion 运行时遵循 Remotion License（个人与符合条件的小微团队免费，较大型商业主体请按其官方条款核对授权）。
