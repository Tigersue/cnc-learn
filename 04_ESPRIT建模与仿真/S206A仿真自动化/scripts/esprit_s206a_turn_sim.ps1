$jobPath = "\\Mac\Home\Documents\esprit_agent_tmp\s206a_job.json"
if (!(Test-Path $jobPath)) { throw "Job JSON not found: $jobPath" }
$job = Get-Content -Path $jobPath -Raw -Encoding UTF8 | ConvertFrom-Json

$app = New-Object -ComObject Esprit.Application
$app.Visible = $true

if ($app.Document -and (-not $app.Document.Saved) -and (-not $job.force_new)) {
  throw ("Active ESPRIT document has unsaved edits: " + $app.Document.FileName + ". Save/close it first or pass --force-new.")
}

Write-Output "1. Creating new ESPRIT document & loading S206A machine..."
$app.New([Type]::Missing)
$d = $app.Document
$d.LatheMachineSetup.Open($job.ems_win_path)

$barDia = [double]$job.stock.bar_dia_mm
$barRad = [double]$job.stock.bar_radius_mm
$faceStock = [double]$job.stock.face_stock_mm

$d.LatheMachineSetup.BarDiameter = $barDia
$d.LatheMachineSetup.OutsideDiameter = $barDia
$d.LatheMachineSetup.PartStockLength = [double]$job.stock.part_stock_length_mm
$d.LatheMachineSetup.TotalStockLength = 2500.0

Write-Output "2. Loading S206A tool library (preserving all mounted and spare tools)..."
$d.Tools.LoadTools($job.etl_win_path)
$loadedIds = @()
for ($i = 1; $i -le $d.Tools.Count; $i++) {
  $loadedIds += $d.Tools.Item($i).ToolID
}
Write-Output ("Tools loaded: " + $loadedIds.Count)

$opsList = @($job.operations)
foreach ($opSpec in $opsList) {
  if ($opSpec.tool_id -and ($loadedIds -notcontains $opSpec.tool_id)) {
    throw ("Required tool missing in ETL: " + $opSpec.tool_id)
  }
}

Write-Output "3. Merging oriented STEP solid..."
$d.MergeFile($job.step_win_path, [Type]::Missing)
if ($d.Solids.Count -ne 1) { throw ("Expected 1 solid, got " + $d.Solids.Count) }
$solid = $d.Solids.Item(1)
if (!$solid.IsClosed) { throw "Merged solid is not closed" }

Write-Output "4. Creating base turning feature chains on XYZ (-Y side)..."
$plane = $d.Planes.Item("XYZ")
$script:fcFace = $null
$script:fcOD = $null
$script:fcCutoff = $null

function Ensure-FaceChain {
  if ($null -ne $script:fcFace) { return $script:fcFace }
  $p0 = $d.GetPoint(0.0, -$barRad, 0.0)
  $p1 = $d.GetPoint(0.0, 0.0, 0.0)
  $fc = $d.FeatureChains.Add($p0)
  $fc.Plane = $plane
  $fc.Add($d.GetSegment($p0, $p1))
  $fc.Name = "1_端面特征"
  $script:fcFace = $fc
  return $fc
}

function Ensure-TurningProfileChain {
  param([int]$profileType, [string]$chainName, [string]$dirRule)
  $selName = "TurnSolidTmp"
  try { $d.SelectionSets.Remove($selName) } catch {}
  $sel = $d.SelectionSets.Add($selName)
  $sel.Add($solid, [Type]::Missing)
  $arr = @($d.FeatureRecognition.CreateTurningProfile($sel, $plane, $profileType, 1, 2, 0.01, 0.01, 0.0))
  try { $d.SelectionSets.Remove($selName) } catch {}
  $fc = $null
  foreach ($item in $arr) {
    if ($null -ne $item) { $fc = $item; break }
  }
  if ($null -eq $fc -or $fc.Count -eq 0) { throw "CreateTurningProfile failed for $chainName" }
  $fc.Name = $chainName
  if ($dirRule -eq "x_desc" -and $fc.Extremity(0).X -lt $fc.Extremity(2).X) { $fc.Reverse() }
  if ($dirRule -eq "y_asc" -and $fc.Extremity(0).Y -gt $fc.Extremity(2).Y) { $fc.Reverse() }
  return $fc
}

function Ensure-ODChain {
  if ($null -ne $script:fcOD) { return $script:fcOD }
  $script:fcOD = Ensure-TurningProfileChain 3 "2_外圆轮廓特征" "x_desc"
  return $script:fcOD
}

