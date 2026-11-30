try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    Write-Host "Word.Application COM object successfully created"
    $docPath = (Resolve-Path "docs\ADCS_Master_Project_Handbook.docx").Path
    $pdfPath = [System.IO.Path]::ChangeExtension($docPath, ".pdf")
    $doc = $word.Documents.Open($docPath)
    $wdFormatPDF = 17
    $doc.SaveAs([ref]$pdfPath, [ref]$wdFormatPDF)
    $doc.Close()
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
    Write-Host "Generated PDF successfully at $pdfPath"
} catch {
    Write-Host "Word COM error: $_"
}
