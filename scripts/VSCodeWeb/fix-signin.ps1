# VS Code's Windows web server comes without the browser version of some built-in extensions, so GitHub sign-in
# (Settings Sync) fails with "Timed out waiting for authentication provider 'github' to register".
# Where that file is missing, this removes the "browser" entry, so the normal version runs on the server instead.
# Runs at every logon (task VSCodeWeb), because each VS Code update downloads new files.
Get-ChildItem "$PSScriptRoot\data\serve-web\*\extensions\*\package.json" -ErrorAction SilentlyContinue | ForEach-Object {
    $package = Get-Content $_.FullName -Raw | ConvertFrom-Json -AsHashtable
    if (-not ($package.browser -is [string] -and $package.main)) { return }
    $file = Join-Path $_.DirectoryName $package.browser
    if ((Test-Path $file -PathType Leaf) -or (Test-Path "$file.js")) { return }
    $package.Remove('browser')
    [IO.File]::WriteAllText($_.FullName, ($package | ConvertTo-Json -Depth 60))
    "Fixed $($_.Directory.Name)"
}
