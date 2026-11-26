param([Parameter(Mandatory=$true)][int]$PageCount)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$spine = [Math]::Max(75,[int][Math]::Round($PageCount * 0.75))
$base = $PSScriptRoot
$back = [System.Drawing.Bitmap]::new((Join-Path $base 'Motherhood_and_Social_Development_in_Africa_Back_Cover.png'))
$front = [System.Drawing.Bitmap]::new((Join-Path $base 'Motherhood_and_Social_Development_in_Africa_Front_Cover.png'))
$canvas = [System.Drawing.Bitmap]::new(3600+$spine,2700,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$canvas.SetResolution(300,300)
$g = [System.Drawing.Graphics]::FromImage($canvas)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.DrawImage($back,0,0,1800,2700)
$spineX = 1800
$spineBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,9,43,24))
$g.FillRectangle($spineBrush,$spineX,0,$spine,2700)
$g.DrawImage($front,1800+$spine,0,1800,2700)
$state = $g.Save()
$g.TranslateTransform([single]($spineX+$spine/2),1350)
$g.RotateTransform(-90)
$brush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,239,177,40))
$font = [System.Drawing.Font]::new('Georgia',24,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
$format = [System.Drawing.StringFormat]::new()
$format.Alignment = [System.Drawing.StringAlignment]::Center
$g.DrawString('MOTHERHOOD AND SOCIAL DEVELOPMENT IN AFRICA  |  2027',$font,$brush,[System.Drawing.RectangleF]::new(-1280,-18,2560,36),$format)
$g.Restore($state)
$out = Join-Path $base 'Motherhood_and_Social_Development_in_Africa_Full_Wrap.png'
$canvas.Save($out,[System.Drawing.Imaging.ImageFormat]::Png)
$format.Dispose(); $font.Dispose(); $brush.Dispose(); $spineBrush.Dispose(); $g.Dispose(); $canvas.Dispose(); $back.Dispose(); $front.Dispose()
Write-Output "Full-wrap preview assembled; calculated spine: $spine px at 300 ppi."
