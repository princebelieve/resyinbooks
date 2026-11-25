$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$folder=Get-Location
$sourcePath=Join-Path $folder 'Revision_Handbook_Full_Wrap_300dpi.png'
$previewPath=Join-Path $folder 'COVER_PREVIEW.png'
$source=[System.Drawing.Bitmap]::new($sourcePath)
try {
    $width=1200
    $height=[int][math]::Round($width*$source.Height/$source.Width)
    $preview=[System.Drawing.Bitmap]::new($width,$height)
    try {
        $graphics=[System.Drawing.Graphics]::FromImage($preview)
        try {
            $graphics.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $graphics.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $graphics.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $graphics.DrawImage($source,0,0,$width,$height)
            $preview.Save($previewPath,[System.Drawing.Imaging.ImageFormat]::Png)
        } finally { $graphics.Dispose() }
    } finally { $preview.Dispose() }
} finally { $source.Dispose() }
Write-Output "Created exact-edge cover preview: $previewPath"
