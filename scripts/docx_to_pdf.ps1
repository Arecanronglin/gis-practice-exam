param(
  [Parameter(Mandatory = $true)][string]$Docx,
  [string]$Pdf = ""
)
# 用本机 Word（COM）把答题报告 docx 转成 PDF，并打印页数/文件大小。
# 用法:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\docx_to_pdf.ps1 -Docx "C:\...\报告.docx"
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\docx_to_pdf.ps1 -Docx "a.docx" -Pdf "a.pdf"
# 备选：DSH 的 document_convert 工具（docx → pdf），或 LibreOffice（如已安装）。

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Docx)) { Write-Host "找不到 docx: $Docx" -ForegroundColor Red; exit 1 }
$src = (Resolve-Path -LiteralPath $Docx).Path
if (-not $Pdf) { $Pdf = [IO.Path]::ChangeExtension($src, '.pdf') }
$pdfFull = [IO.Path]::GetFullPath($Pdf)
$outDir = Split-Path -Parent $pdfFull
if ($outDir -and -not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
if (Test-Path -LiteralPath $pdfFull) {
  try { Remove-Item -LiteralPath $pdfFull -Force } catch { Write-Host "无法覆盖已有 PDF（可能正被打开）: $pdfFull" -ForegroundColor Red; exit 1 }
}

$word = $null; $doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $doc = $word.Documents.Open($src, $false, $true)   # ConfirmConversions=false, ReadOnly=true
  $doc.ExportAsFixedFormat($pdfFull, 17)              # 17 = wdExportFormatPDF
  $pages = $doc.ComputeStatistics(2)                  # 2 = wdStatisticPages
  $doc.Close($false); $doc = $null
  $word.Quit(); $word = $null
  if (Test-Path -LiteralPath $pdfFull) {
    $fi = Get-Item -LiteralPath $pdfFull
    Write-Host ("[OK] {0}  ({1:N1} MB, {2} 页)" -f $fi.FullName, ($fi.Length / 1MB), $pages) -ForegroundColor Green
    exit 0
  } else {
    Write-Host "转换后没有生成 PDF（检查 Word 是否弹出对话框/文件是否被占用）" -ForegroundColor Red
    exit 1
  }
} catch {
  Write-Host ("Word 转 PDF 失败: " + $_.Exception.Message) -ForegroundColor Red
  Write-Host "备选：DSH document_convert 工具，或先手动在 Word 里 文件→另存为→PDF。"
  exit 1
} finally {
  if ($doc) { try { $doc.Close($false) } catch {} }
  if ($word) { try { $word.Quit() } catch {} }
  try { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) } catch {}
}
