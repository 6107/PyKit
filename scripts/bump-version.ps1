# Bump the project version with Commitizen (commit + tag v<version>, CHANGELOG updated).
# Version scheme: <robotpy version>.postN, i.e. YYYY.MINOR.PATCH with optional PEP 440 suffix (e.g. 2027.1.0b1.post1).
# Run from an up-to-date, clean 'main' (releases are published only from main).
# Exit codes: 0 = success, 1 = bump failed, 2 = blocked - needs a decision.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Version,
    [switch]$AllowBranch,
    [switch]$AllowDirty
)

$root = (git rev-parse --show-toplevel) -replace '/', '\'
Push-Location $root
try {
    $branch = (git rev-parse --abbrev-ref HEAD).Trim()
    if ($branch -ne 'main' -and -not $AllowBranch) {
        Write-Host "ACTION REQUIRED: on '$branch', not 'main'. Releases are published only from main." -ForegroundColor Yellow
        exit 2
    }
    if (-not $AllowDirty -and -not [string]::IsNullOrWhiteSpace((git status --porcelain))) {
        Write-Host "ACTION REQUIRED: working tree is not clean; Commitizen commits the bump." -ForegroundColor Yellow
        exit 2
    }
    if ($Version -notmatch '^\d{4}\.\d+\.\d+((a|b|rc)\d+)?(\.post\d+)?$') {
        Write-Host "ACTION REQUIRED: '$Version' is not YYYY.MINOR.PATCH[aN|bN|rcN][.postN]." -ForegroundColor Yellow
        exit 2
    }
    Write-Host "==> Bumping to $Version (Commitizen)" -ForegroundColor Cyan
    uv run cz bump $Version --yes --check-consistency
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
