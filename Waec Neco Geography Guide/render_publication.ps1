$ErrorActionPreference = 'Stop'
$sourcePath = Join-Path (Get-Location) 'Revision_Handbook_MASTER_FINAL_DRAFT.docx'
$masterPath = Join-Path (Get-Location) 'Revision_Handbook_6x9_Master.docx'
$pdfPath = Join-Path (Get-Location) 'Revision_Handbook_6x9_Print_Interior.pdf'
$countPath = Join-Path (Get-Location) 'FINAL_PAGE_COUNT.txt'
$mapPath = Join-Path (Get-Location) 'TOC_PAGE_MAP.json'
$logPath = Join-Path (Get-Location) 'WORD_RENDER_LOG.txt'
$word = $null
$doc = $null

function Write-Stage([string]$message) {
    $line = "$(Get-Date -Format 'HH:mm:ss') $message`r`n"
    [System.IO.File]::AppendAllText($logPath, $line, [System.Text.Encoding]::UTF8)
}

function Find-Range($document, [string]$searchText, [int]$startAt = 0) {
    $range = $document.Content.Duplicate
    $range.Start = $startAt
    $range.End = $document.Content.End
    $find = $range.Find
    $find.ClearFormatting()
    $find.Text = $searchText
    $find.Forward = $true
    $find.Wrap = 0
    $find.MatchCase = $true
    $find.MatchWholeWord = $false
    if ($find.Execute()) { return $range }
    return $null
}

function Get-Page($document, [string]$searchText, [int]$startAt = 0) {
    $range = Find-Range $document $searchText $startAt
    if ($range -eq $null) { throw "Could not locate paginated heading: $searchText" }
    return [int]$range.Information(3)
}

try {
    [System.IO.File]::WriteAllText($logPath, "", [System.Text.Encoding]::UTF8)
    Write-Stage 'Starting Word COM.'
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open($sourcePath, $false, $false)
    Write-Stage 'Document opened.'
    $doc.Repaginate()
    Write-Stage 'Initial pagination complete.'

    $pageMap = @{}
    for ($n = 1; $n -le 18; $n++) { $pageMap["Chapter $n"] = Get-Page $doc "CHAPTER $n" }
    Write-Stage 'Chapter page lookup complete.'
    $chapter18 = Find-Range $doc 'CHAPTER 18'
    foreach ($letter in @('A','B','C','D')) {
        $pattern = "Appendix $letter."
        $range = Find-Range $doc $pattern $chapter18.End
        if ($range -ne $null) { $pageMap["Appendix $letter"] = [int]$range.Information(3) }
    }
    $refRange = Find-Range $doc 'References' $chapter18.End
    if ($refRange -ne $null) { $pageMap['References'] = [int]$refRange.Information(3) }

    $titles = @(
        'Introduction to Geography','The Earth and the Solar System','Map Reading and Interpretation',
        'Rocks, Minerals and Weathering','Landforms and Their Development','Weather and Climate',
        'Vegetation, Soils and Conservation','Population Geography','Settlement Geography',
        'Economic Activities and Resources','Transportation and Communication','Trade and Tourism',
        'Manufacturing Industries','Natural Resources, Energy and Conservation','Regional Geography of Nigeria',
        'Africa and the World','Practical Geography and Fieldwork','Examination Practice and Model Answers'
    )
    for ($n = 1; $n -le 18; $n++) {
        $label = "Chapter $n. $($titles[$n-1])"
        $range = Find-Range $doc $label
        if ($range -ne $null) { $range.Text = "$label  .....  $($pageMap["Chapter $n"])" }
    }
    Write-Stage 'TOC page numbers inserted.'
    $appendixTitles = @('Formula sheet','Geography glossary','Figure index','Consolidated answer guide')
    for ($i=0; $i -lt 4; $i++) {
        $letter = [char](65+$i); $label = "Appendix $letter. $($appendixTitles[$i])"
        $range = Find-Range $doc $label
        if ($range -ne $null -and $pageMap.ContainsKey("Appendix $letter")) { $range.Text = "$label  .....  $($pageMap["Appendix $letter"])" }
    }
    $label='References'; $range=Find-Range $doc $label
    if ($range -ne $null -and $pageMap.ContainsKey('References')) { $range.Text = "$label  .....  $($pageMap['References'])" }

    $doc.Repaginate()
    Write-Stage 'Final pagination complete.'
    $pageCount = [int]$doc.ComputeStatistics(2)
    $mapJson = [ordered]@{ pages = $pageMap; total = $pageCount } | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($mapPath,$mapJson,[System.Text.Encoding]::UTF8)
    $doc.ExportAsFixedFormat($pdfPath, 17, $false, 0)
    Write-Stage 'Print PDF exported.'
    [System.IO.File]::Copy($sourcePath,$masterPath,$true)
    [System.IO.File]::WriteAllText($countPath, "Pages: $pageCount`r`nTrim: 6 x 9 inches`r`nInterior: black ink, white paper`r`n", [System.Text.Encoding]::UTF8)
    Write-Output "Saved editable master and print interior PDF. Page count: $pageCount"
}
catch {
    Write-Stage "FAILED: $($_.Exception.Message)"
    throw
}
finally {
    Write-Stage 'Closing Word.'
    if ($doc -ne $null) { $doc.Close($false) }
    if ($word -ne $null) { $word.Quit() }
}
