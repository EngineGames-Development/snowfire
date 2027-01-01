# Installs snowfire for the current user, without admin rights:
#   irm https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.ps1 | iex
# Run it again to update.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $url = 'https://github.com/EngineGames-Development/snowfire/releases/latest/download/snowfire.py'

    # Without Python, "python" can be a stub that only opens the Microsoft Store, so try it out
    $python = $null
    foreach ($name in 'python', 'py') {
        if (-not (Get-Command $name -CommandType Application -ErrorAction SilentlyContinue)) { continue }
        try { $found = & $name -c 'import sys; print(sys.version_info >= (3, 10))' } catch { $found = '' }
        if ("$found".Trim() -eq 'True') { $python = $name; break }
    }
    if (-not $python) { throw 'snowfire needs Python 3.10 or newer. Get it from https://www.python.org/downloads/ and run this again.' }

    $dir = Join-Path $HOME '.local\bin'
    New-Item -ItemType Directory -Force $dir | Out-Null
    $new = Join-Path $dir 'snowfire.new.py'
    Invoke-WebRequest -UseBasicParsing $url -OutFile $new
    $version = & $python $new --version
    if ($LASTEXITCODE -ne 0) { Remove-Item $new; throw 'The downloaded file does not run.' }
    Move-Item -Force $new (Join-Path $dir 'snowfire.py')
    Set-Content -Encoding Ascii (Join-Path $dir 'snowfire.cmd') "@$python `"%~dp0snowfire.py`" %*"
    Write-Host "Installed $version in $dir"

    # Edit the raw registry value, so entries such as %USERPROFILE%\bin stay as they are
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    try {
        $path = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
        $known = $path -split ';' | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') }
        if ($known -notcontains $dir) {
            $key.SetValue('Path', ((@($path.TrimEnd(';'), $dir) | Where-Object { $_ }) -join ';'), 'ExpandString')
            # Setting any variable this way tells Windows that the environment changed
            [Environment]::SetEnvironmentVariable('SNOWFIRE_INSTALL', '1', 'User')
            [Environment]::SetEnvironmentVariable('SNOWFIRE_INSTALL', $null, 'User')
            Write-Host "Added $dir to your PATH"
        }
    } finally { $key.Close() }
    if (($env:Path -split ';') -notcontains $dir) { $env:Path += ";$dir" }
    Write-Host 'Start it with: snowfire'
}
