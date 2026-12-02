---
name: esprit-parallels-com
description: >-
  Model parts accurately with build123d (cadkit), verify B-Rep dimensions/STEP
  round-trips, query the ESPRIT 2019 API reference, and automate ESPRIT 2019
  inside a Parallels Desktop Windows VM using 32-bit PowerShell COM
  (Esprit.Application). Use when modeling parts for ESPRIT, importing/merging
  STEP solids, saving .esp files, adjusting views/XYZ axes, configuring
  simulation bar stock, or looking up ESPRIT COM interfaces/enums.
---

# Parallels Desktop + build123d + ESPRIT 2019 COM Workflow

Use this workflow instead of GUI clicking, `SendKeys`, Win32 `EnumWindows`, or `csc.exe` `.dll` compilation whenever modeling parts or driving ESPRIT 2019 inside the `Windows 11` Parallels VM.

## CAD Python Environment & Staging

- **CAD Python**: `~/.venvs/cad/bin/python` (`build123d`, `OCP`, `matplotlib`, `pillow`, `numpy`). Legacy raw `OCP` scripts (such as `build_model.py`) also run in this environment.
- **VM File Staging**: `~/Documents/esprit_agent_tmp/` is mapped to `\\Mac\Home\Documents\esprit_agent_tmp\` and acts as the staging folder when [esprit_ps.py](./scripts/esprit_ps.py) runs `--file` scripts (written with UTF-8 BOM) or receives dumps from Windows. Hidden dot-folders such as `~/.gemini` are **not** exposed on `\\Mac\Home\`.

## 快速准确建模流程（Inspect → Specify → Build → Validate → Deliver）

1. **Inspect & Specify**：对照原图确认基准（回转轴沿 `+Z`，端面 `Z0` 及换算关系写在注释里），在脚本顶部列出 `SPEC` 字典与 `CHECKS` 列表；图纸缺失尺寸标注 `待确认`。
2. **Build**：导入 [cadkit.py](./scripts/cadkit.py)（参考 [stepped_shaft_example.py](./examples/stepped_shaft_example.py)）：
   - 回转主体：`turned_profile([(z, r), ...])`（可选第 3 项 `("chamfer", c)` 或 `("arc", r)`）。
   - 六方体：`hex_prism(af, z0, length, angle_deg=0)`（外接圆半径 `AF/√3`，`angle_deg=0` 时平边垂直于 `+Y`）。
   - 键槽/腰槽：`obround_slot(center, length_total, width, depth, plane=..., axis=...)`（两端圆心距 `L - B`）。
   - 孔特征：`cyl_hole(center, dia, depth, axis="+Z"|"-Z"|...)`。
3. **Validate**：调用 `verify(part, CHECKS)` 检查 `is_valid=True`、`solid_count=1`、包围盒、截面直径/六方对边及体积；任一 check 为 `NG` 时非零退出。已有 STEP 也可用命令行核查：
   ```bash
   ~/.venvs/cad/bin/python scripts/cadkit.py verify --step part.step --checks checks.json --png preview.png
   ```
4. **Deliver (STEP)**：调用 `export_step_verified(part, out_step)`，先写纯 ASCII 路径 `/private/tmp/cadkit_*.step`（AP214IS），再用 `STEPControl_Reader` 往返校验实体数与体积（相对误差 `< 1e-6`）后才复制到目标路径（支持中文文件名）。
5. **Visual Check (CAD)**：调用 `render_views(part, out_png)` 生成等比例正交四视图（正视 X-Z、侧视 Y-Z、端视 X-Y、等轴测），用 `read_file` 目检。
6. **Import / Update in ESPRIT**：用下方 COM 配方 1 打开 STEP 并另存 `.esp`，或用配方 2 在已有 `.esp` 中替换实体。
7. **Visual Check (ESPRIT)**：用 `prlctl capture` 截屏并用 `read_file` 核对实机视口。

## Core COM Principles & Anti-Patterns

1. **Always use 32-bit PowerShell + `New-Object -ComObject`**:
   - ESPRIT 2019 is 32-bit (`C:\Program Files (x86)\D.P.Technology\ESPRIT\Prog\esprit.exe`).
   - Run scripts via [esprit_ps.py](./scripts/esprit_ps.py) (32-bit `SysWOW64\WindowsPowerShell`, `-NonInteractive`, UTF-8 output, explicit timeout).
   - Keep inline payloads `< 2 KB`; for longer scripts pass `--file local.ps1`.
   - Attach with `New-Object -ComObject Esprit.Application`. **Never** abandon COM just because `Marshal.GetActiveObject('Esprit.Application')` throws `MK_E_UNAVAILABLE`.
2. **Never automate Open/Save dialogs via GUI when COM works**:
   - Use `$app.Open(...)`, `$d.MergeFile(...)`, `$d.Save()`, and `$d.SaveAs(...)` directly with `\\Mac\Home\Documents\...` UNC paths (Chinese filenames supported).

## Verified ESPRIT COM Recipes

### 1. Open STEP, Verify Solid, Set Shaded Isometric View, and Save `.esp`

```powershell
$p = "\\Mac\Home\Documents\ChatGPT\加工工序学习\output\零件名"
$app = New-Object -ComObject Esprit.Application
$app.Visible = $true
$d = $app.Open("$p.step", [Type]::Missing)
if (!$d -or $d.Solids.Count -ne 1 -or !$d.Solids.Item(1).IsClosed) { throw "Expected one closed solid" }
$d.Windows.ViewShaded = $true
$w = $d.Windows.ActiveWindow
$w.SetView(2)   # espViewIsometric = 2
$w.Fit()
$d.DocumentProperties.Notes = "Model notes here"
$d.SaveAs("$p.esp")
```

### 2. Replace Solid in an Existing `.esp` (Preserve Document Setup)

```powershell
$app = New-Object -ComObject Esprit.Application
$d = $app.Document
$old = $d.Solids.Item(1)
$d.MergeFile("\\Mac\Home\...\UpdatedPart.step", [Type]::Missing)
if ($d.Solids.Count -ne 2) { throw "Expected 2 solids after merge" }
foreach ($s in $d.Solids) { if ($s.Key -ne $old.Key) { $new = $s } }
if (!$new.IsClosed) { throw "Invalid merged solid" }
$d.Solids.Remove($old)
$d.Save()
```

### 3. Show XYZ Axes & Create Coaxial Transparent Simulation Bar Stock

```powershell
$a = New-Object -ComObject Esprit.Application
$d = $a.Document
$w = $d.Windows.ActiveWindow
$w.SetMask(9, $true)    # espViewMaskXYZAxis = 9
$w.SetMask(32, $false)  # espViewMaskLatheStock = 32
$p0 = $d.GetPoint(0, 0, 0)
$p1 = $d.GetPoint(0, 0, 35)
$s = $d.Simulation
$b = $s.AddCylinder("Bar D18.5 Z0 to Z35", 1, 9.25, 0, $p0, $p1, [Type]::Missing)
$b.Transparent = $true
$s.SimulateTurningStock = $false
$s.ShowStock = $true
$s.PlotGeometry = $true
$w.Refresh()
$s.Step(1)
$d.Save()
```

### 4. Query ESPRIT 2019 API Reference (Local JSON First)

Prefer querying the pre-dumped [esprit2019_api.json](./references/esprit2019_api.json) via [esprit_api.py](./scripts/esprit_api.py):

```bash
python3 scripts/esprit_api.py "MergeFile|SetMask|AddCylinder"
python3 scripts/esprit_api.py "^espView" --kind enum
```

To regenerate the reference JSON from the VM (`Interop.Esprit*.dll`, read-only, no ESPRIT instance required):

```bash
python3 scripts/esprit_ps.py --file scripts/dump_esprit_api.ps1 --timeout 120
mv ~/Documents/esprit_agent_tmp/esprit2019_api.json references/esprit2019_api.json
```

### 5. Visual Verification

Always capture and inspect the live ESPRIT window after COM updates:
```bash
prlctl capture "Windows 11" --file /private/tmp/esprit-check.png
```
Then inspect `/private/tmp/esprit-check.png` with `read_file`.

### 6. 社区宏核实过的 API（源自 `keokio7/espritcam_macro`）

以下接口均已在本机 ESPRIT 2019 环境核实存在，可直接用于拓展脚本：

- **车床毛坯棒料设置** `[实机只读核实]`：`IDualDocument.LatheMachineSetup` -> `PartStockLength` (`Double [RW]`)、`BarDiameter` (`Double [RW]`)
  ```powershell
  $d.LatheMachineSetup.PartStockLength = 35.0
  $d.LatheMachineSetup.BarDiameter = 18.5
  ```
- **撤销事务包裹** `[类型库核实]`：`IDualDocument.OpenUndoTransaction()` / `CloseUndoTransaction([bool]$Commit)`
  ```powershell
  $d.OpenUndoTransaction()
  try { <# 批量修改几何/实体 #>; $d.CloseUndoTransaction($true) }
  catch { $d.CloseUndoTransaction($false); throw }
  ```
- **图层与图元集合** (`Layers` / `ActiveLayer` `[实机只读核实]`；`GraphicsCollection.Remove` `[类型库核实]`)：遍历图层或按 `GraphicsCollectionIndex` 清理图元（删除时先收集索引并倒序移除，避免索引漂移）：
  ```powershell
  $idx = @($d.GraphicsCollection | Where-Object { $_.Layer.Name -eq "TmpLayer" } | ForEach-Object { $_.GraphicsCollectionIndex } | Sort-Object -Descending)
  foreach ($i in $idx) { $d.GraphicsCollection.Remove($i) }
  ```
- **工作平面法向与参考线** (`ActivePlane.Name` `[实机只读核实]`；`IPlane.Wx/Wy/Wz` 与 `GetLine` `[类型库核实]`)：
  ```powershell
  $p = $d.ActivePlane
  $axis = $d.GetLine($d.GetPoint($p.X, $p.Y, $p.Z), $p.Wx, $p.Wy, $p.Wz)
  ```
- **其它已核实集合与工具对象** `[类型库核实]`：`IDualDocument.Points.Add(x, y, z)`、`GetAnyElement(prompt, type)`、`Group` (`IGroup`)、`SelectionSets`、`FreeFormFeatures`、`IDualApplication.OutputWindow.Text(str)`、`Interop.EspritSimulation.ISimuStock`、`Interop.EspritTechnology.ITool` / `ITechnology`。

## S206A 车削 CAM 与仿真一键流程（已固化）

采用**底座层 + 可插拔工序层**解耦架构，既可一键跑通纯车削件，也不会限制后续槽、孔、螺纹、动力头铣削或副轴等复杂零件的扩展：

- **Layer 1｜通用无损底座**（适用于所有简单/复杂件）：
  - [prep_lathe_step.py](./scripts/prep_lathe_step.py) 自动识别旋转轴、生成 B-Rep `feature_hints`（检测非轴向平面、偏心/横孔、内孔、外圆槽/倒扣）、配置标准棒料与津上 §7.10 工艺参数 JSON；
  - [esprit_s206a_turn_sim.ps1](./scripts/esprit_s206a_turn_sim.ps1) 加载 `S206A新款.EMS`、**完整保留 `.etl` 中全部已装夹与未装夹备用刀具（绝不删除 `StationID = 0` 刀具）**、合并 STEP、配置毛坯/目标体与碰撞检测；
  - 复杂件可传 `--ops setup_only`（及 `--front-end keep`），仅搭好机床+全量刀库+毛坯+目标体底座，不强塞默认车削工序。

- **Layer 2｜可插拔工序分发器（`operations[]`）**：
  ```bash
  # 纯单调外圆件：一键 4 工序 + 仿真截图
  python3 ~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py \
    --step "/Users/wanghu/Documents/ChatGPT/加工工序学习/output/零件.step" \
    --material S45C --simulate

  # 含槽/孔/扁方/副轴等复杂件：先自动侦测并仅搭底座，再按需扩展工序模块
  python3 ~/.gemini/config/skills/esprit-parallels-com/scripts/run_s206a_sim.py \
    --step "/Users/wanghu/Documents/ChatGPT/加工工序学习/output/复杂件.step" \
    --material POM --ops setup_only --front-end keep
  ```
  - 资产位置：`S206A新款.EMS`、`S206A_standard_tools.etl`（可随时在 ESPRIT 中增补新刀后覆盖保存，脚本原样全量加载）、[tsugami_s206a_cutting_presets.json](./references/tsugami_s206a_cutting_presets.json)。
  - **严禁误导规则**：若 `prep_lathe_step.py` 提示 `is_pure_monotonic_od = False`（存在槽、孔、六方/腰槽或倒扣），**不要把简单 4 工序模板强套上去**，应先搭底座或按新 `"kind"` 扩展处理。

- **已固化的 ESPRIT 2019 车削 COM 避坑准则**：
  1. **车削工序技术类型码**：本机 ESPRIT 2019 授权新版车削码：`394` (`TechLatheRough1`)、`396` (`TechLatheContour1`)、`398` (`TechLatheCutoff1`)（旧版 `151/145/153` 会报未授权）。
  2. **先关 KBM 再写转速/进给**：`394/396` 默认 `UseFeedSpeedKB = $true`；必须先设 `$t.UseFeedSpeedKB = $false`（以及 `FinishUseFeedSpeedKB = $false`），再写 `SpeedUnit`/`SpindleSpeedSPM`（或 `RPM`）、`FeedratePR`、`ReferenceDiameter` 与 `MaximumRPM`，最后回读断言非零。
  3. **刀具方向与安全进退刀**：S206A 前刀架 `-Y` 侧车削须设 `LatheToolOrientation = 12`（`2V`）；默认保持 `EntryMode = 0`、`ExitMode = 0`（设为 `1` 且未设进退刀坐标会直扎 `(0,0)` 中心线切断工件）。
  4. **粗车留量字段**：`TechLatheRough1` 关闭自带精车（`FinishPass = $false`）时，用 `XStockForRough` / `ZStockForRough` 向后续精车工序留余量，且配合 `EndExtension`（如 `2.2`）让外圆车削越过切断槽宽。
  5. **特征链与端点**：`FeatureChain.Extremity(0)=Start`、**`Extremity(2)=End`**（`1` 为中点）；前端面链用显式线段 `(0, -bar_rad, 0) → (0, 0, 0)` 覆盖完整毛坯端面。
  6. **仿真截图与安全保护**：调用 `$app.New()` 前先检查 `$app.Document.Saved` 防止丢失用户未保存改动；无人工交互下用 `$sim.GenerateImages("C:\Temp\...", ..., 1, 1280, 720)`（先写 Windows 本地盘 BMP 再拷回 Mac 共享目录）稳定跑完全工序并导出分步图；`Operation.CycleTime` 单位为**秒**。

- **如何便捷沉淀新工序（插槽、钻孔、螺纹、铣削等）**：
  1. 在 [tsugami_s206a_cutting_presets.json](./references/tsugami_s206a_cutting_presets.json) 增加对应工序的推荐参数；
  2. 在 [esprit_s206a_turn_sim.ps1](./scripts/esprit_s206a_turn_sim.ps1) 增加一个 `Add-Op*` 函数并在 `switch ($opSpec.kind)` 中注册新 `"kind"`（同时保持未安装/备用刀具原样保留）；
  3. 将验证通过的新 COM 技术码、枚举或避坑经验同步记入本 `SKILL.md`。

## References & Provenance

- ESPRIT 2019 API 导出表：[references/esprit2019_api.json](./references/esprit2019_api.json)
- ESPRIT 2019 人工建模与核对规范：[ESPRIT 2019 建模规范.md](file:///Users/wanghu/Documents/ChatGPT/加工工序学习/ESPRIT%202019%20建模规范.md)
- 工作流设计借鉴：`jdilla1277/agentcad`（Inspect → Specify → Build → Validate → Deliver）、`jmwright/cadquery-llm-skill`（B-Rep 建模约定）、`lastlightgoods/swissforge`（API probe 导出思路）、`keokio7/espritcam_macro`（ESPRIT COM 宏用法）。
