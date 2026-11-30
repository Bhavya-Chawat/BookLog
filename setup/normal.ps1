# The normal (no Docker) setup. Run it through setup.bat and choose 1. It is safe to run again.
#
#   1. Checks that Python, Node.js and PostgreSQL are installed
#   2. Creates backend/.env and asks for the Neo4j password, MongoDB URL and OpenAI key
#   3. Installs the Python and npm packages
#   4. PostgreSQL: if there is no "booklog" database yet, restores the catalogue
#      snapshot (books, authors, genres, publishers, mood tags; no users) and
#      creates the booklog_app / booklog_reports roles.
#      An existing "booklog" database is never changed, so its users and activity stay.
#   5. Neo4j: rebuilds the graph from PostgreSQL
#   6. Checks MongoDB, the Firebase key and the OpenAI key, and lists what is still missing
#
# Options (setup.bat passes them on):
#   -DemoData    also add 16 demo readers with sample activity (otherwise you are asked)
#   -SkipNeo4j   don't rebuild the Neo4j graph
#   -PgPort 5433 PostgreSQL listens on another port
param([switch]$DemoData, [switch]$SkipNeo4j, [int]$PgPort = 5432)

$ErrorActionPreference = 'Continue'
$Root    = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Backend = Join-Path $Root 'backend'
$EnvFile = Join-Path $Backend '.env'
$Venv    = Join-Path $Backend 'venv\Scripts\python.exe'
. (Join-Path $Root 'setup\common.ps1')

function Test-Port($port) {
    $c = New-Object Net.Sockets.TcpClient
    try { return $c.ConnectAsync('localhost', $port).Wait(1500) -and $c.Connected } catch { return $false } finally { $c.Close() }
}

Write-Host @'

 NORMAL SETUP: have these ready
   - Installed: Python 3.10+, Node.js 20.19+ (LTS), PostgreSQL 15+,
     Neo4j Desktop and MongoDB Community Server
     (during PostgreSQL's install, write down the "postgres" password)
   - Neo4j Desktop: create a database, give it a password, press Start
   - Optional: the Firebase key file (sign-in) and an OpenAI key (chatbot)

 Setup asks for each value as it goes. Press Enter to skip optional ones.
 Your answers are saved in backend\.env, which never goes to GitHub.
 It does not delete an existing database, its users or their activity.
'@

# ---------------------------------------------------------------- prerequisites
Step 'Checking what is installed'
$missing = $false
$pyVer = $null
try { $pyVer = (& python --version 2>$null) | Out-String } catch {}
if ($pyVer -match 'Python 3\.(\d+)' -and [int]$Matches[1] -ge 10) { Ok $pyVer.Trim() }
else { Fail 'Python 3.10 or newer is missing. Install it from python.org and tick "Add python.exe to PATH".'; $missing = $true }

$nodeVer = $null
try { $nodeVer = (& node --version 2>$null) | Out-String } catch {}
if ($nodeVer -match 'v(\d+)\.(\d+)' -and ([int]$Matches[1] -ge 23 -or ([int]$Matches[1] -eq 22 -and [int]$Matches[2] -ge 12) -or ([int]$Matches[1] -eq 20 -and [int]$Matches[2] -ge 19))) { Ok "Node.js $($nodeVer.Trim())" }
else { Fail 'Node.js 20.19+ or 22.12+ is missing. Install the LTS version from nodejs.org.'; $missing = $true }

$pgBin = Get-ChildItem 'C:\Program Files\PostgreSQL\*\bin\psql.exe' -ErrorAction SilentlyContinue |
         Sort-Object { $v = 0; [void][int]::TryParse((Split-Path (Split-Path $_.FullName) -Leaf), [ref]$v); $v } -Descending |
         Select-Object -First 1 | ForEach-Object { Split-Path $_.FullName }
if (-not $pgBin) { $cmd = Get-Command psql -ErrorAction SilentlyContinue; if ($cmd) { $pgBin = Split-Path $cmd.Source } }
if ($pgBin) { Ok "PostgreSQL ($pgBin)" }
else { Fail 'PostgreSQL is missing. Install PostgreSQL 15 or newer from postgresql.org (EDB installer) and remember the postgres password.'; $missing = $true }

if ($missing) {
    Write-Host "`nInstall what is missing above, open a new window, and run setup.bat again." -ForegroundColor Red
    exit 1
}

# ---------------------------------------------------------------- env file
Step 'backend/.env (settings and passwords, never committed)'
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $Backend '.env.example') $EnvFile
    Ok 'created from .env.example'
} else { Ok 'exists; only empty values are asked for' }
if (-not (Get-EnvValue $EnvFile 'NEO4J_PASSWORD')) {
    $v = Ask 'Neo4j password (the one you gave your Neo4j database; Enter to skip for now)'
    if ($v) { Set-EnvValue $EnvFile 'NEO4J_PASSWORD' $v; Ok 'Neo4j password saved' }
    else { Warn 'NEO4J_PASSWORD is empty in backend/.env. Add it, then run setup.bat again.' }
}
if (-not (Get-EnvValue $EnvFile 'MONGO_URL')) {
    $v = Ask 'MongoDB URL (Enter for a local MongoDB: mongodb://localhost:27017)' 'mongodb://localhost:27017'
    Set-EnvValue $EnvFile 'MONGO_URL' $v; Ok "MONGO_URL = $v"
}
Step 'OpenAI key (chatbot, optional)'
Request-OpenAIKey $EnvFile

