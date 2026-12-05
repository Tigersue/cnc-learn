---
name: esprit-parallels-com
description: >-
  Model parts accurately with build123d (cadkit), verify B-Rep dimensions/STEP
  round-trips, query the ESPRIT 2019 API reference, and automate ESPRIT 2019
  inside a Parallels Desktop Windows VM using 32-bit PowerShell COM
  (Esprit.Application). Use when modeling parts for ESPRIT, importing/merging
  STEP solids, saving .esp files, adjusting views/XYZ axes, configuring
  simulation bar stock, reviewing dual-channel spindle handoffs, or looking up
  ESPRIT COM interfaces/enums.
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

### 仿真第一步是核验装刀

1. 加载机床和完整刀库，按本项目的装刀依据逐把核对已装夹刀具，包括参与碰撞检测的闲置刀。核对刀架、显示刀位、内部 `StationID`、刀号和刀补。
2. 在静止的三维机床视图中确认启用的刀座或动力头与装刀位置配套。检查刀具轴向或横向朝向、装夹中心、刀柄与刀座的接合及伸出量。看到悬空、错位或方向错误时先修正并回读，必要时量取刀座或夹头实体的中心。
3. 装刀复核通过后再建或重算刀路，开启完整碰撞检测，检查进刀、退刀和换刀。更换机床模板、刀架附件、刀位、方向或伸出量后重做装刀核验。

### 底座与工序

采用**底座层 + 可插拔工序层**解耦架构，既可一键跑通纯车削件，也不会限制后续槽、孔、螺纹、动力头铣削或副轴等复杂零件的扩展：

- **Layer 1｜通用无损底座**（适用于所有简单/复杂件）：
  - [prep_lathe_step.py](./scripts/prep_lathe_step.py) 自动识别旋转轴、生成 B-Rep `feature_hints`（检测非轴向平面、偏心/横孔、内孔、外圆槽/倒扣）、配置标准棒料与津上 §7.10 工艺参数 JSON；
  - [esprit_s206a_turn_sim.ps1](./scripts/esprit_s206a_turn_sim.ps1) 加载 `S206A新款.EMS`、**完整保留 `.etl` 中全部已装夹与未装夹备用刀具（绝不删除 `StationID = 0` 刀具）**、合并 STEP、配置毛坯/目标体与碰撞检测；
  - 复杂件可传 `--ops setup_only`（及 `--front-end keep`），仅搭好机床+全量刀库+毛坯+目标体底座，不强塞默认车削工序。

