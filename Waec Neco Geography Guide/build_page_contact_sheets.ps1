$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=(Get-Location).Path
$inputDir=Join-Path $root 'PAGE_QC'
$outputDir=Join-Path $root 'PAGE_CONTACT_SHEETS'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$files=Get-ChildItem -LiteralPath $inputDir -Filter 'page_*.png' | Sort-Object Name
if($files.Count -ne 108){throw "Expected 108 rendered pages, found $($files.Count)."}
$columns=3; $rows=3; $cellW=258; $cellH=392; $margin=14; $labelH=22
for($start=0;$start -lt $files.Count;$start+=9){
    $canvas=[System.Drawing.Bitmap]::new(($columns*$cellW+($columns+1)*$margin),($rows*$cellH+($rows+1)*$margin))
    $graphics=[System.Drawing.Graphics]::FromImage($canvas)
    $graphics.Clear([System.Drawing.Color]::White)
    $font=[System.Drawing.Font]::new('Arial',10,[System.Drawing.FontStyle]::Bold)
    $brush=[System.Drawing.SolidBrush]::new([System.Drawing.Color]::Black)
    try {
        for($i=0;$i -lt 9 -and ($start+$i) -lt $files.Count;$i++){
            $file=$files[$start+$i]
            $col=$i%$columns; $row=[math]::Floor($i/$columns)
            $x=$margin+$col*($cellW+$margin); $y=$margin+$row*($cellH+$margin)
            $graphics.DrawString("Page $([int]$file.BaseName.Substring(5))",$font,$brush,$x,$y)
            $img=[System.Drawing.Image]::FromFile($file.FullName)
            try {
                $dest=[System.Drawing.Rectangle]::new($x,$y+$labelH,$cellW,$cellH-$labelH)
                $graphics.DrawImage($img,$dest)
            } finally { $img.Dispose() }
        }
        $sheet=[int]($start/9+1)
        $target=Join-Path $outputDir ("contact_{0:D2}.png" -f $sheet)
        $canvas.Save($target,[System.Drawing.Imaging.ImageFormat]::Png)
    } finally { $brush.Dispose();$font.Dispose();$graphics.Dispose();$canvas.Dispose() }
}
Write-Output "Created 12 contact sheets for all 108 pages in $outputDir."
