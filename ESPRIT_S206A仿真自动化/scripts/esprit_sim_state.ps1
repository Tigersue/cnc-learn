$app = New-Object -ComObject Esprit.Application
$document = $app.Document
if (!$document) {
    throw "No active ESPRIT document."
}

$simulation = $document.Simulation
$engine = $simulation.CustomSimulationObject
$collisionPoint = $null
$engineCollisionMode = $null
$stocks = @()
if ($engine) {
    $engineCollisionMode = $engine.CollisionMode
    $point = $engine.LastCollisionPoint
    if ($point) {
        $collisionPoint = [ordered]@{ x = $point.X; y = $point.Y; z = $point.Z }
    }
    $stocks = @(for ($index = 1; $index -le $engine.Stocks.Count; $index++) {
        $stock = $engine.Stocks.Item($index)
        [ordered]@{
            key = $stock.Key
            visible = $stock.Visible
            volume_mm3 = $stock.Volume
        }
    })
}

$operationCollection = $document.Operations
$operationCount = $operationCollection.Count
$operations = @(for ($index = 1; $index -le $operationCount; $index++) {
    $operation = $operationCollection.Item($index)
    $technology = $operation.Technology
    [ordered]@{
        name = $operation.Name
        tool_id = $technology.ToolID
        suppressed = $operation.Suppress
        toolpath_items = $operation.ToolPath.Count
        clearance_mm = $technology.Clearance
        full_clearance_mm = $technology.FullClearance
        last_point_return_plane = $technology.LastPointReturnPlane
        total_depth_mm = $technology.TotalDepth
        tip_already_included = $technology.TipAlreadyIncluded
        spindle_speed_rpm = $technology.SpindleSpeedRPM
        drill_feed_mm_min = $technology.ZFeedratePM
    }
})

$toolCollection = $document.Tools
$toolCount = $toolCollection.Count
$tools = @(for ($index = 1; $index -le $toolCount; $index++) {
    $tool = $toolCollection.Item($index)
    $toolState = [ordered]@{
        id = $tool.ToolID
        turret = $tool.TurretID
        station = $tool.StationID
    }
    if ($toolState.station -gt 0) {
        $orientation = $tool.Orientation
        if ($null -eq $orientation) {
            $orientation = $tool.LatheToolOrientation
        }
        $toolState.tool_number = $tool.ToolNumber
        $toolState.length_comp_register = $tool.LengthCompRegister
        $toolState.tool_style = $tool.ToolStyle
        $toolState.orientation = $orientation
        $toolState.length_mm = $tool.ToolLength
        $toolState.tip_angle_deg = $tool.TipAngle
        $toolState.chamfer_angle_deg = $tool.ChamferAngle
        $toolState.change_x = [ordered]@{ mode = $tool.XTCMovement; location = $tool.XTCLocation }
        $toolState.change_y = [ordered]@{ mode = $tool.YTCMovement; location = $tool.YTCLocation }
        $toolState.change_z = [ordered]@{ mode = $tool.ZTCMovement; location = $tool.ZTCLocation }
    }
    $toolState
})

[ordered]@{
    document = $document.FileName
    saved = $document.Saved
    machine = $document.LatheMachineSetup.MachineName
    operations = $operations
    tools = $tools
    simulation = [ordered]@{
        show_stock = $simulation.ShowStock
        view_mode = $document.Windows.ActiveWindow.ViewMode
        collision_detection = $simulation.CollisionDetection
        engine_loaded = [bool]$engine
        engine_collision_mode = $engineCollisionMode
        last_collision_point = $collisionPoint
        stocks = $stocks
    }
} | ConvertTo-Json -Depth 6
