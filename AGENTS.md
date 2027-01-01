# AGENTS.md — Tornos 走心机全系列（GT26 / XT32 / GT32 / XT16）

本仓库（单一 **`tornos`** 分支，已整合原 `GT26` / `XT32` 分支）用于 **Tornos（托纳斯）** 全系列走心机的跨机型与单机型学习笔记、跟学资料、工艺规划、NC 编程与程序审计。`master` 分支仍用于津上（Tsugami）及通用 CNC 资料，不要混改。

## 技能入口与路由（`.agents/skills/`，共 34 个）

遇到 `GT26` 或 `XT32` 相关问题时，先按机型选用对应技能包（`GT32` / `XT16` 目前无原厂手册技能包，以车间实操记录与现场核对为准）。

### Tornos Swiss GT 26 III（17 个 `gt26-*` 技能，双通道 `+A/+B`、G 代码系统 C）

优先调用入口技能 `gt26-manual`，或按主题直接调用下列 16 个专题技能：

- **总入口/索引**：`gt26-manual`（三本原厂手册章节定位、页码核对、跟学路线）
- **工艺编程与审计**：`gt26-pro-prog`（全流程工艺、双通道 `+A/+B` 编程与 `audit_gt26_program.py` 审计）
- **编程/代码/循环/宏**：`gt26-prog`（G 代码系统 C、双通道骨架、变量）、`gt26-sync`（M 代码、`M9000–M9xxx` 等待、`M140–M159` 同步、`M45–M48/M600–M617` 高压阀）、`gt26-macros`（`G800–G949`）、`gt26-macros-adv`（`G954–G990`）、`gt26-machining`（标准加工循环与官方实例）
- **操作/装调/量产**：`gt26-operation`（面板与 T-MI）、`gt26-workholding`（棒料、夹头、导套、推出器）、`gt26-tooling`（刀台分区、刀座、B II 轴配置）、`gt26-offsets`（对刀、几何测量、Wear）、`gt26-production`（传输、启停、手轮校验）
- **安全/规格/选配/维保/电路**：`gt26-safety`、`gt26-specs`、`gt26-options`、`gt26-maintenance`、`gt26-circuits`

### Tornos Swiss XT32（17 个 `xt32-*` 技能，8/9 轴、3 通道 `+A/+B/+C`、G 代码系统 C）

优先调用入口技能 `xt32-manual`，或按主题直接调用下列 16 个专题技能：

- **总入口/索引**：`xt32-manual`（三本原厂手册章节定位、页码核对、跟学路线）
- **工艺编程与审计**：`xt32-pro-prog`（全流程工艺、3 通道 `+A/+B/+C` 编程与 `audit_xt32_program.py` 审计）
- **编程/代码/循环/宏**：`xt32-prog`（G 代码系统 C、3 通道骨架、变量）、`xt32-sync`（M 代码、`M9000 P123` 等待、`M330–M363` 同步、`M531/532`）、`xt32-macros`（`G800–G939`）、`xt32-macros-adv`（`G954–G990`）、`xt32-machining`（标准加工循环与官方实例）
- **操作/装调/量产**：`xt32-operation`（面板与 T-MI）、`xt32-workholding`（棒料、夹头、导套、收集器）、`xt32-tooling`（刀台分区、刀座、皮带轮）、`xt32-offsets`（对刀、几何测量、WEAR）、`xt32-production`（传输、启停、手轮校验）
- **安全/规格/选配/维保/电路**：`xt32-safety`、`xt32-specs`、`xt32-options`、`xt32-maintenance`、`xt32-circuits`

## 云端 / 手机 Remote Agents 模式规则