- **Layer 2｜可插拔工序分发器（`operations[]`）**：
  ```bash
  # 已核验装刀的纯单调外圆设置：4 工序 + 仿真截图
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
  1. **车削工序技术类型码**：本机 ESPRIT 2019 授权新版车削码：`394` (`TechLatheRough1`)、`396` (`TechLatheContour1`)、`388` (`TechLatheGroove1`)、`180` (`TechLatheThread1`)、`398` (`TechLatheCutoff1`)（旧版 `151/145/153` 会报未授权）。
  2. **先关 KBM 再写转速/进给**：`394/396/388/180` 默认 `UseFeedSpeedKB = $true`；必须先设 `$t.UseFeedSpeedKB = $false`（`394/388/398` 还须设 `FinishUseFeedSpeedKB = $false`），再写 `SpeedUnit`/`SpindleSpeedSPM`（或 `RPM`）、`FeedratePR`、`ReferenceDiameter` 与 `MaximumRPM`，最后回读断言非零。
  3. **刀具方向与安全进退刀**：S206A 前刀架 `-Y` 侧车削须设 `LatheToolOrientation = 12`（`2V`）；默认保持 `EntryMode = 0`、`ExitMode = 0`（设为 `1` 且未设进退刀坐标会直扎 `(0,0)` 中心线切断工件）。
  4. **粗车留量字段**：`TechLatheRough1` 关闭自带精车（`FinishPass = $false`）时，用 `XStockForRough` / `ZStockForRough` 向后续精车工序留余量，且配合 `EndExtension`（如 `2.2`）让外圆车削越过切断槽宽。
  5. **特征链与端点**：`FeatureChain.Extremity(0)=Start`、**`Extremity(2)=End`**（`1` 为中点）；前端面链用显式线段 `(0, -bar_rad, 0) → (0, 0, 0)` 覆盖完整毛坯端面。
  6. **切槽与退刀槽防过切 (`388` `TechLatheGroove1`)**：当槽特征紧邻较高台阶肩部（如 `Ø4` 退刀槽邻 `Ø13` 台阶面）时，特征链末端须显式包含到起切径向高度的垂直墙线段（如 `(-10.270,-3.385) -> (-10.270,-6.000)`）并将 `StockDiameter` 设为该肩径/起切径，否则槽刀退刀或斜坡会啃伤相邻大端面；外圆存在多环槽且前后粗精车不开切槽时，在 `394/396` 中设 `UndercuttingMode = 1`（`No`）即可跳过槽区由 `388` 专责加工。
  7. **外螺纹刀具与进退尾 (`180` `TechLatheThread1`)**：
     - 依津上手册 §7.5.8，螺纹加工**严禁用恒线速 (`CSS`)**，须设 `SpeedUnit = 1`（`G97` 恒转速 `SpindleSpeedRPM`）。
     - `TechLatheThread1` 默认 `EndExtensionIn = 4`、`ChamferLengthLeadOut = 5`，极易顺延撞入后方台阶；应显式收紧 `EndExtensionIn = 0.0`（或仅伸入退刀槽安全区）、`ChamferLengthLeadOut = 0.5`、`StartExtensionIn = 2.0`、`Clearance = 1.5`。
     - 通过 COM 新建 60° 外螺纹刀优先用 `137` (`ToolLatheTurning`) + `InsertShape = 13` (`espInsertShapeVThread`) + 复制参考刀柄尺寸，且务必保证 **`ToolAngle + ReliefAngle < 90°`**（如 `ToolAngle = 60` 配 `ReliefAngle = 15`；若误配 `ReliefAngle = 60` 令之和达 `120°` 或使用默认 `A..F=0`/`InsertDimensionX,Y=0` 的 `261` `ToolLatheLayDown`，ESPRIT 界面仿真构刀会弹窗报 `错误创建刀具`）。
  8. **仿真截图与安全保护**：调用 `$app.New()` 前检查 `$app.Document.Saved`，避免丢失用户未保存改动。`$sim.GenerateImages("C:\Temp\...", ..., 1, 1280, 720)` 可先写 Windows 本地盘 BMP 再拷回 Mac。遇干涉或行程超限，ESPRIT 仍可能输出 `Final` 图。完成验收须核对有效工序、最后退刀、干涉与限位记录，以及毛坯的实切结果。`Operation.CycleTime` 单位为秒。用 `$d.Tools.Save("...etl")` 保存包含备用刀具的完整刀库。

### 主副轴交接复核

- 从 ESPRIT 的「操作 → 同步」表沿两通道追同一件工件，逐条确认等待线接在工序开始还是结束。对常规接料切断，检查「主轴停刀到位之后才抓取」「副轴抓取完成之后才切断」，再看切断后谁持件、何时退离。连续循环中，排在抓取之前的副轴背加工及吐料可能处理上一件。`Operations` 集合用于读取工序参数，沿同步线确认交接先后。如果 `Syncs.Count` 或 `LatheSyncList.Count` 大于 0，但 PowerShell 晚绑定未从 `Sync.Nodes` 读到端点，用同步表确认两侧端点。
- 抓取工序 `SpindleSynchronization=1` 为转速与方向同步，`2` 为定向同步。分别记录通道等待、回转同步和轴跟随。通过 `LatheMachineSetup.NCOutputs` 回读 `PostProcessorFileNames` 并核对版本。用匹配后处理的双通道 NC 确认等待号、生效转速、夹紧确认及切断后的退出时序。工序转速栏用于记录 CAM 设定。
- `GenerateImages` 可能写出空白的工序帧和 `Final` 帧。遇到这种情况，在副本上用 `Simulation.Step(1)` 单步回看，读取输出窗并按仿真机床坐标记录限位、实际位置与超出量。验收还要确认碰撞检测状态，以及刀具退让和副轴带件离开的实际画面。

### 钻孔退刀与仿真验收

- 此安装用 `310`（`TechLatheMillDrill4x`）验证过 `TypeOfWork=1` 端面、`TypeOfWork=2` 外圆 C 轴分度。新装刀先设方向，再设刀架与刀位。重算后逐项回读 `ToolID`、`Orientation`、`TurretID`、`StationID` 与各轴换刀位。按 `ToolID` 遍历定位刀具，避免混用 `IndexOf` 与 `Item` 的下标。仿真中需要卸下闲置刀时，先设 `TurretID=0` 再设 `StationID=0`，回读两个值并保留刀库条目。
- `S206A新款.EMS` 前刀架的横向动力刀位 23–26 使用 `Orientation=4`（`espMillToolOrientationXPlus`）。轴向刀位 19／21／22 使用 `Orientation=1`（`espMillToolOrientationZPlus`），内部 `StationID` 分别为 30／31／32。模板还有一个显示为 19 的刀位，内部 ID 为 14。核对安装时按刀架、显示刀位、内部 ID 和刀具方向逐项确认，再看 3D 机床上刀具是否与刀座同轴。改换刀座后重新核对退让，沿用旧刀座的换刀位置会造成干涉。
- 在该模板上，刀位和动力头 STL 的启用状态分别配置。使用轴向 19／21／22 时，核对前刀架 `CustomMachineSolids` 是否启用 `T19-T22` 并停用移位的 `T16-T18`。两实体形状相同，模板内的 Y 坐标相差 50 mm。刀具悬空时，用正确实体的夹头孔中心核对 `ToolPositionX/Y/Z`，并保留该动力头的实体碰撞检测。
- 端面孔最后一孔先沿孔轴退到全退刀平面，再按该刀座的方向移到换刀位。侧孔先退到棒料外，再分度或换刀。以实际刀架与导套的摆放为准，逐把核对 `X/Y/ZTCMovement` 和 `X/Y/ZTCLocation`。试验 `ZTC` 时按当前机床坐标核对限位。盲孔把圆柱段和钻尖分开量，118° 钻尖长度为 `(D/2) / tan(59°)`。若把它算进 `TotalDepth`，用 `TipAlreadyIncluded=True`。
- 本工程端面孔用 90° 定心钻先定心并形成 `C0.1`，随后正式钻孔。ESPRIT 用 `159` 建定心钻、用 `310` 生成刀路。理想 90° 锥尖从端面起算的目标深度是成孔半径加倒角宽度。先在正式钻孔之前的仿真毛坯上核对锥孔轮廓，再复核钻孔后的倒角、孔深与最终退刀。装刀时同时核对显示刀位、`StationID`、`ToolNumber` 和 `LengthCompRegister`，模板内部的 `StationID` 可能和显示刀位不同。
- 遇干涉先看输出窗里碰撞双方和停在哪一段。用 [esprit_sim_state.ps1](./scripts/esprit_sim_state.ps1) 只读回查当前工程、刀具和仿真状态。空的 `LastCollisionPoint` 需要结合输出窗、最后退刀和仿真毛坯才有意义。着色与毛坯显示可单独开启，验收保留完整干涉检测。已验证的项目坐标见 [预设表中的 simulation_cases](./references/tsugami_s206a_cutting_presets.json)，适用范围限定在记录的模板、装夹与工程。

## 持续经验沉淀与同步规则

每次完成建模、ESPRIT COM 自动化或仿真排错后，若产生**可复用且已实机验证的新经验**，须主动将其沉淀到本技能中（无需等用户额外提醒）：

1. **触发条件（满足任一项即更新，常规重复出图不改文档）**：
   - 首次实机跑通新工序、新 COM 技术码/枚举、新刀具类型或新装夹/退刀策略；
   - 定位并验证解决了新的建模、`cadkit`、ESPRIT COM、碰撞/限位或界面安全问题；
   - 新增或修正了可复用的标准刀具、材料切削预设或诊断/自动化脚本。
2. **写入边界与质量红线**：
   - **仅记录实机/代码已验证的事实**，禁止写入推测参数、未测试的 COM 属性或单次零件的临时坐标（具体零件验证案例放入 [tsugami_s206a_cutting_presets.json](./references/tsugami_s206a_cutting_presets.json) 的 `simulation_cases` 并注明适用模板与装夹范围）。
   - **精炼合并、去重纠错**：优先修订已有冲突条目而非堆砌流水账，保持 `SKILL.md` 紧凑可读；更新 `.etl` 刀库时必须完整保留所有既有及未装夹备用刀具（绝不删除 `StationID = 0` 条目）。
3. **沉淀落点**：
   - 新工艺参数 / 验证案例 → [tsugami_s206a_cutting_presets.json](./references/tsugami_s206a_cutting_presets.json)；
   - 新可复用工序模块 / 诊断脚本 → [esprit_s206a_turn_sim.ps1](./scripts/esprit_s206a_turn_sim.ps1)（新增 `Add-Op*` 并在 `switch ($opSpec.kind)` 注册）或 `scripts/` 下独立脚本；
   - 新 COM 技术码、枚举、避坑准则与验收经验 → 本 `SKILL.md` 对应小节。
4. **双端同步与交付汇报**：
   - 更新 `~/.gemini/config/skills/esprit-parallels-com/`（`~/.agents/skills/esprit-parallels-com` 软链接共用同一源文件）后，若工作区存在 `/Users/wanghu/Documents/ChatGPT/加工工序学习/ESPRIT_S206A仿真自动化/`，须同步对应文件（含 `README.md` 索引/复核摘要，以及涉及刀库时的 `assets/S206A_standard_tools.etl` 与 `ESPRIT 设置备份/S206A_standard_tools.etl`）并用 `diff -q` 确认一致。
   - 在回复用户末尾用 1～3 行简明列出本次沉淀的文件与要点。

## References & Provenance

- ESPRIT 2019 API 导出表：[references/esprit2019_api.json](./references/esprit2019_api.json)
- ESPRIT 2019 人工建模与核对规范：[ESPRIT 2019 建模规范.md](file:///Users/wanghu/Documents/ChatGPT/加工工序学习/ESPRIT%202019%20建模规范.md)
- 工作流设计借鉴：`jdilla1277/agentcad`（Inspect → Specify → Build → Validate → Deliver）、`jmwright/cadquery-llm-skill`（B-Rep 建模约定）、`lastlightgoods/swissforge`（API probe 导出思路）、`keokio7/espritcam_macro`（ESPRIT COM 宏用法）。
