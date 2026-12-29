$ErrorActionPreference = 'Stop'
$path = Join-Path (Get-Location) 'static\index.html'
if (-not (Test-Path $path)) { throw 'STOP: Run this script from the DocuMind project folder.' }
$content = [System.IO.File]::ReadAllText($path)
$old = "tag.textContent=obj.value?'Review':'Missing';lab.append(tag);"
$new = "tag.textContent=obj.value?((obj.validation_level||'Unrated')+' · Review'):'Missing';tag.title=obj.validation_reason||'No validation details';tag.className='validation-'+(obj.validation_level||'unrated').toLowerCase();lab.append(tag);"
$css = '.field label small.validation-high{color:#087f72}.field label small.validation-medium{color:#a16a25}.field label small.validation-low{color:#ae4234}.field label small.validation-unrated{color:#657780}'
if ($content.Contains($new)) { Write-Host 'Confidence UI already installed. No changes made.'; exit 0 }
if (-not $content.Contains($old)) { throw 'STOP: Expected UI code not found; no changes made.' }
if ($content.Contains($css)) { throw 'STOP: CSS already present but JS differs; no changes made.' }
if (-not $content.Contains('</style>')) { throw 'STOP: CSS insertion point missing; no changes made.' }
$backup = "$path.backup-$(Get-Date -Format yyyyMMdd-HHmmss)"
Copy-Item -LiteralPath $path -Destination $backup -ErrorAction Stop
$content = $content.Replace($old,$new).Replace('</style>',"$css`n</style>")
[System.IO.File]::WriteAllText($path,$content,[System.Text.UTF8Encoding]::new($false))
Write-Host "Updated: $path"
Write-Host "Backup: $backup"
Write-Host 'Confidence labels now show High / Medium / Low and explanations on hover.'
