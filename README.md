# Murloc Setup — Windows 11 Fresh Setup Guide

Reproducible checklist, commands, and scripts to bring a fresh **Windows 11 Pro** installation (configured here on a **Dell Latitude 5400** — Intel Core i5-8365U, Intel UHD 620, 16 GB RAM) to the exact same state.

---

## 1. Install Apps via `winget`

Run in PowerShell (note: `Blizzard.BattleNet` prompts for an install location — pass `-l "C:\Program Files (x86)\Battle.net"`):

### Games & Launchers
```powershell
$games = @(
  "RiotGames.LeagueOfLegends.EUW",
  "Valve.Steam",
  "ElectronicArts.EADesktop",
  "EpicGames.EpicGamesLauncher",
  "Roblox.Roblox",
  "osk.tetr",
  "ppy.osu",
  "HearthSim.HearthstoneDeckTracker",
  "Google.PlayGames",
  "Discord.Discord"
)
foreach ($id in $games) {
  winget install --id $id -e --accept-package-agreements --accept-source-agreements
}

# Battle.net requires an explicit install directory
winget install --id Blizzard.BattleNet -e -l "C:\Program Files (x86)\Battle.net" --accept-package-agreements --accept-source-agreements
```

### Dev, Media & Utilities
```powershell
$tools = @(
  "Microsoft.VisualStudioCode",
  "GodotEngine.GodotEngine",
  "Git.Git",
  "GitHub.cli",
  "astral-sh.uv",
  "OpenAI.Codex",
  "Anthropic.ClaudeCode",
  "OBSProject.OBSStudio",
  "VideoLAN.VLC",
  "Anki.Anki",
  "LibreHardwareMonitor.LibreHardwareMonitor",
  "Google.GoogleDrive",
  "Dell.CommandConfigure"
)
foreach ($id in $tools) {
  winget install --id $id -e --accept-package-agreements --accept-source-agreements
}
```

### Optional Web Apps (Chrome PWAs)
Google does not provide native Windows desktop apps for Photos/Maps/Gmail. In Chrome, open the site and click **Install page as app** (`⋮ → Cast, save, and share → Install page as app`):
- Google Photos (`https://photos.google.com`)
- Google Maps (`https://maps.google.com`)
- WhatsApp Web (`https://web.whatsapp.com`) — if you prefer a lightweight PWA over the Store app

---

## 2. Remove Bloatware

### Uninstall Microsoft OneDrive
```powershell
Stop-Process -Name "OneDrive" -Force -ErrorAction SilentlyContinue
$od = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\OneDrive\*\OneDriveSetup.exe" | Select-Object -First 1
if ($od) { Start-Process -FilePath $od.FullName -ArgumentList "/uninstall" -Wait }
```

### Uninstall Microsoft Edge (EEA / EU Regions)
Microsoft blocks silent CLI removal of Edge (`exit code 532`). On EEA Windows 11 installations:
- Open **Settings → Apps → Installed apps → Microsoft Edge → `⋯` → Uninstall**
- Keep **Microsoft Edge WebView2 Runtime** installed (other Windows apps depend on it).

---

## 3. Windows 11 UI, Touchpad & Taskbar Tweaks

### Disable Precision Touchpad Natural Scrolling (Immediate, No Reboot)
Switches two-finger scrolling from *"Down motion scrolls up"* to traditional *"Down motion scrolls down"* via Win32 `SPI_SETTOUCHPADPARAMETERS`:

```powershell
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class TouchpadSet {
    [StructLayout(LayoutKind.Sequential)]
    public struct TOUCHPAD_PARAMETERS_V1 {
        public uint versionNumber, maxSupportedContacts, legacyTouchpadFeatures;
        public uint flags1, flags2, sensitivityLevel, cursorSpeed;
        public uint feedbackIntensity, clickForceSensitivity;
        public uint rightClickZoneWidth, rightClickZoneHeight;
    }
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, ref TOUCHPAD_PARAMETERS_V1 pvParam, uint fWinIni);
}
"@
$tp = New-Object TouchpadSet+TOUCHPAD_PARAMETERS_V1
$tp.versionNumber = 1
$size = [System.Runtime.InteropServices.Marshal]::SizeOf($tp)
[TouchpadSet]::SystemParametersInfo(0x00AE, $size, [ref]$tp, 0) | Out-Null
$tp.flags2 = $tp.flags2 -bor 0x200
[TouchpadSet]::SystemParametersInfo(0x00AF, $size, [ref]$tp, 3) | Out-Null
```

