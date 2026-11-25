$ErrorActionPreference='Stop'
$edge='C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$htmlPath=(Resolve-Path (Join-Path (Get-Location) 'Revision_Handbook_Print.html')).Path
$pdfPath=Join-Path (Get-Location) 'Revision_Handbook_6x9_Print_Interior.pdf'
$profile=Join-Path $env:TEMP 'ResyinGeographyEdgeProfile'
$argumentLine='--headless=new --disable-gpu --no-first-run --no-pdf-header-footer --user-data-dir="'+$profile+'" --print-to-pdf="'+$pdfPath+'" "'+$htmlPath+'"'
$proc=Start-Process -FilePath $edge -ArgumentList $argumentLine -WindowStyle Hidden -Wait -PassThru
if($proc.ExitCode -ne 0){throw "Edge PDF renderer returned exit code $($proc.ExitCode)."}
if(-not(Test-Path $pdfPath)){throw 'Edge completed without writing the PDF.'}
Write-Output "Created $pdfPath ($((Get-Item $pdfPath).Length) bytes)."
