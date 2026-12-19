# Build a local VSIX from these two files using only PowerShell 7 and .NET.
$ErrorActionPreference = 'Stop'
$pkg = Get-Content "$PSScriptRoot\package.json" -Raw | ConvertFrom-Json
$zip = Join-Path $env:TEMP ("project-cli-" + [Guid]::NewGuid().ToString('N') + ".vsix")
$archive = [IO.Compression.ZipFile]::Open($zip, 'Create')
function Write-PackageEntry($name, $value) {
    $stream = [IO.StreamWriter]::new($archive.CreateEntry($name).Open())
    try { $stream.Write($value) } finally { $stream.Dispose() }
}
try {
    Write-PackageEntry '[Content_Types].xml' @"
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="json" ContentType="application/json"/>
  <Default Extension="js" ContentType="application/javascript"/>
  <Default Extension="vsixmanifest" ContentType="text/xml"/>
</Types>
"@
    Write-PackageEntry 'extension.vsixmanifest' @"
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="$($pkg.name)" Version="$($pkg.version)" Publisher="$($pkg.publisher)" />
    <DisplayName>$($pkg.displayName)</DisplayName>
    <Description>$($pkg.description)</Description>
    <Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="$($pkg.engines.vscode)" /></Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" /></Assets>
</PackageManifest>
"@
    foreach ($file in 'package.json','extension.js') {
        Write-PackageEntry "extension/$file" ([IO.File]::ReadAllText("$PSScriptRoot\$file"))
    }
} finally { $archive.Dispose() }
try {
    code --install-extension "$zip" --force
    if ($LASTEXITCODE) { throw 'VS Code extension installation failed.' }
} finally { Remove-Item -LiteralPath $zip }
