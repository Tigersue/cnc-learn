# ESPRIT 2019 × 津上 S206A 仿真自动化流程归档

本目录归档了本机打通 **STEP → ESPRIT 2019 COM 自动建工序 → 实体切削仿真** 的全部脚本、预设、刀库、示例工程及规范文档。

## 目录结构与运行位置说明

| 目录内文件 | 原始运行位置 | 说明 |
| --- | --- | --- |
| `AGENTS.md` | 仓库根目录 `AGENTS.md` | 津上 S205A/S206A NC 编程及 ESPRIT 仿真工艺沉淀规范 |
| `SKILL.md` | `~/.gemini/config/skills/esprit-parallels-com/SKILL.md` | Antigravity 技能主文档（含 COM 避坑准则与扩展约定） |
| `scripts/esprit_ps.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/esprit_ps.py` | Parallels Windows 11 32 位 PowerShell COM 执行器（已修复 UTF-8 BOM） |
| `scripts/prep_lathe_step.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/prep_lathe_step.py` | STEP 轴向自动识别、B-Rep 复杂特征侦测、标准棒料与工艺 JSON 生成器 |
| `scripts/esprit_s206a_turn_sim.ps1` | `~/.gemini/config/skills/esprit-parallels-com/scripts/esprit_s206a_turn_sim.ps1` | ESPRIT 2019 COM 底座加载 + 可插拔 `operations[]` 分发 + `GenerateImages` 仿真导出 |
| `scripts/run_s206a_sim.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py` | 一键总控脚本（串联预处理、ESPRIT COM 建模仿真及 PNG 帧转换） |
| `references/tsugami_s206a_cutting_presets.json` | `~/.gemini/config/skills/esprit-parallels-com/references/tsugami_s206a_cutting_presets.json` | 依据津上 `3281-LTQ0C-05` §7.5.8 / §7.10 与行业标准整理的材料切削预设 |
| `assets/S206A_standard_tools.etl` | `ESPRIT 设置备份/S206A_standard_tools.etl` | 津上 S206A 标准 6 刀位刀具库（可继续扩充备用刀，导入时不自动删除） |
| `examples/锥形台阶倒角.step` | `output/锥形台阶倒角.step` | 本次验证用简单单调外圆零件 STEP |
| `examples/锥形台阶倒角_S206A仿真.esp` | `output/锥形台阶倒角_S206A仿真.esp` | 本次自动化生成的完整 S206A ESPRIT 仿真工程 |

## 快速复用命令

```bash
# 1. 纯单调外圆车削件（自动 4 工序 + 仿真截图）
python3 ~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py \
  --step "/Users/wanghu/Documents/ChatGPT/加工工序学习/output/锥形台阶倒角.step" \
  --material S45C --simulate

# 2. 含槽、孔、六方/腰槽、副轴等复杂件（自动侦测预警，仅搭 S206A 底座与全量刀库）
python3 ~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py \
  --step "/Users/wanghu/Documents/ChatGPT/加工工序学习/output/复杂件.step" \
  --material POM --ops setup_only --front-end keep
```