- **手册节选 PDF 存放位置**：原厂手册节选 PDF（`manual-excerpt.pdf`）集中存放在私有仓库 `Tigersue/cnc-manuals-private/skills/`，不在本公开仓库中。会话开始时若 `.agents/skills/<skill>/assets/manual-excerpt.pdf` 不存在，先运行 `bash tools/sync-manuals.sh` 自动查找并软链接全部 32 个 PDF。
- **有 PDF 时必须核图**：当 `assets/manual-excerpt.pdf` 存在时，涉及**图、表、正负号、通道并列排版或界面截图**的结论，一律用 `python3 .agents/skills/<skill>/scripts/manual.py render <doc:page> --out /tmp/<name>.png` 核图。
- **同步失败时的降级方式**：若私有仓库未关联或无权限导致 `manual-excerpt.pdf` 不存在，则退回使用 `python3 .agents/skills/<skill>/scripts/manual.py search|show` 或阅读 `references/manual-text.md` 与 `references/index.md`，并在回答中明确注明：**“未核图，请回电脑端用 `render` 核对。”**
- **严禁提交私有资料与产品代码**：严禁向本公开仓库提交任何原厂手册 PDF、`manual-excerpt.pdf`、从手册导出的原页图片/PDF、临时克隆目录 `.manuals/`、本地构建产物 `output/`，以及**任何工件产品实机代码**。全部 Tornos 工件产品程序与中文详注统一存放在私有仓库 `Tigersue/cnc-manuals-private/programs/<机型>/<程序号_零件名>/`。

## Git 协作规范

- 只在 **`tornos`** 分支工作、提交并 `git push origin tornos`；**不要**修改或推送 `master` 分支（原 `GT26` / `XT32` 分支已合并退役）。
- 提交信息格式沿用：`docs(tornos): ...` / `feat(tornos): ...` / `chore(tornos): ...` / `refactor(tornos): ...`。
- 新增或整理知识文档时，顶部引用块首行统一标注 `> - **适用机型**：...`，并同步登记到根目录 [README.md](README.md) 索引表。
- **手稿折叠对照约定**：根据手写笔记或现场实拍图整理公开文档时，默认将对应原始手稿转正、去 EXIF 并局部脱敏（遮蔽产品名、公司标识、内部金额阈值等；含原厂手册原页/例图的印刷件不进公开仓），以 `<details>` 折叠块（`</summary>` 后与 `</details>` 前均留空行）嵌入对应小节方便回忆对照。
- 手机/电脑衔接：本机使用单一目录跟踪 `tornos` 分支，将全局技能软链接统一指向 `<tornos-dir>/.agents/skills/*`；出门前电脑 `git push` → 手机/云端改完 `push` → 回电脑 `git pull`。

## 工艺与安全红线

- **三方严格防混（GT26 III vs XT32 vs 津上系统 A）**：
  - **严禁套用津上（Tsugami）/ 车床系统 A 的规则**；**严禁把 `M600` 当作等待码**（GT26 等待码为 `M9000–M9xxx`，`M600–M617` 为高压泵阀）。
  - **GT26 III**：双通道 `+A/+B`、可选配 `B II` 轴（`G925`）、高压泵阀 `M45–M48` / `M600–M617`、副主轴 `X4/Y4/Z4/C4`。
  - **XT32**：3 通道 `+A/+B/+C`、等待掩码 `M9000 P123`/`P12`/`P13`/`P23`、无 `B II` 轴（`G925`）、高压泵阀 `M531` / `M532`、3 组按序回零（先 `X1/X2/Z4` → 再 `Y1/Y2/Y4` → 最后 `Z1/Z2(仅9轴)/X4`）。
- 涉及安全联锁、急停、B 轴卡刀手动解锁、电气排查、干切/乳化液等条款时，严禁用于绕过或屏蔽安全保护；电气作业须由合格电工按规执行。
- 编写或审阅程序后，按对应机型运行审计脚本：
  - GT26 双通道：`python3 .agents/skills/gt26-pro-prog/scripts/audit_gt26_program.py audit --program <program_file>`
  - XT32 三通道：`python3 .agents/skills/xt32-pro-prog/scripts/audit_xt32_program.py audit --program <program_file>`
