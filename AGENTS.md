# AGENTS.md — Tornos Swiss XT32

本仓库（分支 `XT32`）用于 Tornos Swiss XT32（8/9 轴、3 通道、G 代码系统 C）的学习笔记、工艺规划、NC 编程与程序审计。

## 技能入口与路由（`.agents/skills/`）

遇到 XT32 相关问题优先调用入口技能 `xt32-manual`，或按主题直接调用下列 16 个专题技能：

- **总入口/索引**：`xt32-manual`（三本原厂手册章节定位、页码核对、跟学路线）
- **工艺编程与审计**：`xt32-pro-prog`（全流程工艺、3 通道 `+A/+B/+C` 编程与 `audit_xt32_program.py` 审计）
- **编程/代码/循环/宏**：`xt32-prog`（G 代码系统 C、3 通道骨架、变量）、`xt32-sync`（M 代码、`M9000 P123` 等待、`M330–M363` 同步、`M531/532`）、`xt32-macros`（`G800–G939`）、`xt32-macros-adv`（`G954–G990`）、`xt32-machining`（标准加工循环与官方实例）
- **操作/装调/量产**：`xt32-operation`（面板与 T-MI）、`xt32-workholding`（棒料、夹头、导套、收集器）、`xt32-tooling`（刀台分区、刀座、皮带轮）、`xt32-offsets`（对刀、几何测量、WEAR）、`xt32-production`（传输、启停、手轮校验）
- **安全/规格/选配/维保/电路**：`xt32-safety`、`xt32-specs`、`xt32-options`、`xt32-maintenance`、`xt32-circuits`

## 云端 / 手机 Remote Agents 模式规则

- **手册节选 PDF 存放位置**：原厂手册节选 PDF（`manual-excerpt.pdf`）放在私有仓库 `Tigersue/cnc-manuals-private`，不在本公开仓库中。会话开始时若 `.agents/skills/<skill>/assets/manual-excerpt.pdf` 不存在，先运行 `bash tools/sync-manuals.sh` 自动查找并软链接。
- **有 PDF 时必须核图**：当 `assets/manual-excerpt.pdf` 存在时，涉及**图、表、正负号、通道并列排版或界面截图**的结论，一律用 `python3 .agents/skills/<skill>/scripts/manual.py render <doc:page> --out /tmp/<name>.png` 核图。
- **同步失败时的降级方式**：若私有仓库未关联或无权限导致 `manual-excerpt.pdf` 不存在，则退回使用 `python3 .agents/skills/<skill>/scripts/manual.py search|show` 或阅读 `references/manual-text.md` 与 `references/index.md`，并在回答中明确注明：**“未核图，请回电脑端用 `render` 核对。”**
- **严禁提交 PDF 或 `.manuals/`**：严禁向本公开仓库提交任何原厂手册 PDF、`manual-excerpt.pdf`、从手册导出的原页图片/PDF，或临时克隆目录 `.manuals/`。

## Git 协作规范

- 本机目录 `tornosXT32` 对应 **`Tigersue/cnc-learn` 的 `XT32` 分支**。
- 只在 **`XT32`** 分支工作、提交并 `git push origin XT32`；**不要**修改或推送 `master`、`GT26` 或其他分支。
- 提交信息格式沿用：`docs(XT32): ...` / `feat(XT32): ...` / `chore(XT32): ...`。
- 手机/电脑衔接：出门前电脑 `git push` → 手机/云端改完 `push` → 回电脑 `git pull`（本机全局技能已软链接至本仓库）。

## 工艺与安全红线

- **严禁套用津上（Tsugami）系统 A 或 Tornos GT26 的规则**（G/M 代码、等待码、通道架构、坐标约定均不同）。
- 涉及安全联锁、急停、电气排查、干切/乳化液等条款时，严禁用于绕过或屏蔽安全保护；电气作业须由合格电工按规执行。
- 编写或审阅 XT32 3 通道程序后，优先运行 `python3 .agents/skills/xt32-pro-prog/scripts/audit_xt32_program.py audit --program <program_file>`。
