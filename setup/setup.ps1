# The one setup for BookLog (run it through setup.bat): asks which way you want it.
#
#   -Mode normal | docker   skip the question
#   Options for the normal setup: -DemoData, -SkipNeo4j, -PgPort 5433
param([ValidateSet('', 'normal', 'docker')][string]$Mode = '', [switch]$DemoData, [switch]$SkipNeo4j, [int]$PgPort = 5432)

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not $Mode) {
    Write-Host ''
    Write-Host '=============================================================' -ForegroundColor Cyan
    Write-Host ' BookLog setup' -ForegroundColor Cyan
    Write-Host '=============================================================' -ForegroundColor Cyan
    Write-Host @'

 There are two ways to run BookLog. Pick one.

 [1] NORMAL setup
     You install the programs yourself first:
     Python, Node.js, PostgreSQL, Neo4j Desktop, MongoDB.
     Website: http://localhost:5173

 [2] DOCKER setup (easiest on a new computer)
     You install only Docker Desktop. Everything else comes inside Docker.
     First run downloads several GB. Website: http://localhost:5175

 The two keep separate data. Setup is safe to run again.
 Both can use these (setup asks, and you can skip them):
   - Firebase key file : needed to sign in
   - OpenAI API key    : needed only for the chatbot

'@
    try { $answer = (Read-Host -Prompt ' Type 1 or 2, then press Enter').Trim() } catch { $answer = '' }
    switch ($answer) {
        '1' { $Mode = 'normal' }
        '2' { $Mode = 'docker' }
        default { Write-Host "`n Nothing was changed. Run setup.bat again and type 1 or 2." -ForegroundColor Yellow; exit 1 }
    }
}

if ($Mode -eq 'docker') { & (Join-Path $Here 'docker.ps1') -Action Setup }
else { & (Join-Path $Here 'normal.ps1') -DemoData:$DemoData -SkipNeo4j:$SkipNeo4j -PgPort $PgPort }
exit $LASTEXITCODE