Step 'Firebase key file (sign-in, optional)'
Request-FirebaseKey $Root

# ---------------------------------------------------------------- python + node
Step 'Python packages (backend/venv)'
if (-not (Test-Path $Venv)) { python -m venv (Join-Path $Backend 'venv') }
if (Test-Path $Venv) {
    & $Venv -m pip install -q --disable-pip-version-check -r (Join-Path $Backend 'requirements.txt')
    if ($LASTEXITCODE -eq 0) { Ok 'installed' } else { Fail 'pip install failed (see the error above)' }
} else { Fail 'could not create backend/venv' }

Step 'Frontend packages (frontend/node_modules)'
Push-Location (Join-Path $Root 'frontend')
npm install --no-audit --no-fund --loglevel=error
if ($LASTEXITCODE -eq 0) { Ok 'installed' } else { Fail 'npm install failed (see the error above)' }
Pop-Location

# ---------------------------------------------------------------- postgres
Step 'PostgreSQL'
$pgOk = $false
$svc = Get-Service 'postgresql*' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($svc -and $svc.Status -ne 'Running') {
    try { Start-Service $svc.Name -ErrorAction Stop; Ok "started the $($svc.Name) service" }
    catch { Warn "The $($svc.Name) service is stopped. Start it in services.msc (or run setup.bat as administrator)." }
}
$psql = Join-Path $pgBin 'psql.exe'
$env:PGCONNECT_TIMEOUT = '5'
$env:PGHOST = 'localhost'
$env:PGPORT = "$PgPort"
$env:PGUSER = 'postgres'
if (-not $env:PGPASSWORD) {
    $sec = Read-Host -Prompt '   Password of the PostgreSQL "postgres" user (chosen when you installed PostgreSQL)' -AsSecureString
    $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
}
function Sql($db, $sql) { & $psql -d $db -tAqc $sql }
if ((Sql 'postgres' 'SELECT 1') -ne '1') {
    Fail "could not log in as postgres on localhost:$PgPort. Wrong password, or PostgreSQL is not running. Run setup.bat again."
} else {
    $pgOk = $true
    Ok "logged in as postgres on localhost:$PgPort"
    if ((Sql 'postgres' "SELECT 1 FROM pg_database WHERE datname = 'booklog'") -eq '1') {
        Ok 'database "booklog" already exists. Left as it is (nothing restored, no users or activity removed).'
    } else {
        Write-Host '   unzipping the catalogue snapshot...'
        Expand-Archive -Path (Join-Path $Root 'database\booklog-database.zip') -DestinationPath (Join-Path $Root 'database') -Force
        & (Join-Path $pgBin 'createdb.exe') booklog
        Write-Host '   restoring books, authors, genres, publishers and mood tags...'
        & (Join-Path $pgBin 'pg_restore.exe') --no-owner --no-privileges -d booklog (Join-Path $Root 'database\booklog.dump')
        if ($LASTEXITCODE -ne 0) { Fail 'pg_restore reported errors (see above)' }
        # roles: the API logs in as booklog_app (not a superuser, so row-level security applies);
        # booklog_reports owns the report views. 004 also fills the report views.
        foreach ($m in '003_app_role.sql', '004_report_role.sql') {
            & $psql -d booklog -q -v ON_ERROR_STOP=1 -f (Join-Path $Backend "db\migrations\$m")
            if ($LASTEXITCODE -ne 0) { Fail "$m failed" }
        }
        # empty tables start their ids at 1 again (the first person to sign up is user 1)
        $reset = @'
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT s.oid::regclass AS seq, t.oid::regclass AS tbl, a.attname AS col
           FROM pg_class s JOIN pg_depend d ON d.objid = s.oid AND d.deptype IN ('a', 'i')
           JOIN pg_class t ON t.oid = d.refobjid
           JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
           WHERE s.relkind = 'S' LOOP
    EXECUTE format('SELECT setval(%L, COALESCE((SELECT max(%I) FROM %s), 0) + 1, false)', r.seq, r.col, r.tbl);
  END LOOP;
END $$;
'@
        & $psql -d booklog -q -v ON_ERROR_STOP=1 -c (($reset -split "`r?`n") -join ' ') | Out-Null
        $counts = Sql 'booklog' "SELECT (SELECT count(*) FROM book) || ' books, ' || (SELECT count(*) FROM author) || ' authors, ' || (SELECT count(*) FROM users) || ' users'"
        if ((Sql 'booklog' 'SELECT count(*) > 0 FROM book') -eq 't') { Ok "restored: $counts" } else { Fail 'the restore produced no books' }
    }
    # mood tags (TAG / BOOK_TAG). The snapshot has them; this only runs for databases made before them.
    if ((Sql 'booklog' "SELECT to_regclass('public.mood_rule') IS NOT NULL") -ne 't') {
        & $psql -d booklog -q -v ON_ERROR_STOP=1 -f (Join-Path $Backend 'db\migrations\005_mood_tags.sql') | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok 'mood tags added' } else { Fail '005_mood_tags.sql failed' }
    }
    # exact rating totals and the reading-goal date rule; adds a column, keeps all data
    if ((Sql 'booklog' "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'book' AND column_name = 'rating_sum'") -eq '0') {
        & $psql -d booklog -q -v ON_ERROR_STOP=1 -f (Join-Path $Backend 'db\migrations\006_rating_sum.sql') | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok 'rating totals added' } else { Fail '006_rating_sum.sql failed' }
    }
    # NLP vectors and the self-learning taste model; only adds tables
    if ((Sql 'booklog' "SELECT to_regclass('public.user_model') IS NULL") -eq 't') {
        & $psql -d booklog -q -v ON_ERROR_STOP=1 -f (Join-Path $Backend 'db\migrations\007_intelligence.sql') | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok 'NLP and taste-model tables added' } else { Fail '007_intelligence.sql failed' }
    }
    # booklog_app needs a password, because PostgreSQL on Windows asks for one
    if ((Get-EnvValue $EnvFile 'DATABASE_URL') -notmatch 'booklog_app:[^@]+@') {
        $appPw = -join ((48..57) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
        Sql 'postgres' "ALTER ROLE booklog_app WITH LOGIN PASSWORD '$appPw'" | Out-Null
        Set-EnvValue $EnvFile 'DATABASE_URL' "postgresql://booklog_app:$appPw@localhost:$PgPort/booklog"
        Ok 'booklog_app password set and saved in backend/.env'
    } else { Ok 'DATABASE_URL in backend/.env already has a password' }

    # optional demo readers (never added unless asked; never removes anyone)
    $demoCount = Sql 'booklog' "SELECT count(*) FROM users WHERE firebase_uid LIKE 'demo\_%'"
    if ($demoCount -eq '0' -and (Test-Path $Venv)) {
        $add = $DemoData
        if (-not $add) { $add = (Ask 'Add 16 demo readers with diaries, follows and lists, so feeds and analytics have data? (y/N)' 'n') -match '^(y|yes)$' }
        if ($add) {
            & $Venv (Join-Path $Backend 'scripts\seed_demo_users.py')
            if ($LASTEXITCODE -eq 0) { Ok 'demo readers added' } else { Fail 'seed_demo_users.py failed' }
        } else { Ok 'no demo readers (add them later with backend\scripts\seed_demo_users.py)' }
    }
}
Remove-Item Env:PGPASSWORD, Env:PGHOST, Env:PGPORT, Env:PGUSER -ErrorAction SilentlyContinue

