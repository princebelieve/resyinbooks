param([int]$PageCount=190)
$ErrorActionPreference='Stop'
$edge='C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$folder=Get-Location
$sourceHtmlPath=Join-Path $folder 'Revision_Handbook_Cover_Raster_Source.html'
$rasterPath=Join-Path $folder 'Revision_Handbook_Full_Wrap_300dpi.png'
$rasterHtmlPath=Join-Path $folder 'Revision_Handbook_Cover_Raster_Print.html'
$pdfPath=Join-Path $folder 'Revision_Handbook_Full_Wrap_Cover.pdf'
$tmpProfile=Join-Path $env:TEMP ('ResyinGeographyCoverRaster'+[guid]::NewGuid().ToString('N'))
$coverWidth=[math]::Round(12.25+$PageCount*0.002252,5)
$coverHeight=9.25
$viewportWidth=[math]::Ceiling($coverWidth*96)
$viewportHeight=[math]::Ceiling($coverHeight*96)
$sourceHtml="<!DOCTYPE html><html><head><meta charset='utf-8'><style>html,body{margin:0;padding:0;width:100vw;height:100vh;overflow:hidden}img{display:block;width:100vw;height:100vh}</style></head><body><img src='Revision_Handbook_Full_Wrap_Cover.svg' alt='Full wrap paperback cover'></body></html>"
[System.IO.File]::WriteAllText($sourceHtmlPath,$sourceHtml,[System.Text.Encoding]::UTF8)
$sourceHtml=(Resolve-Path $sourceHtmlPath).Path
$previewArgs='--headless=new --disable-gpu --no-first-run --force-device-scale-factor=3.125 --user-data-dir="'+$tmpProfile+'" --window-size='+$viewportWidth+','+$viewportHeight+' --screenshot="'+$rasterPath+'" "'+$sourceHtml+'"'
$preview=Start-Process -FilePath $edge -ArgumentList $previewArgs -WindowStyle Hidden -Wait -PassThru
if($preview.ExitCode -ne 0 -or -not(Test-Path $rasterPath)){throw 'High-resolution cover rasterisation failed.'}

$html="<!DOCTYPE html><html><head><meta charset='utf-8'><style>@page{size:$($coverWidth)in $($coverHeight)in;margin:0}html,body{margin:0;padding:0;width:$($coverWidth)in;height:$($coverHeight)in;overflow:hidden}img{display:block;width:$($coverWidth)in;height:$($coverHeight)in}</style></head><body><img src='Revision_Handbook_Full_Wrap_300dpi.png' alt='Full wrap paperback cover'></body></html>"
[System.IO.File]::WriteAllText($rasterHtmlPath,$html,[System.Text.Encoding]::UTF8)
$rasterHtml=(Resolve-Path $rasterHtmlPath).Path
$pdfProfile=Join-Path $env:TEMP ('ResyinGeographyCoverPdf'+[guid]::NewGuid().ToString('N'))
$printArgs='--headless=new --disable-gpu --no-first-run --no-pdf-header-footer --user-data-dir="'+$pdfProfile+'" --print-to-pdf="'+$pdfPath+'" "'+$rasterHtml+'"'
$print=Start-Process -FilePath $edge -ArgumentList $printArgs -WindowStyle Hidden -Wait -PassThru
if($print.ExitCode -ne 0 -or -not(Test-Path $pdfPath)){throw 'Cover PDF rendering failed.'}
& python (Join-Path $folder 'patch_cover_dimensions.py') $pdfPath $PageCount
Add-Type -AssemblyName System.Drawing
$bitmap=[System.Drawing.Bitmap]::new($rasterPath)
$dpiX=[math]::Round($bitmap.Width/$coverWidth,2); $dpiY=[math]::Round($bitmap.Height/$coverHeight,2)
$bitmap.Dispose()
Write-Output "Created cover PDF. Raster artwork: $($dpiX) x $($dpiY) pixels per inch; file size $((Get-Item $pdfPath).Length) bytes."
