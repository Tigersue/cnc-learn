# ESPRIT 2019 × 津上 S206A 仿真自动化流程归档

本目录维护 **STEP → ESPRIT 2019 COM 自动建工序 → 实体切削仿真** 的项目脚本、预设、示例工程及规范文档。

## 目录结构与运行位置说明

| 目录内文件 | 来源或相关位置 | 说明 |
| --- | --- | --- |
| [AGENTS.md](./AGENTS.md) | [仓库根规范](../../AGENTS.md) | 本目录的 ESPRIT 仿真要求 |
| `SKILL.md` | `~/.gemini/config/skills/esprit-parallels-com/SKILL.md` | Antigravity 技能主文档（含 COM 避坑准则与扩展约定） |
| `scripts/esprit_ps.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/esprit_ps.py` | Parallels Windows 11 32 位 PowerShell COM 执行器（已修复 UTF-8 BOM） |
| `scripts/prep_lathe_step.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/prep_lathe_step.py` | STEP 轴向自动识别、B-Rep 复杂特征侦测、标准棒料与工艺 JSON 生成器 |
| `scripts/esprit_s206a_turn_sim.ps1` | `~/.gemini/config/skills/esprit-parallels-com/scripts/esprit_s206a_turn_sim.ps1` | ESPRIT 2019 COM 底座加载 + 可插拔 `operations[]` 分发 + `GenerateImages` 仿真导出 |
| `scripts/run_s206a_sim.py` | `~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py` | 一键总控脚本（串联预处理、ESPRIT COM 建模仿真及 PNG 帧转换） |
| `scripts/esprit_sim_state.ps1` | `~/.gemini/config/skills/esprit-parallels-com/scripts/esprit_sim_state.ps1` | 只读查看当前工程、工序、刀位、换刀坐标和仿真干涉状态 |
| `references/tsugami_s206a_cutting_presets.json` | `~/.gemini/config/skills/esprit-parallels-com/references/tsugami_s206a_cutting_presets.json` | 依据津上 `3281-LTQ0C-05` §7.5.8 / §7.10 与行业标准整理的材料切削预设 |
| `assets/S206A_standard_tools.etl` | `ESPRIT 设置备份/S206A_standard_tools.etl` | 7 把原有车刀及 1 把未装夹的 Ø4、90° 定心钻 |
| [锥形台阶倒角.step](./examples/锥形台阶倒角.step) | [锥形台阶倒角零件归档](../零件工程/锥形台阶倒角/) | 验证用简单单调外圆 STEP |
| [锥形台阶倒角_S206A仿真.esp](./examples/锥形台阶倒角_S206A仿真.esp) | `examples/` | 自动化生成的完整 S206A 仿真工程 |

## 快速复用命令

