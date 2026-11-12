# Met a jour le sommaire de chaque .docx du dossier DOCUMENTATION puis exporte le PDF (Microsoft Word requis).
# Usage : powershell -ExecutionPolicy Bypass -File exporter_pdf.ps1 [partie_du_nom]
param([string]$Filtre = "")
$ErrorActionPreference = "Stop"
$dossier = Split-Path -Parent $PSScriptRoot
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    foreach ($f in Get-ChildItem -LiteralPath $dossier -Filter "*.docx") {
        if ($f.Name.StartsWith('~$')) { continue }
        if ($Filtre -and -not $f.Name.ToLower().Contains($Filtre.ToLower())) { continue }
        $doc = $word.Documents.Open($f.FullName, $false, $false)
        $doc.Repaginate()
        foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
        $null = $doc.Fields.Update()
        foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
        $doc.Save()
        $pdf = [IO.Path]::ChangeExtension($f.FullName, ".pdf")
        $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
        $pages = $doc.ComputeStatistics(2)
        $doc.Close(0)
        Write-Output ("OK " + $f.Name + " (" + $pages + " pages)")
    }
} finally {
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