# ---------------------------------------------------------------- nlp
Step 'NLP book vectors'
if ($pgOk -and (Test-Path $Venv)) {
    # a few curated books had text from the wrong Wikipedia page; only those are changed
    & $Venv (Join-Path $Backend 'scripts\fix_wrong_descriptions.py') apply
    if ($LASTEXITCODE -ne 0) { Fail 'fix_wrong_descriptions.py failed' }
    Write-Host '   building vectors for new books (the first run downloads a small model and takes 15 minutes or more)...'
    & $Venv (Join-Path $Backend 'scripts\build_nlp.py')
    if ($LASTEXITCODE -eq 0) { Ok 'book vectors ready' } else { Fail 'build_nlp.py failed (search by feeling stays off until it succeeds)' }
}

# ---------------------------------------------------------------- neo4j
Step 'Neo4j'
$neoPort = if ((Get-EnvValue $EnvFile 'NEO4J_URI') -match ':(\d+)\s*$') { [int]$Matches[1] } else { 7687 }
if ($SkipNeo4j) { Ok 'skipped (-SkipNeo4j)' }
elseif (-not (Test-Port $neoPort)) {
    Warn "Neo4j is not running on localhost:$neoPort. Start your database in Neo4j Desktop (password = NEO4J_PASSWORD in backend/.env), then run setup.bat again."
} elseif (-not (Get-EnvValue $EnvFile 'NEO4J_PASSWORD')) {
    Warn 'Neo4j is running, but NEO4J_PASSWORD is empty in backend/.env. Add it and run setup.bat again.'
} elseif ($pgOk -and (Test-Path $Venv)) {
    Write-Host '   rebuilding the graph from PostgreSQL (about a minute)...'
    & $Venv (Join-Path $Backend 'scripts\sync_neo4j.py')
    if ($LASTEXITCODE -eq 0) { Ok 'graph rebuilt' } else { Fail 'sync_neo4j.py failed (is NEO4J_PASSWORD in backend/.env right?)' }
}