仿真先做装刀核验。加载机床、刀库后，逐把确认三维机床里的刀座、位置、朝向、装夹中心和伸出，再建刀路或运行碰撞检测。新装夹可先用 `--ops setup_only` 搭底座，再按[装刀核验步骤](./SKILL.md#仿真第一步是核验装刀)检查。

从本目录运行。需要配置好的 CAD Python、Parallels 中的 ESPRIT 2019，以及脚本预设路径下的本机机床模板和刀库。命令里的材料用于演示，换件时按实际材料选择。

```bash
# 1. 已核验装刀的纯单调外圆设置（自动 4 工序 + 仿真截图）
python3 scripts/run_s206a_sim.py \
  --step "examples/锥形台阶倒角.step" \
  --out-esp "$HOME/Documents/esprit_agent_tmp/锥形台阶倒角_示例.esp" \
  --material S45C --simulate

# 2. 四环槽轴（自动识别特征，仅搭 S206A 底座与全量刀库）
python3 scripts/run_s206a_sim.py \
  --step "../零件工程/M6外螺纹M10内螺纹四环槽轴/M6外螺纹M10内螺纹四环槽轴.step" \
  --out-esp "$HOME/Documents/esprit_agent_tmp/四环槽轴_底座.esp" \
  --material S45C --ops setup_only --front-end keep
```

## 2026-12-03 钻孔仿真复核

在 `钻孔特征(1).esp` 中，两次干涉分别是前刀架 `T1-T7Gang` 与导套、端面刀座 `T23_T26` 与导套。第二次发生在端面退刀后的横移。复跑采用三组侧孔在前、两组端面孔在后的顺序。侧孔刀保留仿真坐标 `XTC=-45 mm`。端面刀先沿孔轴退到端面外 `2.5 mm` 的全退刀平面，再用仿真坐标 `XTC=+12 mm` 退让。这些坐标属于该工程的 `S206A新款.EMS` 模板与装夹。切削参数与适用条件见 [仿真案例预设](./references/tsugami_s206a_cutting_presets.json) 中的 `simulation_cases`。

要查当前工程的刀位、退刀和干涉状态，从本目录运行：

```bash
python3 scripts/esprit_ps.py --file scripts/esprit_sim_state.ps1 --timeout 120
```

先检查输出窗中碰撞的两个实体及限位记录，区分钻进、沿孔轴退出、横移换刀与 C 轴分度。保持全机干涉检测，从新毛坯复跑到最后退刀。用输出窗和结束画面确认动作走完，再按孔位核对仿真毛坯。本例已复核 18 个盲孔的钻尖深度。中心通孔深 `50 mm`，超过当前机台约 `40 mm` 的单次行程，留到另行确认装夹方案。

图像导出会在中止时留下 `Final` 帧。验收要核对最后一道工序和退刀是否走完。遇线框遮住毛坯时，启用着色和毛坯显示，保留碰撞报警。只读脚本返回仿真引擎是否存在、最后碰撞点和可访问的毛坯数据。仿真已关闭时没有当前引擎数据。

### 端面先定心兼倒角，再钻孔（12 月 3 日初次复核）

三组侧孔后，T25 Ø4 90° 定心钻先加工 Ø1 与 Ø2 两组端面孔，同时形成 `C0.1`。钻尖切入深度分别为 `0.6 mm` 和 `1.1 mm`，锥孔口径分别为 `Ø1.2 mm` 和 `Ø2.2 mm`。随后用 T23/T24 正式钻孔。T25 在模板中的 `StationID` 为 17，刀补号为 25。全机仿真复核七道工序及最后退刀，并分别测量钻孔前的八处点孔轮廓及钻孔后的十八个盲孔和八个倒角。

### 12 月 4 日装刀修正

前刀架 23–26 位是横向动力刀位，方向为 `Orientation=4`。本项目横向 Ø4、Ø2.5 和 Ø3 分别装在 24、25 和 26 位。端面 Ø4 90° 定心钻和 Ø1、Ø2 钻头分别装在 19、21 和 22 位，使用 `Orientation=1`。轴向 19 位的内部 ID 为 30。端面先定心兼倒角，再正式钻孔。正式加工仍为七道工序。

横向换刀退让改成仿真坐标 `XTC=+12 mm`，原先的 `−45 mm` 会使这排刀座与导套相撞。完整碰撞检测下，七道工序走完，仿真毛坯复核十八个孔深和八个 `C0.1`，全程未报实体碰撞。输出窗另报 `Z1 = −416.5 mm`，低于模板下限 `−374 mm`。试验把侧孔提前时，限位仍出现，且 T19 与毛坯发生干涉。保存的工程使用端面在前的工序顺序。

### 端面动力头对中

启用模板中与 19／21／22 刀位配套的 `T19-T22` 动力头实体，停用原先显示的 `T16-T18`。两份原始 STL 的对应顶点在模板 Y 方向相差 50 mm。对 `T19-T22` 夹头孔的两个截面拟合圆心，三条轴线的模板 X/Y 位置分别为 `(45, 157)`、`(9, 157)`、`(−27, 157)` mm。据此将 22 位的 X 从 `−26` 改为 `−27 mm`。动力头仍参加碰撞检测。

## 2026-12-04 主副轴交接复核

用《老王版本芯轴.esp》核实了两通道等待关系和工程绑定的后处理版本。图像导出为空白帧时，单步回放的输出窗仍能定位仿真轴限位。通用核对步骤已收入 [主副轴交接复核](./SKILL.md#主副轴交接复核)，零件数据和回放截图见 [芯轴交接学习笔记](<../零件工程/KHJT-02_芯轴/老王版本芯轴 主副轴交接学习笔记.md>)。
