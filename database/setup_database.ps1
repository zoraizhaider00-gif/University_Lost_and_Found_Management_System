# ============================================================================
#  setup_database.ps1 - one-step database setup on Windows
# ============================================================================
#  Run it from the project folder (VS Code terminal):
#
#      powershell -ExecutionPolicy Bypass -File database\setup_database.ps1
#
#  It asks for:
#    1. your MySQL root password (the one you chose when installing MySQL)
#    2. a NEW password for the application user "lostfound_user"
#  Then it:
#    * runs database\database_setup.sql with that password (creates the database
#      university_lost_and_found and the user lostfound_user);
#    * writes DB_NAME, DB_USER and DB_PASSWORD into backend\.env
#      (every other line of .env stays as it is).
#  The passwords are typed hidden, are not shown, and are not saved anywhere
#  except DB_PASSWORD in backend\.env (which Git ignores).
# ============================================================================
$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $PSScriptRoot
$setupSql = Join-Path $PSScriptRoot "database_setup.sql"
$envFile = Join-Path $project "backend\.env"

# --- find mysql.exe -------------------------------------------------------------
$mysql = (Get-Command mysql -ErrorAction SilentlyContinue).Source
if (-not $mysql) {
    $mysql = Get-ChildItem "C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $mysql) { throw "mysql.exe was not found. Install MySQL Server first." }
if (-not (Test-Path $envFile)) { throw "backend\.env is missing. Copy backend\.env.example to backend\.env first." }
Write-Host "Using $mysql"

function Read-Secret([string]$prompt) {
    $secure = Read-Host -Prompt $prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

# --- passwords --------------------------------------------------------------------
$rootPw = Read-Secret "MySQL root password"
while ($true) {
    $appPw = Read-Secret "New password for lostfound_user (8+ characters, no quotes, backslash, # or spaces)"
    if ($appPw.Length -lt 8 -or $appPw -match "['`"\\#\s``]") {
        Write-Host "Not accepted: use at least 8 characters, without quotes, backslash, # or spaces." -ForegroundColor Yellow
        continue
    }
    $again = Read-Secret "Type it again"
    if ($again -ceq $appPw) { break }
    Write-Host "The two passwords are different. Try again." -ForegroundColor Yellow
}

# --- run database_setup.sql with the new password ----------------------------------
$tmp = Join-Path $env:TEMP ("lostfound_setup_" + [guid]::NewGuid().ToString("N") + ".sql")
try {
    $sql = [IO.File]::ReadAllText($setupSql).Replace("CHANGE_ME_TO_A_STRONG_PASSWORD", $appPw)
    [IO.File]::WriteAllText($tmp, $sql, (New-Object Text.UTF8Encoding $false))
    $env:MYSQL_PWD = $rootPw
    & $mysql -u root -h 127.0.0.1 --default-character-set=utf8mb4 -e "source $($tmp -replace '\\','/')"
    if ($LASTEXITCODE -ne 0) { throw "MySQL reported an error (see above). Nothing was written to .env." }
    # also make sure an existing user gets the new password
    $alter = "ALTER USER 'lostfound_user'@'localhost' IDENTIFIED BY '$appPw'; ALTER USER 'lostfound_user'@'127.0.0.1' IDENTIFIED BY '$appPw';"
    & $mysql -u root -h 127.0.0.1 -e $alter
    if ($LASTEXITCODE -ne 0) { throw "Could not set the password of lostfound_user." }
}
finally {
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
}

# --- check the new user can log in ---------------------------------------------------
$env:MYSQL_PWD = $appPw
try { & $mysql -u lostfound_user -h 127.0.0.1 -N -e "SELECT CONCAT('Connected as lostfound_user to ', DATABASE()) FROM DUAL" university_lost_and_found }
finally { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
if ($LASTEXITCODE -ne 0) { throw "lostfound_user could not log in." }

# --- update backend\.env (only the three DB lines) ------------------------------------
$values = @{ "DB_NAME" = "university_lost_and_found"; "DB_USER" = "lostfound_user"; "DB_PASSWORD" = "'$appPw'" }
$lines = [Collections.Generic.List[string]]([IO.File]::ReadAllLines($envFile))
foreach ($key in $values.Keys) {
    $index = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match "^\s*$key\s*=") { $index = $i; break } }
    if ($index -ge 0) { $lines[$index] = "$key=$($values[$key])" } else { $lines.Add("$key=$($values[$key])") }
}
[IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding $false))
$rootPw = $null; $appPw = $null; $again = $null

Write-Host ""
Write-Host "Done. Database university_lost_and_found is ready and backend\.env is updated." -ForegroundColor Green
Write-Host "Next: cd backend; venv\Scripts\python.exe manage.py migrate"