function Ensure-CutoffChain {
  if ($null -ne $script:fcCutoff) { return $script:fcCutoff }
  $script:fcCutoff = Ensure-TurningProfileChain 5 "3_切断特征" "y_asc"
  return $script:fcCutoff
}

# Create base turning chains if operations are requested (or keep clean setup for custom ops)
$needKinds = @($opsList | ForEach-Object { $_.kind })
if ($needKinds -contains "lathe_face") { [void](Ensure-FaceChain) }
if (($needKinds -contains "lathe_rough_od") -or ($needKinds -contains "lathe_finish_od")) { [void](Ensure-ODChain) }
if ($needKinds -contains "lathe_cutoff") { [void](Ensure-CutoffChain) }

Write-Output ("5. Dispatching operations (count=" + $opsList.Count + ")...")
$tu = $d.TechnologyUtility
$unit = $d.SystemUnit

function Set-CommonTurningTech {
  param($tech, $opSpec, [bool]$hasFinishKB)
  $tech.OperationName = $opSpec.name
  $tech.ToolID = $opSpec.tool_id
  $tech.LatheToolOrientation = 12
  $tech.SpindleID = 1
  $tech.TurretID = 1
  $tech.UseFeedSpeedKB = $false
  if ($hasFinishKB) { $tech.FinishUseFeedSpeedKB = $false }
  $tech.ReferenceDiameter = $barDia
  $tech.MaximumRPM = [int]$opSpec.max_rpm
  if ($opSpec.speed_mode -eq "CSS") {
    $tech.SpeedUnit = 2
    $tech.SpindleSpeedSPM = [int]$opSpec.css
  } else {
    $tech.SpeedUnit = 1
    $tech.SpindleSpeedRPM = [int]$opSpec.rpm
  }
  $tech.FeedUnit = 2
  $tech.FeedratePR = [double]$opSpec.fpr
  $tech.EntryMode = 0
  $tech.ExitMode = 0
}

