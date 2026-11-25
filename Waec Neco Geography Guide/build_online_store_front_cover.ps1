$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing

$folder=(Get-Location).Path
$source=Join-Path $folder 'Revision_Handbook_Full_Wrap_300dpi.png'
$destination=Join-Path $folder 'Revision_Handbook_Online_Store_Front_Cover.png'
$bitmap=[System.Drawing.Bitmap]::new($source)
try {
    # Cover SVG viewBox: 1249.322 x 925 units. Trim panel starts after the
    # 6.125-inch back panel and 0.24322-inch spine; remove 0.125-inch bleed.
    $fullWidth=1249.322
    $fullHeight=925.0
    $left=636.822
    $top=12.5
    $trimWidth=600.0
    $trimHeight=900.0
    $x=[int][math]::Round($left/$fullWidth*$bitmap.Width)
    $y=[int][math]::Round($top/$fullHeight*$bitmap.Height)
    $width=[int][math]::Round($trimWidth/$fullWidth*$bitmap.Width)
    $height=[int][math]::Round($trimHeight/$fullHeight*$bitmap.Height)
    $rect=[System.Drawing.Rectangle]::new($x,$y,$width,$height)
    $front=$bitmap.Clone($rect,[System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try { $front.Save($destination,[System.Drawing.Imaging.ImageFormat]::Png) }
    finally { $front.Dispose() }
    Write-Output "Created $destination at $($width)x$($height) pixels, cropped to the 6 x 9 inch front trim."
}
finally { $bitmap.Dispose() }
