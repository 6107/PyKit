# Push the commit + tag created by bump-version.ps1. Pushing the v<version> tag starts the Release workflow.
# Review CHANGELOG.md before running this.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Version)

$root = (git rev-parse --show-toplevel) -replace '/', '\'
Push-Location $root
try {
    $tag = "v$Version"
    git rev-parse $tag *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ACTION REQUIRED: tag '$tag' not found; run bump-version.ps1 -Version $Version first." -ForegroundColor Yellow
        exit 2
    }
    git push
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    git push origin $tag
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
