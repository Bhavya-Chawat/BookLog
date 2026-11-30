# Docker way of running BookLog. setup.bat uses -Action Setup; run.bat uses Start and Stop.
# Keep this file plain ASCII.
param([ValidateSet('Setup', 'Start', 'Stop')][string]$Action = 'Setup', [switch]$NoBrowser)

$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
. (Join-Path $Root 'setup\common.ps1')
$Settings = Join-Path $Root 'docker\settings.env'
$KeyFile = Join-Path $Root 'booklog-firebase-key.json'
Set-Location $Root

function Test-Engine { docker info --format '{{.ServerVersion}}' > $null 2> $null; return $LASTEXITCODE -eq 0 }

function Assert-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Say @(
            'Docker Desktop is not installed. Do this:',
            '  1. Download it from https://www.docker.com/products/docker-desktop/',
            '  2. Install it. If it asks, turn on WSL 2, then restart the computer.',
            '     (If it says virtualization is off, turn it on in the BIOS settings.)',
            '  3. Open Docker Desktop and wait until it says it is running.',
            '  4. Run setup.bat again and choose 2.'
        )
        exit 1
    }
    if (-not (Test-Engine)) {
        $app = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        if (Test-Path $app) { Write-Host '   starting Docker Desktop, this can take a minute or two...'; Start-Process $app }
        for ($i = 0; $i -lt 36 -and -not (Test-Engine); $i++) { Start-Sleep -Seconds 5 }
        if (-not (Test-Engine)) {
            Say @('Docker is not running. Open Docker Desktop, finish anything it asks for,',
                  'wait until it says it is running, then try again.')
            exit 1
        }
    }
    Ok 'Docker is running'
}

function Start-BookLog {
    if (-not (Test-Path $Settings)) { Copy-Item (Join-Path $Root 'docker\settings.env.example') $Settings }
    if (Test-Path $KeyFile) { Copy-Item $KeyFile (Join-Path $Root 'docker\keys\') -Force }
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) {
        Fail 'Docker could not start BookLog. Read the messages above (or run: docker compose logs). Check your internet and disk space, then try again.'
        exit 1
    }
    # the sign-in key is read when the API starts, so restart it in case it was already running
    docker compose restart api > $null 2> $null
    Write-Host '   waiting for BookLog to answer...'
    for ($i = 0; $i -lt 90; $i++) {
        try {
            $h = Invoke-RestMethod -Uri 'http://localhost:8010/health' -TimeoutSec 5
            if ($h.postgres -and $h.neo4j -and $h.mongodb) { Ok 'BookLog is running and all three databases are connected'; return }
        } catch {}
        Start-Sleep -Seconds 2
    }
    Fail 'BookLog did not answer in time. See what happened with: docker compose logs api'
    exit 1
}

if ($Action -eq 'Stop') {
    Assert-Docker
    docker compose down
    if ($LASTEXITCODE -eq 0) { Ok 'BookLog stopped. Your Docker data is kept.' } else { Fail 'could not stop BookLog' }
    exit $LASTEXITCODE
}

if ($Action -eq 'Setup') {
    Write-Host @'

 DOCKER SETUP: 5 steps
   1. Check Docker Desktop
   2. Firebase key file (for sign-in)      you can skip
   3. OpenAI key (for the chatbot)         you can skip
   4. Sample readers (for a demo)          you can skip
   5. Download, build and start BookLog

 You do NOT need Python, Node.js or any database installed.
 You need internet, and several GB of free disk space.
 You never have to type a database password.
'@
    Step '1 of 5: Docker Desktop'
}
Assert-Docker

if ($Action -eq 'Setup') {
    if (-not (Test-Path $Settings)) { Copy-Item (Join-Path $Root 'docker\settings.env.example') $Settings }
    Step '2 of 5: Firebase key file'
    Request-FirebaseKey $Root
    Step '3 of 5: OpenAI key'
    Request-OpenAIKey $Settings
    Step '4 of 5: Sample readers'
    if ((Get-EnvValue $Settings 'DEMO_DATA') -eq 'yes') { Ok 'sample readers are already switched on' }
    else {
        Say 'Adds 16 made-up readers with diaries, follows and lists, so feeds and analytics have data.'
        if ((Ask 'Add them? (y/N)' 'n') -match '^(y|yes)$') { Set-EnvValue $Settings 'DEMO_DATA' 'yes'; Ok 'they will be added' }
        else { Ok 'no sample readers' }
    }
    Step '5 of 5: Download, build and start'
    Say 'The first time this can take a long while. Leave this window open.'
}

Start-BookLog
if (-not $NoBrowser -and -not $env:BOOKLOG_NO_BROWSER) { Start-Process 'http://localhost:5175' }

Write-Host @'

 =============================================================
  BookLog (Docker) is ready:  http://localhost:5175
 =============================================================
  All three databases : http://localhost:8010/health
  API documentation   : http://localhost:8010/docs
  Neo4j Browser       : http://localhost:7475

  First run only: "search by feeling" covers the whole catalogue after the
  meaning data is built (half an hour or more). Watch it with:
      docker compose logs -f nlp

  To become admin: sign in on the website once, find your username on your
  profile, then run this in the BookLog folder:
      docker compose exec api python scripts/make_admin.py your_username

  Next time : double-click run.bat to start or stop BookLog.
  Keys      : run setup.bat again to add a missing key, or edit docker\settings.env
              and then start BookLog with run.bat.
  Your data : stays on this computer after stopping or shutting down.
              "docker compose down -v" ERASES it.
'@
if ($Todo.Count -gt 0) {
    Write-Host '  Still to do:' -ForegroundColor Yellow
    $i = 1; foreach ($t in $Todo) { Write-Host "   $i. $t"; $i++ }
}
exit 0
