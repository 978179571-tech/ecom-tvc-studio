# 开源能力复用与架构决策记录 (`integration-decisions.md`)

> 更新阶段：T00 / T01（G1 选型前）

## 1. 上游版本与许可证核验结论

| 组件 | 锁定 Commit / 版本 | 代码许可证 | 附加运行时/素材条件 | 接入方式 |
| :--- | :--- | :--- | :--- | :--- |
| **Video ShotCraft** | `28c4648da7ad101cfdce7dd0576d646dca8dc439` | Apache-2.0 | Remotion 运行时受 **Remotion License** 约束（个人及 ≤3 人团队免费，超规模企业需商业授权）；上游 `template/public/audio/` 不纳入通用音效池 | 抽离确定性动效工具（`Polish.tsx`、`Look.tsx`、`ClipCard.tsx`）、适配实体商品镜头卡、复用 `sfx-source.py` 与 `jianying-export/windows_draft.py` |
| **Emil Skills** | `cdc447ac47ade70daa931b5134a56f9ba0b26e95` | MIT | 纯设计工程规范与审查规则，无运行时二进制依赖 | 固化为视觉编排与审片 Checklist（角色分配、禁止双层入场、禁止 `scale(0)`、强 `ease-out` 曲线、克制模糊混合） |
| **HyperFrames** | `f3aad750f96436be8c35e9419951ea3cd3929981` (`0.10.4`) | Apache-2.0 | Node.js ≥22.19 + FFmpeg；GSAP 遵循标准免费商业条款；中文字体若走云端需随附字体文件，本地渲染可显式声明本地字体或开源 CJK 字体 | 项目级安装 CLI，基于 `data-composition-*` + 暂停态 `gsap.timeline({ paused: true })` 逐帧确定性渲染与 `hyperframes check` 版式校验 |

## 2. Emil 设计规则向电商视频的映射筛选

Emil Skills 原始语境偏向高频交互 UI，直接照搬“300ms 内结束”会导致视频过快（与 ShotCraft 审美准则 `R1/R3` 冲突）。因此明确划分适用与豁免边界：

1. **直接采纳（硬约束）**：
   - **角色分级（`choreograph` Step 1）**：每镜只设 **1 个 Lead（产品主体或核心标题）**、1–2 个 Support（卖点胶囊/副标）、Decoration 仅允许透明度变化、背景容器 Static 不做双重位移。
   - **禁止父容器+子元素双层入场（`choreograph` Hard Rule 1）**：卖点胶囊组入场时，外层容器不滑入，仅胶囊自身按非均匀错峰落位。
   - **禁止机械等差错峰（`choreograph` Hard Rule 3）**：多项卖点采用递减或旁白语义间隔，不用死板 `i * 100ms` 匀速节拍。
   - **物理真实感（`STANDARDS.md` Physicality）**：严禁 `scale(0)` 无中生有，实体产品与卡片一律从 `scale(0.92~0.96) + opacity: 0` 起步；入场统一用强减速曲线 `cubic-bezier(0.23, 1, 0.32, 1)` 或 ShotCraft `EASE.out`，禁用 `ease-in` 入场。
   - **GPU 合成属性优先（`STANDARDS.md` Performance）**：仅动画化 `transform`、`opacity` 与必要的 `filter: blur()`（≤18px），禁止逐帧改 `top/left/width/height`。
2. **按视频媒介调整（豁免交互高频时值）**：
   - 放弃 UI 控件“≤300ms”上限，采用营销叙事时值（主动作弧 `0.7–1.1s`，关键落版静止呼吸 `≥1.0s`，对齐 ShotCraft `R1/R3`）。

## 3. T01 同题实验设计（ShotCraft/Remotion vs HyperFrames）

- **统一规格**：`1080×1920`（`9:16` 竖屏）、`24fps`、单样片 `6.5s`（`156` 帧）、静音纯视觉对比。
- **真实素材**：指定产品目录透明抠图外盒（`产品 (8).png`、`产品 (9).png`）与透明抠图内袋（`产品 (1).png`），保持原始长宽比，零 AI 重绘包装。
- **实验文案（严格取自 A 版外盒印刷原文，零虚构数据）**：
  - 品名：`黄金搭档® 医用远红外贴`
  - 注册证：`吉械注准20252090078 · 外用`
  - 核心信息：`促进局部血液循环` / `暖宫 · 产后子宫恢复` / `缓解腹部受寒痛经`
  - 规格：`2贴/袋 × 2袋/盒`
- **两类小样**：
  - **S1（产品主视觉＋卖点图文）**：复用 ShotCraft `blur-slide`（三通道耦合标题显影）+ `element-body-moves / contact-shadow-lift`（双层桌面接触影与环境影随外盒抬升分离）+ `doc-park-left-pill-deal`（主视觉上移稳驻 + 3 条盒面适用范围胶囊 `outBack` 错峰发牌落定 + 1.2s 静止收束）。
  - **S2（真实场景＋产品展示）**：复用 ShotCraft `ClipCard` + `transition-hidden-cut / light-leak-burn`（居家暖护镜头经右上至左下三段色温暖色漏光峰值帧无痕切入桌面外盒+内袋双主体展示）。**因指定目录暂无实景 MP4，本轮 S2 显式标记为「占位节奏草稿 · 待即梦实景视频回填验收」，不计入真实场景最终通过。**
- **同题一句话组合修改要求（v1 → v2）**：
  1. 产品占画面比例适当增加（约 `+14%`），严格保持原始长宽比，且不遮挡产品名称和说明；
  2. 降低次级文字与辅助标签存在感（字重/对比度下调），突出主标题层级，完整保留原始文案；
  3. 产品进入更柔和（拉长减速入场窗、收敛过冲），正文卖点停留更充分（前移落定帧并扩大尾部静止呼吸预算），总时长严格保持 `6.50s`（`156` 帧）。