# ---------------------------------------------------------------- mongo, firebase, openai
Step 'MongoDB'
$mongo = Get-EnvValue $EnvFile 'MONGO_URL'
if ($mongo -match '^mongodb\+srv://') {
    if ($mongo -match '<|USER:PASSWORD') { Warn 'MONGO_URL in backend/.env still has a placeholder.' }
    else { Ok 'using MongoDB Atlas (Atlas > Network Access must allow your IP)' }
} elseif ($mongo -match 'localhost|127\.0\.0\.1') {
    if (Test-Port 27017) { Ok 'local MongoDB is running on localhost:27017' }
    else { Warn 'MongoDB is not running on localhost:27017. Install MongoDB Community Server, or start the "MongoDB" service in services.msc.' }
} else { Warn 'MONGO_URL is empty in backend/.env.' }

Write-Host "`n=================================================" -ForegroundColor Cyan
if ($Todo.Count -eq 0) { Write-Host 'All set.' -ForegroundColor Green }
else {
    Write-Host 'Setup finished. Still to do:' -ForegroundColor Yellow
    $i = 1; foreach ($t in $Todo) { Write-Host "  $i. $t"; $i++ }
    Write-Host 'Fix these, then run setup.bat again (choose 1).' -ForegroundColor Yellow
}
Write-Host @'

 Next:
   1. Start your database in Neo4j Desktop.
   2. Double-click run.bat. The website opens at http://localhost:5173
      (all three databases: http://localhost:8000/health)
   3. To become admin: sign in on the website once, then run in this folder:
      backend\venv\Scripts\python.exe backend\scripts\make_admin.py your_username
   Keys: run setup.bat again to add a missing one, or edit backend\.env.
'@
