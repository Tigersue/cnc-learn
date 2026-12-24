# AGENTS.md — Tornos Swiss GT 26 III

本仓库（分支 `GT26`）用于 Tornos Swiss GT 26 III（G 代码系统 C、双通道 `+A/+B`）的学习笔记、工艺规划、NC 编程与程序审计。

## 技能入口与路由（`.agents/skills/`）

遇到 GT26 相关问题优先调用入口技能 `gt26-manual`，或按主题直接调用下列 16 个专题技能：

- **总入口/索引**：`gt26-manual`（三本原厂手册章节定位、页码核对、跟学路线）
- **工艺编程与审计**：`gt26-pro-prog`（全流程工艺、双通道 `+A/+B` 编程与 `audit_gt26_program.py` 审计）
- **编程/代码/循环/宏**：`gt26-prog`（G 代码系统 C、双通道骨架、变量）、`gt26-sync`（M 代码、`M9000–M9xxx` 等待、`M140–M159` 同步、`M45–M48/M600–M617` 高压阀）、`gt26-macros`（`G800–G949`）、`gt26-macros-adv`（`G954–G990`）、`gt26-machining`（标准加工循环与官方实例）
- **操作/装调/量产**：`gt26-operation`（面板与 T-MI）、`gt26-workholding`（棒料、夹头、导套、推出器）、`gt26-tooling`（刀台分区、刀座、B II 轴配置）、`gt26-offsets`（对刀、几何测量、Wear）、`gt26-production`（传输、启停、手轮校验）
- **安全/规格/选配/维保/电路**：`gt26-safety`、`gt26-specs`、`gt26-options`、`gt26-maintenance`、`gt26-circuits`

## 云端 / 手机 Remote Agents 模式规则

- **手册节选 PDF 存放位置**：原厂手册节选 PDF（`manual-excerpt.pdf`）放在私有仓库 `Tigersue/cnc-manuals-private`，不在本公开仓库中。会话开始时若 `.agents/skills/<skill>/assets/manual-excerpt.pdf` 不存在，先运行 `bash tools/sync-manuals.sh` 自动查找并软链接。
- **有 PDF 时必须核图**：当 `assets/manual-excerpt.pdf` 存在时，涉及**图、表、正负号、通道并列排版或界面截图**的结论，一律用 `python3 .agents/skills/<skill>/scripts/manual.py render <doc:page> --out /tmp/<name>.png` 核图。
- **同步失败时的降级方式**：若私有仓库未关联或无权限导致 `manual-excerpt.pdf` 不存在，则退回使用 `python3 .agents/skills/<skill>/scripts/manual.py search|show` 或阅读 `references/manual-text.md` 与 `references/index.md`，并在回答中明确注明：**“未核图，请回电脑端用 `render` 核对。”**
- **严禁提交 PDF 或 `.manuals/`**：严禁向本公开仓库提交任何原厂手册 PDF、`manual-excerpt.pdf`、从手册导出的原页图片/PDF，或临时克隆目录 `.manuals/`。也不要提交本地 `output/` 目录。

## Git 协作规范

- 本机目录 `tornosGT26` 对应 **`Tigersue/cnc-learn` 的 `GT26` 分支**。
- 只在 **`GT26`** 分支工作、提交并 `git push origin GT26`；**不要**修改或推送 `master`、`XT32` 或其他分支。
- 提交信息格式沿用：`docs(GT26): ...` / `feat(GT26): ...` / `chore(GT26): ...`。
- 手机/电脑衔接：出门前电脑 `git push` → 手机/云端改完 `push` → 回电脑 `git pull`（本机全局技能已软链接至本仓库）。

## 工艺与安全红线

- **严禁套用津上（Tsugami）/ 车床系统 A 的规则**；**严禁把 `M600` 当作等待码**（GT26 等待码为 `M9000–M9xxx`，`M600–M617` 为高压泵阀）。
- 涉及安全联锁、急停、B 轴卡刀手动解锁、电气排查、干切/乳化液等条款时，严禁用于绕过或屏蔽安全保护；电气作业须由合格电工按规执行。
- 编写或审阅 GT26 双通道程序后，优先运行 `python3 .agents/skills/gt26-pro-prog/scripts/audit_gt26_program.py audit --program <program_file>`。