### Taskbar Left-Alignment, Clean Desktop & Tray Icons
```powershell
$adv = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"

# Align taskbar to the left
Set-ItemProperty -Path $adv -Name "TaskbarAl" -Type DWord -Value 0

# Hide all desktop icons & disable far-corner "Show desktop" button
Set-ItemProperty -Path $adv -Name "HideIcons" -Type DWord -Value 1
Set-ItemProperty -Path $adv -Name "TaskbarSd" -Type DWord -Value 0

# Hide app names on the taskbar (combines windows of the same app; 2 = separate windows with labels)
Set-ItemProperty -Path $adv -Name "TaskbarGlomLevel" -Type DWord -Value 0
Set-ItemProperty -Path $adv -Name "MMTaskbarGlomLevel" -Type DWord -Value 0

# Show all registered tray icons directly on the taskbar
Set-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer" -Name "EnableAutoTray" -Type DWord -Value 0
Get-ChildItem "HKCU:\Control Panel\NotifyIconSettings" | ForEach-Object {
    Set-ItemProperty -Path $_.PSPath -Name "IsPromoted" -Type DWord -Value 1
}

# Keep WhatsApp, Phone Link & Google Drive inside the ^ menu
Get-ChildItem "HKCU:\Control Panel\NotifyIconSettings" | ForEach-Object {
    if ((Get-ItemProperty $_.PSPath).ExecutablePath -match 'WhatsApp|PhoneExperienceHost|GoogleDriveFS') {
        Set-ItemProperty -Path $_.PSPath -Name "IsPromoted" -Type DWord -Value 0
    }
}

# Disable Bluetooth notification area tray icon (Bluetooth remains enabled in Win+A Quick Settings)
New-Item -Path "HKCU:\Control Panel\Bluetooth" -Force | Out-Null
Set-ItemProperty -Path "HKCU:\Control Panel\Bluetooth" -Name "Notification Area Icon" -Type DWord -Value 0

# Disable Windows Security tray icon (Windows Defender antivirus stays fully active)
Stop-Process -Name "SecurityHealthSystray" -Force -ErrorAction SilentlyContinue
New-Item -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" -Force | Out-Null
Set-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" -Name "SecurityHealth" -Type Binary -Value ([byte[]](3,0,0,0,0,0,0,0,0,0,0,0))
Get-ChildItem "HKCU:\Control Panel\NotifyIconSettings" | ForEach-Object {
    $p = Get-ItemProperty $_.PSPath
    if ($p.ExecutablePath -match 'SecurityHealthSystray|explorer\.exe') {
        Set-ItemProperty -Path $_.PSPath -Name "IsPromoted" -Type DWord -Value 0
    }
}

# Restart Explorer to apply immediately
Stop-Process -Name "explorer" -Force
```

---

## 4. Dell Latitude 5400 BIOS Tweaks (via Dell Command | Configure)

Run in an **Administrator** PowerShell after installing `Dell.CommandConfigure`:

```powershell
$cctk = "C:\Program Files (x86)\Dell\Command Configure\X86_64\cctk.exe"

# Multimedia / special keys by default (hold Fn for F1-F12)
& $cctk --FnLock=Enable
& $cctk --FnLockMode=DisableStandard

# Cap battery charge between 50% and 80% for battery longevity
& $cctk --PrimaryBattChargeCfg=Custom:50-80

# Enable Intel Virtualization (VT-x & VT-d) for WSL2 / VMs / WSA
& $cctk --Virtualization=Enable
& $cctk --VtForDirectIo=Enabled

# Minimal Fastboot
& $cctk --Fastboot=Minimal

# Enable CPU C-States for cooler & quieter idle (takes full effect after reboot)
& $cctk --CStatesCtrl=Enabled
```

> **Note:** Keep **Secure Boot** and **TPM 2.0** enabled in BIOS — both Windows 11 and League of Legends (Riot Vanguard) require them.

### Live Thermal / Fan Mode System Tray Switcher (Zero-UAC)
Included in [`scripts/ThermalTray.ps1`](./scripts/ThermalTray.ps1) and [`scripts/LaunchHidden.vbs`](./scripts/LaunchHidden.vbs):
- Adds a color-coded system tray icon (**Q** Quiet / **O** Optimized / **U** Ultra Performance / **C** Cool).
- Left-click or right-click to switch Dell BIOS thermal profiles live with no reboot, no CMD flash, and no UAC prompt.
- Install by placing both files in `%USERPROFILE%\Tools\DellThermalTray\` and registering an elevated logon Scheduled Task (`DellThermalTray`):

```powershell
# Run once as Administrator
$dir = "$env:USERPROFILE\Tools\DellThermalTray"
$vbs = Join-Path $dir "LaunchHidden.vbs"
$user = "$env:USERDOMAIN\$env:USERNAME"

$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbs`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName "DellThermalTray" -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
Start-ScheduledTask -TaskName "DellThermalTray"
```

---

## 5. AI Desktop Control (`Windows-MCP`) for Antigravity, Claude CLI & Codex CLI

Install `windows-mcp` as a fast persistent `uv` tool:

```powershell
uv tool install windows-mcp
uv tool update-shell
```

### Antigravity (`%USERPROFILE%\.gemini\config\mcp_config.json`)
```json
{
  "mcpServers": {
    "windows-mcp": {
      "command": "windows-mcp",
      "args": ["serve"]
    }
  }
}
```
*(Or use the full path `C:\\Users\\<you>\\.local\\bin\\windows-mcp.exe`.)*

### Claude CLI
```powershell
claude mcp add -s user windows-mcp -- "$env:USERPROFILE\.local\bin\windows-mcp.exe" serve
claude mcp list
```

### OpenAI Codex CLI
```powershell
codex mcp add windows-mcp -- "$env:USERPROFILE\.local\bin\windows-mcp.exe" serve
codex mcp list
```

---

## 6. Android Subsystem (`WSABuilds`) & Optional WSL2

### WSABuilds (Android 13 + Google Play Store, Windows 11 x64)
1. Download the latest Windows 11 x64 `GApps-13.0-NoAmazon.7z` build from [MustardChef/WSABuilds](https://github.com/MustardChef/WSABuilds/releases) (tested with **LTS Build #8** — `Windows_11_2407.40000.4.0_LTS_8`).
2. Extract to a permanent folder (e.g., `%USERPROFILE%\Tools\WSA\`) using `tar -xf <archive>.7z -C <folder>`.
3. Run `Run.bat` inside the extracted folder (enables Virtual Machine Platform if needed and registers WSA).

### WSL2 (Optional)
Run in an **Administrator** terminal and reboot:
```powershell
wsl --install
```
