$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$base = Split-Path -Parent $PSScriptRoot
$source = [System.Drawing.Bitmap]::new((Join-Path $PSScriptRoot 'Original_Provided_Full_Wrap.png'))

function Add-BackElements([System.Drawing.Bitmap]$image) {
    $g = [System.Drawing.Graphics]::FromImage($image)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $green = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(238,9,43,24))
    $gold = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,239,177,40))
    $font = [System.Drawing.Font]::new('Georgia',16,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
    $g.FillRectangle($green,48,772,490,46)
    $g.DrawString('READ MORE  |  RESYINPUBLICATIONS.COM',$font,$gold,57,784)
    $font.Dispose(); $green.Dispose(); $gold.Dispose(); $g.Dispose()
}

$outFront = Join-Path $PSScriptRoot 'Motherhood_and_Social_Development_in_Africa_Front_Cover.png'
$outBack = Join-Path $PSScriptRoot 'Motherhood_and_Social_Development_in_Africa_Back_Cover.png'
$outWrap = Join-Path $PSScriptRoot 'Motherhood_and_Social_Development_in_Africa_Full_Wrap.png'

$front = $source.Clone([System.Drawing.Rectangle]::new(774,0,762,1024),[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$frontTarget = [System.Drawing.Bitmap]::new(1800,2700)
$frontTarget.SetResolution(300,300)
$fg = [System.Drawing.Graphics]::FromImage($frontTarget)
$fg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$fg.DrawImage($front,0,0,1800,2700)
$fg.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$editionFont = [System.Drawing.Font]::new('Georgia',45,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
$editionBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,239,177,40))
$editionFormat = [System.Drawing.StringFormat]::new()
$editionFormat.Alignment = [System.Drawing.StringAlignment]::Center
$fg.DrawString('2027 EDITION',$editionFont,$editionBrush,[System.Drawing.RectangleF]::new(0,2598,1800,72),$editionFormat)
$editionFormat.Dispose(); $editionBrush.Dispose(); $editionFont.Dispose()
$fg.Dispose(); $front.Dispose()
$frontTarget.Save($outFront,[System.Drawing.Imaging.ImageFormat]::Png); $frontTarget.Dispose()

$back = $source.Clone([System.Drawing.Rectangle]::new(0,0,676,1024),[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
Add-BackElements $back
$backTarget = [System.Drawing.Bitmap]::new(1800,2700)
$backTarget.SetResolution(300,300)
$bg = [System.Drawing.Graphics]::FromImage($backTarget)
$bg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$bg.DrawImage($back,0,0,1800,2700)
$bg.Dispose(); $back.Dispose()
$backTarget.Save($outBack,[System.Drawing.Imaging.ImageFormat]::Png); $backTarget.Dispose()

Add-BackElements $source
$source.Save($outWrap,[System.Drawing.Imaging.ImageFormat]::Png)
$source.Dispose()
Write-Output "Prepared 6 x 9 inch cover art PNGs and a full-wrap preview with the ISBN barcode supplied in the original artwork."
