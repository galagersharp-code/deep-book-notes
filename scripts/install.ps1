# Install deep-book-notes into every AI agent's skill-discovery path on Windows.
# Prefers Directory Junctions (no admin rights needed, one source of truth);
# falls back to a copy. Junctions avoid the file-copy drift problem.
#
# Usage (PowerShell):
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -DryRun
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Copy

param(
    [switch]$DryRun,
    [switch]$Copy
)

$ErrorActionPreference = "Stop"
$SkillName = "deep-book-notes"
$Src = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$HomeDir = $env:USERPROFILE

$Targets = @(
    @{ Label = "Claude Code";         Path = "$HomeDir\.claude\skills\$SkillName" },
    @{ Label = "Codex/Cursor/Gemini"; Path = "$HomeDir\.agents\skills\$SkillName" },
    @{ Label = "OpenAI Codex";        Path = "$HomeDir\.codex\skills\$SkillName" },
    @{ Label = "Cursor";              Path = "$HomeDir\.cursor\skills\$SkillName" },
    @{ Label = "Gemini CLI";          Path = "$HomeDir\.gemini\skills\$SkillName" },
    @{ Label = "GitHub Copilot";      Path = "$HomeDir\.copilot\skills\$SkillName" },
    @{ Label = "Windsurf";            Path = "$HomeDir\.codeium\windsurf\skills\$SkillName" },
    @{ Label = "WorkBuddy";           Path = "$HomeDir\.workbuddy\skills\$SkillName" },
    @{ Label = "ZCode (user)";        Path = "$HomeDir\.zcode\skills\$SkillName" },
    @{ Label = "TRAE (user)";         Path = "$HomeDir\.trae\skills\$SkillName" }
)

Write-Host "Source: $Src"
Write-Host "Installing personal/global skill paths for all agents:"

foreach ($t in $Targets) {
    $target = $t.Path
    $parent = Split-Path -Parent $target
    # Never install onto the source itself (e.g. running from ~/.workbuddy/skills).
    if (Test-Path $target) {
        $targetResolved = (Resolve-Path $target).Path
        if ($targetResolved -eq $Src) {
            Write-Host "  $($t.Label): this IS the source, skip"
            continue
        }
    }
    if ($DryRun) {
        Write-Host ("  {0,-22} {1}" -f $t.Label, $target)
        continue
    }
    if (-not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    if (Test-Path $target) {
        $item = Get-Item $target -Force
        if ($item.LinkType -eq "Junction" -and $item.Target -eq $Src) {
            Write-Host "  $($t.Label): already linked"
            continue
        }
        $bak = "$target.bak." + (Get-Date -Format "yyyyMMddHHmmss")
        Rename-Item -Path $target -NewName $bak -Force
        Write-Host "  $($t.Label): backed up -> $bak"
    }
    if (-not $Copy) {
        try {
            New-Item -ItemType Junction -Path $target -Target $Src -ErrorAction Stop | Out-Null
            Write-Host "  $($t.Label): linked (junction) -> $target"
            continue
        } catch {
            Write-Host "  $($t.Label): junction failed, falling back to copy"
        }
    }
    Copy-Item -Path $Src -Destination $target -Recurse -Force
    Write-Host "  $($t.Label): copied -> $target"
}

Write-Host "Done. Restart each agent so it rediscovers skills."
Write-Host "For project-local install, clone/copy into <project>\.agents\skills\$SkillName\"
