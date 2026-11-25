param([Parameter(Mandatory=$true)][string]$PdfName,[Parameter(Mandatory=$true)][string]$PngName)
$ErrorActionPreference='Stop'
$edge='C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$pdfPath=(Resolve-Path (Join-Path (Get-Location) $PdfName)).Path
$pngPath=Join-Path (Get-Location) $PngName
$profile=Join-Path $env:TEMP ('ResyinGeoPdfPreview'+[guid]::NewGuid().ToString('N'))
$argumentLine='--headless=new --disable-gpu --no-first-run --user-data-dir="'+$profile+'" --window-size=900,1200 --screenshot="'+$pngPath+'" "'+$pdfPath+'"'
$proc=Start-Process -FilePath $edge -ArgumentList $argumentLine -WindowStyle Hidden -Wait -PassThru
if($proc.ExitCode -ne 0 -or -not(Test-Path $pngPath)){throw 'Edge PDF preview render failed.'}
Write-Output "Created $pngPath ($((Get-Item $pngPath).Length) bytes)."
