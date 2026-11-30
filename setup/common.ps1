# Shared by the normal and the Docker setup. Keep this file plain ASCII.

$Todo = New-Object System.Collections.ArrayList

function Step($m) { Write-Host "`n== $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "   OK   $m" -ForegroundColor Green }
function Warn($m) { Write-Host "   TODO $m" -ForegroundColor Yellow; [void]$Todo.Add($m) }
function Fail($m) { Write-Host "   FAIL $m" -ForegroundColor Red; [void]$Todo.Add("Fix: $m") }
function Say($lines) { foreach ($l in $lines) { Write-Host "   $l" } }
function Ask($prompt, $default = '') {
    try { $a = Read-Host -Prompt "   $prompt" } catch { $a = '' }   # no console: use the default
    if ($a) { return $a.Trim() } else { return $default }
}
function AskSecret($prompt) {
    if ([Console]::IsInputRedirected) { return Ask $prompt }
    try { $s = Read-Host -Prompt "   $prompt" -AsSecureString } catch { return '' }
    return ([Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))).Trim()
}

function Get-EnvValue($file, $name) {
    if (-not (Test-Path $file)) { return '' }
    $line = Get-Content $file | ForEach-Object { $_.TrimStart([char]0xFEFF) } | Where-Object { $_ -match "^\s*$name=" } | Select-Object -First 1
    if ($line) { return ($line -replace "^\s*$name=", '').Trim() } else { return '' }
}
function Set-EnvValue($file, $name, $value) {
    $lines = @(Get-Content $file)
    if ($lines | Where-Object { $_ -match "^\s*$name=" }) {
        $lines = $lines | ForEach-Object { if ($_ -match "^\s*$name=") { "$name=$value" } else { $_ } }
    } else { $lines += "$name=$value" }
    [IO.File]::WriteAllLines($file, [string[]]$lines, (New-Object Text.UTF8Encoding($false)))
}

# ---------------------------------------------------------------- Firebase key
# Returns '' when the file is a usable key for this website, otherwise what is wrong.
function Test-FirebaseKey($path, $root) {
    try { $key = Get-Content -Raw -LiteralPath $path -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop }
    catch { return 'it could not be read as a JSON file' }
    if ($key.type -ne 'service_account' -or -not $key.private_key) { return 'it is not a Firebase service-account key' }
    $web = Join-Path $root 'frontend\src\firebase.js'
    if ((Get-Content -Raw $web) -match 'projectId:\s*"([^"]+)"' -and $key.project_id -ne $Matches[1]) {
        return "it belongs to the Firebase project '$($key.project_id)', but the website uses '$($Matches[1])' (frontend\src\firebase.js)"
    }
    return ''
}

function Request-FirebaseKey($root) {
    $dest = Join-Path $root 'booklog-firebase-key.json'
    if (Test-Path $dest) {
        $problem = Test-FirebaseKey $dest $root
        if ($problem) { Warn "booklog-firebase-key.json is in the folder, but $problem. Sign-in will not work." }
        else { Ok 'booklog-firebase-key.json is in place' }
        return
    }
    Say @(
        'This secret file lets people sign in. Without it you can still browse and search.',
        'How to get it:',
        '  A) Ask the project owners to send you booklog-firebase-key.json privately.',
        '  B) Use your own Firebase project: console.firebase.google.com > create a project >',
        '     Authentication > enable Google. Add a Web app and copy its settings into',
        '     frontend\src\firebase.js. Then Project settings > Service accounts >',
        '     Generate new private key.',
        'Never put this file on GitHub or send it to people you do not trust.',
        '',
        'To add it now: drag the file into this window and press Enter.',
        'To skip: just press Enter. You can run setup.bat again later.'
    )
    for ($try = 1; $try -le 3; $try++) {
        $path = (Ask 'Key file') -replace '^&\s*', ''
        $path = $path.Trim().Trim('"').Trim("'")
        if (-not $path) { break }
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { Write-Host '   No file there. Try again, or press Enter to skip.' -ForegroundColor Yellow; continue }
        $problem = Test-FirebaseKey $path $root
        if ($problem) { Write-Host "   That file will not work: $problem." -ForegroundColor Yellow; continue }
        Copy-Item -LiteralPath $path -Destination $dest
        Ok 'copied into the project folder as booklog-firebase-key.json'
        return
    }
    Warn 'No Firebase key, so nobody can sign in yet. Add it and run setup.bat again.'
}

# ---------------------------------------------------------------- OpenAI key
function Request-OpenAIKey($file) {
    if (Get-EnvValue $file 'OPENAI_API_KEY') {
        Ok "an OpenAI key is already saved. To change it, edit $file"
        return
    }
    Say @(
        'Only the chatbot needs it. Chatting spends the credits of whoever owns the key,',
        'so use your own: platform.openai.com > API keys > Create new secret key',
        '(the account needs billing set up).',
        'Paste it and press Enter (it stays hidden), or just press Enter to skip.'
    )
    $v = AskSecret 'OpenAI API key'
    if ($v) { Set-EnvValue $file 'OPENAI_API_KEY' $v; Ok "saved in $file" }
    else { Ok "skipped. Everything except the chatbot works. To add it later, edit $file" }
}
