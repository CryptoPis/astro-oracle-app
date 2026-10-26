# A backup of the production database (pg_dump, custom format) into D:\AST\backups, newest 4 kept.
# The URL is read from an environment variable and never printed. Weekly, and before every deploy.
#
#   $env:DATABASE_URL = "<Neon connection string, as Neon shows it>"     # this window only
#   .\scripts\backup_db.ps1 -Direct                                       # -Direct: Neon's direct host (pg_dump needs it)
#   Remove-Item Env:DATABASE_URL                                          # forget the URL afterwards
param(
    [string]$UrlVar = "DATABASE_URL",
    [switch]$Direct,
    [string]$Out = "D:\AST\backups",
    [int]$Keep = 4,
    [string]$PgBin = ""
)
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$argsList = @("-m", "scripts.backup_db", "--var", $UrlVar, "--out", $Out, "--keep", $Keep)
if ($Direct) { $argsList += "--direct" }
if ($PgBin) { $argsList += @("--pg-bin", $PgBin) }
Push-Location $root
try { & $py @argsList; exit $LASTEXITCODE } finally { Pop-Location }
