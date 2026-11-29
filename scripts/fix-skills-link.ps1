# Restores the .claude/skills symlink when Git for Windows wrote it as a text file.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$link = Join-Path $root '.claude\skills'

function Test-SkillsLink {
    $item = Get-Item -LiteralPath $link -Force -ErrorAction SilentlyContinue
    return [bool]($item -and $item.LinkType -eq 'SymbolicLink' -and
        (Test-Path -LiteralPath (Join-Path $link 'README.md')))
}

if (Test-SkillsLink) {
    Write-Output '.claude/skills is already a working symlink.'
    exit 0
}

$item = Get-Item -LiteralPath $link -Force -ErrorAction SilentlyContinue
if ($item -and -not $item.LinkType) {
    $isPlaceholder = -not $item.PSIsContainer -and
        (Get-Content -LiteralPath $link -Raw).Trim() -eq '../skills'
    if (-not $isPlaceholder) {
        Write-Output '.claude/skills holds other content. Move it away and run this again.'
        exit 1
    }
}

git -C $root config --replace-all core.symlinks true
if ($LASTEXITCODE -ne 0) {
    Write-Output 'Could not set core.symlinks. See the Git error above.'
    exit 1
}
if ($item) { $item.Delete() }
git -C $root checkout -- .claude/skills

if (Test-SkillsLink) {
    Write-Output 'Fixed. Restart Claude Code to load the skills.'
    exit 0
}

git -C $root config --replace-all core.symlinks false
if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link -Force }
git -C $root checkout -- .claude/skills
Write-Output 'Windows refused to create the symlink. Enable Developer Mode (Settings > System > For developers) and run this again.'
exit 1
