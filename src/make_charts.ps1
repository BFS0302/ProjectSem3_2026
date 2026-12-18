$ErrorActionPreference = "Stop"
$root = "C:\Users\lenovo\Desktop\ProjectSem3_2025"
$data = Join-Path $root "data"
$fig  = Join-Path $root "figures"
if (-not (Test-Path $fig)) { New-Item -ItemType Directory -Path $fig | Out-Null }

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false

function New-Book-From-Csv($csvPath) {
    $wb = $xl.Workbooks.Add()
    $ws = $wb.Worksheets.Item(1)
    $txt = Get-Content -Path $csvPath -Raw
    $tmpTsv = Join-Path $data ("_tmp_" + [guid]::NewGuid().ToString("N") + ".txt")
    Set-Content -Path $tmpTsv -Value $txt -Encoding UTF8
    $qt = $xl.Workbooks.Open($tmpTsv, 0, $true, 1)
    $qt.Worksheets.Item(1).UsedRange.Copy() | Out-Null
    $ws.Range("A1").PasteSpecial(-4163) | Out-Null   # xlPasteAll
    $qt.Close($false)
    Remove-Item $tmpTsv -Force -ErrorAction SilentlyContinue
    return $wb
}

function Export-Chart($wb, $chartType, $xCol, $yCols, $title, $xTitle, $yTitle, $outName, $w, $h) {
    $ws = $wb.Worksheets.Item(1)
    $lastRow = $ws.Cells($ws.Rows.Count, 1).End(-4162).Row  # xlUp
    # delete any old chart objects
    foreach ($co in @($ws.ChartObjects())) { $co.Delete() }
    $co = $ws.ChartObjects().Add(300, 10, $w, $h)
    $ch = $co.Chart
    $ch.ChartType = $chartType
    $ch.HasTitle = $true
    $ch.ChartTitle.Text = $title
    $ch.HasLegend = $true
    $ch.Legend.Position = -4107  # xlLegendPositionBottom
    try {
        $ch.Axes(1).HasTitle = $true
        $ch.Axes(1).AxisTitle.Text = $xTitle
        $ch.Axes(1).TickLabelSpacing = 20
        $ch.Axes(2).HasTitle = $true
        $ch.Axes(2).AxisTitle.Text = $yTitle
    } catch {}
    # clear series then add
    while ($ch.SeriesCollection().Count -gt 0) { $ch.SeriesCollection(1).Delete() }
    $xr = $ws.Range($ws.Cells(2, $xCol), $ws.Cells($lastRow, $xCol))
    foreach ($yc in $yCols) {
        $yr = $ws.Range($ws.Cells(1, $yc), $ws.Cells($lastRow, $yc))
        $s = $ch.SeriesCollection().NewSeries()
        $s.Name = $ws.Cells(1, $yc).Value2
        $s.Values = $yr
        $s.XValues = $xr
        $s.Format.Line.Weight = 2.25
    }
    $out = Join-Path $fig $outName
    $ch.Export($out, "PNG") | Out-Null
    Write-Output ("EXPORTED " + $out)
}

# ---- Chart 1: raw vs denoised moisture over time ----
$wb1 = New-Book-From-Csv (Join-Path $data "series.csv")
Export-Chart $wb1 4 1 @(3,4) "Soil moisture: raw vs denoised (5-day run)" "Sample index (30-min intervals)" "Moisture (%)" "fig1_denoise.png" 720 400
Export-Chart $wb1 4 1 @(5,6,7) "Normalised series [0,1]" "Sample index (30-min intervals)" "Normalised value" "fig2_normalized.png" 720 400
$wb1.Close($false)

# ---- Chart 2: forecast vs ground truth ----
$wb2 = New-Book-From-Csv (Join-Path $data "forecast.csv")
Export-Chart $wb2 4 1 @(3,4,5) "12-hour forecast vs ground truth (held-out rows)" "Held-out sample" "Normalised moisture" "fig3_forecast.png" 720 400
$wb2.Close($false)

$xl.Quit()
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) | Out-Null
[GC]::Collect(); [GC]::WaitForPendingFinalizers()
Write-Output "ALL CHARTS DONE"
