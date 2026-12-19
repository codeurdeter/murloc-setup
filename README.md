# Murloc Setup

Brings a fresh **Windows 11 Pro** install to the same state as my PC: a Dell Latitude 5400 (i5-8365U, 16 GB RAM).

## Before you start

- Use **PowerShell 7**, and go from top to bottom.
- 🛡️ means the block needs an **Administrator** window.
- **Save your BitLocker recovery key** before touching the BIOS. In an admin window, run `manage-bde -protectors -get C:` and keep the 48-digit password somewhere other than this PC.

```powershell
winget install --id Microsoft.PowerShell -e
winget install --id Git.Git -e
# Open a new PowerShell 7 window, then:
git clone https://github.com/codeurdeter/murloc-setup "$HOME\murloc-setup"
cd "$HOME\murloc-setup"
```

| Step | What |
|---|---|
| [1](#1-apps) | Apps |
| [2](#2-remove-bloat) | Remove bloat |
| [3](#3-windows-settings) | Windows settings: desktop, keyboard, lid, touchpad |
| [4](#4-taskbar-and-tray) | Taskbar and tray |
| [5](#5-background-tools) | Fan switcher, "close means quit" and app shortcuts |
| [6](#6-dell-bios) | Dell BIOS |
| [7](#7-wsl-docker-and-android) | WSL, Docker, Android |
| [8](#8-ai-tools) | AI tools |
| [9](#9-browser) | Browser |

For AI agents: [`AGENTS.md`](./AGENTS.md) has the exact current state and the rules to follow.

---

## 1. Apps

```powershell
$apps = @(
  # Games
  "RiotGames.LeagueOfLegends.EUW", "Valve.Steam", "ElectronicArts.EADesktop",
  "EpicGames.EpicGamesLauncher", "Roblox.Roblox", "osk.tetr", "ppy.osu",
  "HearthSim.HearthstoneDeckTracker", "Google.PlayGames", "Discord.Discord",
  # Dev
  "Microsoft.VisualStudioCode", "GodotEngine.GodotEngine", "GitHub.cli", "astral-sh.uv",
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

# Phone Link comes from the Microsoft Store
winget install --id 9NMPJ99VJBWV -s msstore --accept-package-agreements --accept-source-agreements
```

Then, inside the apps:

- **Discord:** Settings → Windows Settings → turn off **Minimize to Tray**, so closing it quits it.
- **PowerToys:** turn off Awake, Command Palette and Always On Top.
- **VS Code:** add `"chat.disableAIFeatures": true` to `settings.json` to remove the built-in AI chat.

## 2. Remove bloat

```powershell
# OneDrive
Stop-Process -Name OneDrive -Force -ErrorAction SilentlyContinue
$od = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\OneDrive\*\OneDriveSetup.exe" | Select-Object -First 1
if ($od) { Start-Process $od.FullName -ArgumentList "/uninstall" -Wait }
```

Uninstall the rest in **Settings → Apps → Installed apps**:

- Clipchamp, Bing News, Bing Weather, Solitaire, Outlook, To Do, Feedback Hub, Teams, Xbox Game Bar, Game Speech Window, Dell Free Fall Data Protection (useless with an SSD)
- Microsoft Edge (only possible in the EU). **Keep Edge WebView2 Runtime**, because other apps need it.

## 3. Windows settings

Run this helper first. Steps 3 and 4 both use it, so stay in the same window.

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

### 🛡️ Caps Lock as Ctrl

Works after a reboot. To undo it, delete the `Scancode Map` value and reboot.

```powershell
Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Keyboard Layout" "Scancode Map" `
  ([byte[]](0,0,0,0, 0,0,0,0, 2,0,0,0, 0x1D,0,0x3A,0, 0,0,0,0)) -Type Binary
```

### 🛡️ Keep working on AC and hibernate on battery when the lid closes

This laptop can't turn itself on when the lid opens, so press the power button to resume. On AC, the MurlocLidLock task locks the session without suspending it. See [maintenance notes](./scripts/Murloc/maintenance-2026-12-19.md) for the opt-in setup and verification.

```powershell
powercfg /hibernate on
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg /change standby-timeout-ac 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 2
powercfg /setactive SCHEME_CURRENT
```

### Mouse speed

In **Settings → Bluetooth & devices → Mouse**, set **Mouse pointer speed** to 17.

### SSH server (optional)

🛡️ Lets you connect to this PC from another device, on networks marked **Private** only. The install can take 10 minutes or more.

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-NetFirewallRule -Name OpenSSH-Server-In-TCP -Profile Private -Enabled True
Set-Service sshd -StartupType Automatic
Start-Service sshd
```

### Pointing stick

🛡️ Turns off the small stick in the middle of the keyboard. The touchpad keeps working. To undo, use `Enable-PnpDevice` instead.

```powershell
Get-PnpDevice -Class Mouse -PresentOnly |
  Where-Object InstanceId -like 'HID\VID_044E&PID_1212&COL01&COL01\*' |
  Disable-PnpDevice -Confirm:$false
```

### Touchpad

In **Settings → Bluetooth & devices → Touchpad → Scroll & zoom**, set the scrolling direction to **Down motion scrolls down**. Under **Touchpad**, set **Cursor speed** to 17.

## 4. Taskbar and tray

Open each app once first, so Windows knows its tray icon.

```powershell
Set-Reg $adv TaskbarAl 0                      # icons at the start, not centered
Set-Reg $adv TaskbarGlomLevel 0               # no app names (2 = separate windows, with names)
Set-Reg $adv MMTaskbarGlomLevel 0
Set-Reg $adv IconSizePreference 1             # never shrink the icons
Set-Reg $adv TaskbarSd 0                      # no "Show desktop" corner
Set-Reg $adv TaskbarMn 0                      # no Chat
Set-Reg $adv ShowCopilotButton 0              # no Copilot
Set-Reg "$cv\Search" SearchboxTaskbarMode 0   # no search box

# Keep occasional controls behind the arrow. Leave Drive sync enabled.
$hide = 'WhatsApp|PhoneExperienceHost|GoogleDriveFS|RiotClientServices|vgtray|\\steam\.exe|\\Battle\.net\.exe|\\Discord\.exe|SecurityHealthSystray|explorer\.exe|MoNotificationUx'
Set-Reg "$cv\Explorer" EnableAutoTray 1
Get-ChildItem "HKCU:\Control Panel\NotifyIconSettings" | ForEach-Object {
  $show = (Get-ItemProperty $_.PSPath).ExecutablePath -notmatch $hide
  Set-ItemProperty $_.PSPath IsPromoted ([int]$show) -Type DWord
}
Set-Reg "HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\TrayNotify" SystemTrayChevronVisibility 1
Set-Reg "HKCU:\Control Panel\Bluetooth" "Notification Area Icon" 0

Stop-Process -Name explorer -Force            # apply now
```

🛡️ Remove the Windows Security icon (the antivirus stays on):

```powershell
Set-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" SecurityHealth `
  ([byte[]](3,0,0,0,0,0,0,0,0,0,0,0)) -Type Binary
```

In **Task Manager → Startup apps**, turn off EA app, Battle.net, Riot Client, Steam and Discord.

## 5. Background tools

| Tool | What it does |
|---|---|
| [DellThermalTray](./scripts/DellThermalTray) | Tray icon to switch the Dell fan mode: **Q**uiet, **C**ool, **O**ptimized or **U**ltra Performance. It also switches the matching Windows power mode |
| [CloseMeansQuit](./scripts/CloseMeansQuit) | Closing Steam or Battle.net really quits it. Steam and Battle.net wait while a game is running. |
| [AppHotkeys](./scripts/AppHotkeys) | `Win + 1` File Explorer, `Win + 2` Chrome, `Win + 3` VS Code, `Win + 4` WhatsApp Web, `Win + 5` Gmail, `Win + 6` Phone Link, `Win + 7/8/9` ChatGPT, Claude and Gemini |
| [Project CLI](./scripts/CodeCLI) | In VS Code, click **AI** or press `Ctrl + Shift + 7/8/9` for Codex, Claude Code and Antigravity |

🛡️ Start DellThermalTray, CloseMeansQuit and AppHotkeys at login. Run this from the repo folder. The fan switcher also needs `Dell.CommandConfigure` from step 1.

```powershell
New-Item -ItemType Directory -Force "$HOME\Tools" | Out-Null
Copy-Item .\scripts\DellThermalTray, .\scripts\CloseMeansQuit, .\scripts\AppHotkeys "$HOME\Tools" -Recurse -Force

$user     = "$env:USERDOMAIN\$env:USERNAME"
$trigger  = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0

# Only the fan switcher needs admin rights
foreach ($t in @{ Name = "DellThermalTray"; Level = "Highest" }, @{ Name = "CloseMeansQuit"; Level = "Limited" }) {
  $action    = New-ScheduledTaskAction -Execute wscript.exe -Argument "`"$HOME\Tools\$($t.Name)\LaunchHidden.vbs`""
  $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel $t.Level
  Register-ScheduledTask $t.Name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
  Start-ScheduledTask $t.Name
}

# App shortcuts: build the small program, then make Explorer release Win+1 to Win+9
$dir = "$HOME\Tools\AppHotkeys"
powershell.exe -NoProfile -Command "Add-Type -Path '$dir\AppHotkeys.cs' -OutputAssembly '$dir\AppHotkeys.exe' -OutputType WindowsApplication"
Set-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" DisabledHotkeys "123456789"
Stop-Process -Name explorer -Force
Start-Sleep 5
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask AppHotkeys -Action (New-ScheduledTaskAction -Execute "$dir\AppHotkeys.exe") -Trigger $trigger -Principal $principal -Settings $settings -Force
Start-ScheduledTask AppHotkeys
```

### Desktop AI apps

Install the three Windows apps on demand. Leave the launch-at-login options off to keep sign-in light.

```powershell
winget install -e --id 9PLM9XGG6VKS -s msstore
winget install -e --id Anthropic.Claude -s winget
winget install -e --id Google.GeminiDesktop -s winget
```

Install [Project CLI](./scripts/CodeCLI) separately for the matching VS Code shortcuts. The Google terminal uses Antigravity.

### WhatsApp in Chrome

`Win + 4` opens WhatsApp Web. Open [web.whatsapp.com](https://web.whatsapp.com) in Chrome, then **⋮ → Cast, save and share → Install page as app**. Keep the name **WhatsApp Web**.

## 6. Dell BIOS

🛡️ Reboot afterwards.

```powershell
$cctk = "C:\Program Files (x86)\Dell\Command Configure\X86_64\cctk.exe"

# Keyboard
& $cctk --FnLock=Enable                        # media keys first, Fn for F1-F12
& $cctk --FnLockMode=DisableStandard

# Battery and startup
& $cctk --PrimaryBattChargeCfg=Custom:50-80    # charge between 50% and 80% to protect the battery
& $cctk --PowerWarn=Disabled                   # no slow-charger warning
& $cctk --Fastboot=Minimal
& $cctk --UefiNwStack=Disabled                 # no network boot
& $cctk --EmbNic1=Enabled                      # network card on, without network boot

# Performance, heat and noise
& $cctk --SpeedShift=Enabled                   # CPU changes speed faster
& $cctk --CStatesCtrl=Enabled                  # cooler when idle
& $cctk --FanSpeed=Auto                        # never force the fan to High

# Needed by WSL and Android
& $cctk --Virtualization=Enable
& $cctk --VtForDirectIo=Enabled
```

### Secure Boot

League of Legends (Vanguard) can require **Secure Boot** and **TPM 2.0** on Windows 11. Check Secure Boot in an admin window with `Confirm-SecureBootUEFI`.

> ⚠️ If it says `False`, don't just turn it on. The BIOS must trust the certificate that signed the Windows boot manager, or the PC won't start. Save the BitLocker key and check the certificates first.

## 7. WSL, Docker and Android

### Kali

```powershell
wsl --install -d kali-linux
```

### Docker, without Docker Desktop

Docker runs in its own Debian distro named `docker`. Run this from the repo folder:

```powershell
wsl --install -d Debian --name docker --no-launch
wsl -d docker -u root -- bash ./scripts/docker-setup.sh $env:USERNAME.ToLower()
wsl --terminate docker
wsl -d docker docker run --rm hello-world
```

Use it with `wsl -d docker`, and keep that window open while containers are running.

| Manage WSL | Command |
|---|---|
| See what's running | `wsl -l -v` |
| Stop one distro | `wsl --terminate docker` |
| Stop everything | `wsl --shutdown` |

### Android (WSABuilds)

1. Download the Windows 11 x64 `GApps-13.0-NoAmazon` build from [WSABuilds](https://github.com/MustardChef/WSABuilds/releases) (tested with LTS 8, `2407.40000.4.0`).
2. Extract it to a permanent folder, such as `%USERPROFILE%\Tools\WSA\`.
3. Run `Run.bat`.

## 8. AI tools

Install `windows-mcp` (with `opencv-python-headless` for fast screenshots), configure silent GitHub auth for Git, and run [`scripts/sync-ai.py`](./scripts/sync-ai.py) to wire up [`AGENTS.md`](./AGENTS.md), [`mcp.json`](./mcp.json), and [`skills/`](./skills) across **Antigravity**, **Claude Code**, and **Codex** (plus Claude Desktop / Cursor if installed):

```powershell
gh auth login
gh auth setup-git --hostname github.com
uv tool install --with opencv-python-headless windows-mcp
uv tool update-shell
uv run --no-project .\scripts\sync-ai.py
```

- **Add or edit an MCP server:** edit [`mcp.json`](./mcp.json) (supports `~/` paths and `${ENV_VAR}` placeholders so secrets stay out of Git), then re-run `uv run --no-project .\scripts\sync-ai.py`.
- **Add a shared skill:** create `skills/<skill-name>/SKILL.md`, then run `uv run --no-project .\scripts\sync-ai.py` once to create the directory junctions. Subsequent edits inside that skill apply live across all CLIs and IDE extensions.

### Optional remote MCP server

[Murloc Windows setup and operations guide (French)](./scripts/Murloc/README.md) covers Tailscale Funnel, private connector setup, desktop control, temporary file transfers and background jobs across chats. Keep the connector URL private. Anyone with it can run commands as your Windows user.

### Optional local voice assistant

[Murloc Voice](./scripts/MurlocVoice/README.md) provides local speech recognition, microphone/output routing and automatic Claude/Codex/Antigravity requests. Copy the source folder into your projects directory and run install.ps1 there. Read the security and validation notes before enabling automatic YOLO requests.

## 9. Browser

- **Web apps:** open Gmail, Google Photos or Google Maps in Chrome, then `⋮` → **Cast, save, and share** → **Install page as app**.
- **Userscripts:** install [Tampermonkey](https://chromewebstore.google.com/detail/tampermonkey/dhdgffkkebhmkfjojejmpbldmpobfkfo) and turn on **Allow User Scripts** in its extension details. Then install:
  - [Gmail dark window bar](https://raw.githubusercontent.com/codeurdeter/murloc-setup/main/scripts/gmail-dark-titlebar.user.js)
  - [JVChat Premium](https://github.com/Rand0max/jvchat-fork/raw/refs/heads/master/JVChat_Premium.user.js) for the jeuxvideo.com forums