function Add-OpLatheFace {
  param($opSpec)
  $fc = Ensure-FaceChain
  $t = $tu.CreateTechnology(394, $unit)
  Set-CommonTurningTech $t $opSpec $true
  $t.TypeOfWork = 3
  $t.StockType = 1
  $t.StockDiameter = $barDia
  $t.StockLength = $faceStock
  $t.MaxDepthOfCut = [double]$opSpec.doc
  $t.MinDepthOfCut = 0.2
  $t.XStockForFinish = 0.0
  $t.ZStockForFinish = 0.0
  $t.FinishPass = $false
  $t.CollisionDetection = $true
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

function Add-OpLatheRoughOD {
  param($opSpec)
  $fc = Ensure-ODChain
  $t = $tu.CreateTechnology(394, $unit)
  Set-CommonTurningTech $t $opSpec $true
  $t.TypeOfWork = 2
  $t.StockType = 1
  $t.StockDiameter = $barDia
  $t.MaxDepthOfCut = [double]$opSpec.doc
  $t.MinDepthOfCut = 0.2
  $t.XStockForRough = [double]$opSpec.x_stock
  $t.ZStockForRough = [double]$opSpec.z_stock
  $t.XStockForFinish = 0.0
  $t.ZStockForFinish = 0.0
  $t.EndExtension = [double]$opSpec.end_extension
  $t.FinishPass = $false
  $t.CollisionDetection = $true
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

function Add-OpLatheFinishOD {
  param($opSpec)
  $fc = Ensure-ODChain
  $t = $tu.CreateTechnology(396, $unit)
  Set-CommonTurningTech $t $opSpec $false
  $t.TypeOfWork = 2
  $t.XStock = 0.0
  $t.ZStock = 0.0
  $t.EndExtension = [double]$opSpec.end_extension
  $t.CutterCompNC = $false
  $t.CollisionDetection = $true
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

function Add-OpLatheCutoff {
  param($opSpec)
  $fc = Ensure-CutoffChain
  $t = $tu.CreateTechnology(398, $unit)
  Set-CommonTurningTech $t $opSpec $true
  $t.StockType = 1
  $t.StockDiameter = $barDia
  $t.RoughToDiameter = 0.0
  $t.FinishPass = $false
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

function Get-ChainForCustomOp {
  param($opSpec)
  if ($opSpec.feature_name) {
    $existing = $null
    try { $existing = $d.FeatureChains.Item([string]$opSpec.feature_name) } catch {}
    if ($null -ne $existing) { return $existing }
  }
  if (-not $opSpec.chain_points -or $opSpec.chain_points.Count -lt 2) {
    throw ("Custom op '" + $opSpec.name + "' needs an existing feature_name or chain_points")
  }
  $pts = $opSpec.chain_points
  $fc = $d.FeatureChains.Add($d.GetPoint([double]$pts[0][0], [double]$pts[0][1], 0.0))
  $fc.Plane = $plane
  for ($k = 0; $k -lt ($pts.Count - 1); $k++) {
    $pA = $d.GetPoint([double]$pts[$k][0], [double]$pts[$k][1], 0.0)
    $pB = $d.GetPoint([double]$pts[$k+1][0], [double]$pts[$k+1][1], 0.0)
    $fc.Add($d.GetSegment($pA, $pB))
  }
  if ($opSpec.feature_name) { $fc.Name = [string]$opSpec.feature_name }
  return $fc
}

function Add-OpLatheGroove {
  param($opSpec)
  $fc = Get-ChainForCustomOp $opSpec
  $t = $tu.CreateTechnology(388, $unit)
  Set-CommonTurningTech $t $opSpec $true
  $t.TypeOfWork = 2  # OD
  $t.GrooveType = 2  # MultiPlunge
  $t.RoughPass = $true
  $t.FinishPass = if ($null -ne $opSpec.finish_pass) { [bool]$opSpec.finish_pass } else { $true }
  $t.StockType = 1
  $t.StockDiameter = if ($opSpec.stock_dia) { [double]$opSpec.stock_dia } else { $barDia }
  if ($opSpec.finish_css -and $opSpec.speed_mode -eq "CSS") {
    $t.FinishSpindleSpeedSPM = [int]$opSpec.finish_css
  } elseif ($opSpec.finish_rpm) {
    $t.FinishSpindleSpeedRPM = [int]$opSpec.finish_rpm
  }
  if ($opSpec.finish_fpr) { $t.FinishFeedratePR = [double]$opSpec.finish_fpr }
  if ($null -ne $opSpec.x_stock) { $t.XStockForRough = [double]$opSpec.x_stock }
  if ($null -ne $opSpec.z_stock) { $t.ZStockForRough = [double]$opSpec.z_stock }
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

function Add-OpLatheThread {
  param($opSpec)
  $fc = Get-ChainForCustomOp $opSpec
  $t = $tu.CreateTechnology(180, $unit)
  $t.OperationName = $opSpec.name
  $t.ToolID = $opSpec.tool_id
  $t.LatheToolOrientation = 12
  $t.SpindleID = 1
  $t.TurretID = 1
  $t.UseFeedSpeedKB = $false
  $t.TypeOfWork = 2  # OD
  $t.ReferenceDiameter = if ($opSpec.major_dia) { [double]$opSpec.major_dia } else { $barDia }
  $t.MaximumRPM = [int]$opSpec.max_rpm
  # Tsugami §7.5.8: Threading must use G97 fixed RPM, never CSS
  $t.SpeedUnit = 1
  $t.SpindleSpeedRPM = [int]$opSpec.rpm
  $t.ThreadDefinition = 1  # FromProfile
  $t.CannedCycle = if ($null -ne $opSpec.canned_cycle) { [int]$opSpec.canned_cycle } else { 0 }
  $t.LeadValue = [double]$opSpec.lead
  $t.MajorDiameter = [double]$opSpec.major_dia
  $t.MinorDiameter = [double]$opSpec.minor_dia
  $t.ThreadDepth = [double]$opSpec.thread_depth
  $t.NumberOfRoughPasses = if ($opSpec.rough_passes) { [int]$opSpec.rough_passes } else { 5 }
  $t.NumberOfFinishPasses = if ($null -ne $opSpec.finish_passes) { [int]$opSpec.finish_passes } else { 2 }
  $t.StockForFinish = if ($null -ne $opSpec.stock_for_finish) { [double]$opSpec.stock_for_finish } else { 0.04 }
  $t.LeadInType = 1
  $t.StartExtensionIn = if ($null -ne $opSpec.start_ext) { [double]$opSpec.start_ext } else { 2.0 }
  $t.ChamferLengthLeadIn = 1.0
  $t.LeadOutType = 1
  $t.EndExtensionIn = if ($null -ne $opSpec.end_ext) { [double]$opSpec.end_ext } else { 0.0 }
  $t.ChamferLengthLeadOut = 0.5
  $t.Clearance = if ($opSpec.clearance) { [double]$opSpec.clearance } else { 1.5 }
  $t.EntryMode = 0
  $t.ExitMode = 0
  return $d.Operations.Add($t, $fc, [Type]::Missing)
}

foreach ($opSpec in $opsList) {
  switch ($opSpec.kind) {
    "lathe_face"      { [void](Add-OpLatheFace $opSpec) }
    "lathe_rough_od"  { [void](Add-OpLatheRoughOD $opSpec) }
    "lathe_finish_od" { [void](Add-OpLatheFinishOD $opSpec) }
    "lathe_groove"    { [void](Add-OpLatheGroove $opSpec) }
    "lathe_thread"    { [void](Add-OpLatheThread $opSpec) }
    "lathe_cutoff"    { [void](Add-OpLatheCutoff $opSpec) }
    default { throw ("Unsupported operation kind: " + $opSpec.kind + " (add handler to esprit_s206a_turn_sim.ps1)") }
  }
}

if ($d.Operations.Count -gt 0) {
  $d.Operations.RebuildAllDirty()
  for ($i = 1; $i -le $d.Operations.Count; $i++) {
    $o = $d.Operations.Item($i)
    $t = $o.Technology
    $spd = if ($t.SpeedUnit -eq 2) { "CSS=$($t.SpindleSpeedSPM)" } else { "RPM=$($t.SpindleSpeedRPM)" }
    $fprOrLead = try { "FPR=" + $t.FeedratePR } catch { "Lead=" + $t.LeadValue }
    Write-Output ("Op[$i] $($o.Name) Tool=$($t.ToolID) KB=$($t.UseFeedSpeedKB) $spd MaxRPM=$($t.MaximumRPM) $fprOrLead RefD=$($t.ReferenceDiameter) CycleSec=$([math]::Round($o.CycleTime, 2))")
    if ($t.UseFeedSpeedKB -ne $false -or ($t.SpindleSpeedRPM -le 0 -and $t.SpindleSpeedSPM -le 0)) {
      throw "Speed/KB readback verification failed on Op[$i]"
    }
  }
} else {
  Write-Output "Setup-only mode: 0 operations created; machine, tools, solid, and simulation base are ready."
}

Write-Output "6. Configuring simulation..."
$sim = $d.Simulation
for ($i = $sim.Count; $i -ge 1; $i--) { $sim.Remove($i) }
$stockEndX = [double]$job.stock.stock_end_x_mm
$sStock = $sim.AddCylinder("毛坯_D${barDia}", 1, $barRad, 0.0, $d.GetPoint($faceStock, 0, 0), $d.GetPoint($stockEndX, 0, 0), [Type]::Missing)
$sStock.Color = 12632256
$sTarget = $sim.AddSolidModel("目标实体", 2, $solid, [Type]::Missing)
$sim.SimulateTurningStock = $false
$sim.AutoSlugRemoval = $false
$sim.ShowStock = $true
$sim.ShowTarget = $false
$sim.ShowTool = $true
$sim.ShowHolder = $true
$sim.ShowHeadTurret = $true
$sim.ShowMachineBase = $false
$sim.CollisionDetection = 2
$sim.ShowCollisions = $true
$sim.ShowGouge = $true
$sim.ShowComparison = $true
$sim.Speed = 10

$d.Windows.ViewShaded = $true
$w = $d.Windows.ActiveWindow
$w.SetView(2)
$w.Fit()
$w.Refresh()
$d.SaveAs($job.out_esp_win_path)
Write-Output ("SAVED_ESP=" + $job.out_esp_win_path)

if ($job.run_simulation -and $d.Operations.Count -gt 0) {
  Write-Output "7. Running simulation & exporting BMP frames..."
  $simDir = "C:\Temp\esprit_sim"
  New-Item -ItemType Directory -Force -Path $simDir | Out-Null
  $prefix = $job.sim_prefix
  Remove-Item "$simDir\${prefix}*" -Force -ErrorAction SilentlyContinue
  $sim.Stop()
  $sim.GenerateImages($simDir, $prefix, 1, 1280, 720)
  Copy-Item "$simDir\${prefix}*.bmp" "\\Mac\Home\Documents\esprit_agent_tmp\" -Force
  $w.SetView(2); $w.Fit(); $w.Refresh()
  $d.Save()
  Get-ChildItem "$simDir\${prefix}*.bmp" | ForEach-Object { Write-Output ("FRAME=" + $_.Name + " SIZE=" + $_.Length) }
}
