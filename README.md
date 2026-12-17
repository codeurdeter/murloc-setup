# Murloc Setup

How to bring a fresh **Windows 11 Pro** install to the same state as my PC (Dell Latitude 5400, i5-8365U, 16 GB RAM).

Run everything in **PowerShell 7**, top to bottom. Blocks marked 🛡️ need an **Administrator** window. [`AGENTS.md`](./AGENTS.md) holds the exact current state and the rules for AI agents.

1. [Apps](#1-apps)
2. [Remove bloat](#2-remove-bloat)
3. [Windows settings](#3-windows-settings)
4. [Taskbar and tray](#4-taskbar-and-tray)
5. [Background tools](#5-background-tools)
6. [Dell BIOS](#6-dell-bios)
7. [WSL, Docker and Android](#7-wsl-docker-and-android)
8. [AI tools](#8-ai-tools)
9. [Browser](#9-browser)

---

## 1. Apps

```powershell
$apps = @(
  # Games
  "RiotGames.LeagueOfLegends.EUW", "Valve.Steam", "ElectronicArts.EADesktop",
  "EpicGames.EpicGamesLauncher", "Roblox.Roblox", "osk.tetr", "ppy.osu",
  "HearthSim.HearthstoneDeckTracker", "Google.PlayGames", "Discord.Discord",
  # Dev
  "Microsoft.PowerShell", "Microsoft.VisualStudioCode", "GodotEngine.GodotEngine",
  "Git.Git", "GitHub.cli", "astral-sh.uv",
  # AI
  "Anthropic.ClaudeCode", "OpenAI.Codex", "Google.AntigravityCLI",
  # Utilities
  "7zip.7zip", "Microsoft.PowerToys", "OBSProject.OBSStudio", "VideoLAN.VLC",
  "Anki.Anki", "Google.GoogleDrive", "Dell.CommandConfigure"
)
foreach ($id in $apps) {
  winget install --id $id -e --accept-package-agreements --accept-source-agreements
}

# Battle.net needs an install folder
winget install --id Blizzard.BattleNet -e -l "C:\Program Files (x86)\Battle.net" --accept-package-agreements --accept-source-agreements

# WhatsApp (Microsoft Store)
winget install --id 9NKSQGP7F2NH -s msstore --accept-package-agreements --accept-source-agreements
```

## 2. Remove bloat

```powershell
# OneDrive
Stop-Process -Name OneDrive -Force -ErrorAction SilentlyContinue
$od = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\OneDrive\*\OneDriveSetup.exe" | Select-Object -First 1
if ($od) { Start-Process $od.FullName -ArgumentList "/uninstall" -Wait }
```

By hand, in **Settings → Apps → Installed apps**:
- Microsoft Edge (can only be removed in the EU). **Keep Edge WebView2 Runtime**, other apps need it.
- Clipchamp, Bing News, Bing Weather, Solitaire, Outlook, To Do, Feedback Hub, Teams.

## 3. Windows settings

Run this helper first. Sections 3 and 4 both use it.

```powershell
function Set-Reg($Path, $Name, $Value, $Type = "DWord") {
  if (-not (Test-Path $Path)) { New-Item $Path -Force | Out-Null }
  Set-ItemProperty $Path $Name $Value -Type $Type
}
$cv  = "HKCU:\Software\Microsoft\Windows\CurrentVersion"
$adv = "$cv\Explorer\Advanced"
```

### Desktop, File Explorer and Start menu

```powershell
Set-Reg $adv HideIcons 1         # no desktop icons
Set-Reg $adv HideFileExt 0       # show file extensions
Set-Reg $adv Hidden 1            # show hidden files
Set-Reg $adv Start_TrackDocs 0   # no recent files in Start
Set-Reg $adv Start_TrackProgs 0  # no app tracking in Start

# Classic right-click menu
reg add "HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32" /f /ve
```

### 🛡️ Caps Lock as Ctrl (after a reboot)

```powershell
Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Keyboard Layout" "Scancode Map" `
  ([byte[]](0,0,0,0, 0,0,0,0, 2,0,0,0, 0x1D,0,0x3A,0, 0,0,0,0)) -Type Binary
```

To undo it, delete the `Scancode Map` value and reboot.

### 🛡️ Hibernate when the lid closes

```powershell
powercfg /hibernate on
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 2
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 2
powercfg /setactive SCHEME_CURRENT
```

### Touchpad: turn off natural scrolling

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

## 4. Taskbar and tray

Open each app once first, so Windows knows its tray icon. Uses `Set-Reg`, `$cv` and `$adv` from section 3.

```powershell
Set-Reg $adv TaskbarAl 0               # icons at the start, not centered
Set-Reg $adv TaskbarGlomLevel 0        # no app names (2 = separate windows, with names)
Set-Reg $adv MMTaskbarGlomLevel 0
Set-Reg $adv TaskbarSd 0               # no "Show desktop" corner
Set-Reg $adv TaskbarMn 0               # no Chat
Set-Reg $adv ShowCopilotButton 0       # no Copilot
Set-Reg "$cv\Search" SearchboxTaskbarMode 0   # no search box

# Show tray icons, except these. With the ^ menu off, hidden icons disappear completely.
$hide = 'WhatsApp|PhoneExperienceHost|GoogleDriveFS|\\steam\.exe|\\Battle\.net\.exe|\\Discord\.exe|SecurityHealthSystray|explorer\.exe|MoNotificationUx'
Set-Reg "$cv\Explorer" EnableAutoTray 0
Get-ChildItem "HKCU:\Control Panel\NotifyIconSettings" | ForEach-Object {
  $show = (Get-ItemProperty $_.PSPath).ExecutablePath -notmatch $hide
  Set-ItemProperty $_.PSPath IsPromoted ([int]$show) -Type DWord
}
Set-Reg "HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\TrayNotify" SystemTrayChevronVisibility 0
Set-Reg "HKCU:\Control Panel\Bluetooth" "Notification Area Icon" 0

Stop-Process -Name explorer -Force     # apply now
```

🛡️ Remove the Windows Security icon (the antivirus stays on):

```powershell
Set-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" SecurityHealth `
  ([byte[]](3,0,0,0,0,0,0,0,0,0,0,0)) -Type Binary
```

Turn off the apps you don't want at login in **Task Manager → Startup apps**. Here: EA app, Battle.net, Riot Client, Steam and Discord.

## 5. Background tools

Both start at login. The `LaunchHidden.vbs` files contain the path `C:\Users\basto\...`, so change it if your username is different.

| Tool | What it does | Copy to |
|---|---|---|
| [`ThermalTray.ps1`](./scripts/ThermalTray.ps1) + [`LaunchHidden.vbs`](./scripts/LaunchHidden.vbs) | Tray icon to switch Dell fan mode: **Q**uiet, **O**ptimized, **U**ltra, **C**ool | `%USERPROFILE%\Tools\DellThermalTray\` |
| [`CloseMeansQuit`](./scripts/CloseMeansQuit) | Closing the Steam, WhatsApp or Battle.net window fully quits the app (Steam and Battle.net wait while a game is running) | `%USERPROFILE%\Tools\CloseMeansQuit\` |

🛡️ Register them once:

```powershell
$user     = "$env:USERDOMAIN\$env:USERNAME"
$trigger  = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0

# Only the fan switcher needs admin rights
foreach ($t in @{ Name = "DellThermalTray"; Level = "Highest" }, @{ Name = "CloseMeansQuit"; Level = "Limited" }) {
  $action    = New-ScheduledTaskAction -Execute wscript.exe -Argument "`"$env:USERPROFILE\Tools\$($t.Name)\LaunchHidden.vbs`""
  $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel $t.Level
  Register-ScheduledTask $t.Name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
  Start-ScheduledTask $t.Name
}
```

## 6. Dell BIOS

🛡️ Needs `Dell.CommandConfigure` from section 1. Reboot afterwards.

```powershell
$cctk = "C:\Program Files (x86)\Dell\Command Configure\X86_64\cctk.exe"
& $cctk --FnLock=Enable                        # media keys first, Fn for F1-F12
& $cctk --FnLockMode=DisableStandard
& $cctk --PrimaryBattChargeCfg=Custom:50-80    # battery lasts more years
& $cctk --Virtualization=Enable                # for WSL and Android
& $cctk --VtForDirectIo=Enabled
& $cctk --Fastboot=Minimal
& $cctk --CStatesCtrl=Enabled                  # cooler and quieter when idle
& $cctk --SpeedShift=Enabled                   # CPU changes speed faster
& $cctk --PowerWarn=Disabled                   # no slow-charger warning at startup
```

> Keep **Secure Boot** and **TPM 2.0** on. Windows 11 and League of Legends (Vanguard) need them.

## 7. WSL, Docker and Android

### Kali

```powershell
wsl --install -d kali-linux
```

### Docker, without Docker Desktop

Docker Engine runs in its own Debian distro named `docker`:

```powershell
wsl --install -d Debian --name docker
```

Create the Linux user when asked, then:

1. Inside the distro, follow the [official Debian guide](https://docs.docker.com/engine/install/debian/#install-using-the-repository).
2. Run `sudo usermod -aG docker $USER`.
3. Check that `/etc/wsl.conf` contains `systemd=true` under `[boot]`.
4. Back in PowerShell, run `wsl --terminate docker`, then test it with `wsl -d docker docker run --rm hello-world`.

### Android (WSABuilds)

1. Download the Windows 11 x64 `GApps-13.0-NoAmazon` build from [WSABuilds](https://github.com/MustardChef/WSABuilds/releases) (tested with LTS 8, `2407.40000.4.0`).
2. Extract it to a permanent folder such as `%USERPROFILE%\Tools\WSA\`.
3. Run `Run.bat`.

## 8. AI tools

`windows-mcp` lets the AI CLIs see and control the desktop:

```powershell
uv tool install windows-mcp
uv tool update-shell
claude mcp add -s user windows-mcp -- "$env:USERPROFILE\.local\bin\windows-mcp.exe" serve
codex mcp add windows-mcp -- "$env:USERPROFILE\.local\bin\windows-mcp.exe" serve
```

For Antigravity, put this in `%USERPROFILE%\.gemini\config\mcp_config.json`:

```json
{
  "mcpServers": {
    "windows-mcp": { "command": "windows-mcp", "args": ["serve"] }
  }
}
```

**Shared rules:** copy [`AGENTS.md`](./AGENTS.md) to `%USERPROFILE%\AGENTS.md` and make each CLI's global rules file point to it.

**VS Code:** the built-in AI chat is off, with `"chat.disableAIFeatures": true` in `settings.json`.

## 9. Browser

- **Web apps:** open Gmail, Google Photos or Google Maps in Chrome, then `⋮` → **Cast, save, and share** → **Install page as app**.
- **Userscripts:** install [Tampermonkey](https://chromewebstore.google.com/detail/tampermonkey/dhdgffkkebhmkfjojejmpbldmpobfkfo), turn on **Allow User Scripts** in its extension details, then install:
  - [Gmail dark window bar](https://raw.githubusercontent.com/codeurdeter/murloc-setup/main/scripts/gmail-dark-titlebar.user.js)
  - [JVChat Premium](https://github.com/Rand0max/jvchat-fork/raw/refs/heads/master/JVChat_Premium.user.js) for the jeuxvideo.com forums
