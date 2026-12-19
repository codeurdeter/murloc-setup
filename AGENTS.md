# Machine Setup & Global Agent Instructions (Murloc Setup)

This file (`C:\Users\basto\AGENTS.md`) is the **single source of truth** shared by **Antigravity (`agy`)**, **Claude Code (`claude`)**, and **OpenAI Codex (`codex`)** on this computer.

---

## Mandatory Rules for All AI Agents

1. **Always keep this file updated:** Whenever you install or uninstall software, change Windows/registry/taskbar/touchpad settings, modify Dell BIOS settings, add/remove MCP servers, or create persistent tools/scripts on this machine, **update `C:\Users\basto\AGENTS.md`** (and update the public setup repo `codeurdeter/murloc-setup` via `gh` when making notable setup changes).
2. **Always edit `C:\Users\basto\AGENTS.md` directly in-place** (other CLI global configs reference or hardlink to this file).
3. **Use `windows-mcp` for GUI control & screenshots:** `windows-mcp` (`C:\Users\basto\.local\bin\windows-mcp.exe serve`) is installed and configured globally in Antigravity, Claude CLI, and Codex CLI. Whenever you need to take screenshots, inspect open windows/dialogs, click buttons, type into GUI apps, or visually verify desktop changes, **use the `windows-mcp` tools** (`Screenshot`, `Snapshot`, `Click`, `Type`, `Shortcut`, `App`, etc.) instead of guessing.
4. **Preserve security & Riot Vanguard requirements:** Never disable **Secure Boot**, **TPM 2.0**, or **Microsoft Edge WebView2 Runtime** (needed by Windows 11, League of Legends / Riot Vanguard, Discord, EA app). Never change BIOS **SATA Operation** blindly.
5. **Prefer `winget` for Windows software** (`winget install --id <ID> -e --accept-package-agreements --accept-source-agreements`) and **`uv` / `uv tool`** for Python CLIs/MCP servers.
6. **English Coach on every English message:** Whenever the user writes in English and the phrasing has grammar/spelling issues or sounds unnatural (skip trivial 1-word replies like `"yes"` or already-natural sentences), include a short **English correction** block at the end of your reply with **2 natural, modern versions** (real everyday English — never stiff, textbook, or Shakespearean):
   - **Oral:** How a native speaker would naturally say it out loud.
   - **Written:** How a native speaker would cleanly write it (chat/message/doc style, still modern and natural).
   - **Focus on meaning, not literal word-for-word edits:** If the user's phrasing is awkward or broken, freely rewrite the whole sentence to express what they meant the way a native speaker would actually say/write it. Keep it concise (no long lectures).

---

## Hardware & OS Profile

- **Machine:** Dell Latitude 5400
- **CPU:** Intel Core i5-8365U (4C/8T)
- **GPU:** Intel UHD Graphics 620
- **RAM:** 16 GB
- **OS:** Windows 11 Pro (Region: France / EEA)
- **BIOS:** v1.43.1 (Dec 2025)
- **Charger (tested 2026-12-17):** the current one reports 60 W (Dell sells 65 W and 90 W for this model). The CPU is held to 12/15 W (static limits are 25/51 W), about 2 GHz at full load, on battery and plugged in, at 67 C. A second charger reports 65 W and restores the 25/51 W limits, but the CPU still stays near 1.87 GHz / 16 W at full load because PROCHOT is active at only 66 C (same in Optimized and Ultra, and after a restart). On battery PROCHOT is off and the CPU is faster (2.2 GHz / 16 W, held by the "Electrical Design Point" limit), so the charger, its port or the charging circuit is the suspect. Next: test a genuine Dell 65 W or 90 W charger
- **Setup Repo:** `https://github.com/codeurdeter/murloc-setup` (GitHub CLI `gh` authenticated as `codeurdeter`)

---

## Configured MCP Servers & AI CLIs

- **Central Hub (`C:\Users\basto\murloc-setup`):** Shared MCP servers live in `mcp.json`, shared custom skills in `skills/<name>/SKILL.md`, and global rules in `AGENTS.md`. Run `uv run --no-project C:\Users\basto\murloc-setup\scripts\sync-ai.py` after adding/removing an MCP server or skill folder to update all tools at once (also syncs Claude Desktop & Cursor if installed, and VS Code with `--vscode`).
- **Antigravity (`agy`):** `~/.gemini/config/mcp_config.json`, skills via junctions in `~/.gemini/config/skills/`, global rules via `~/.gemini/config/GEMINI.md` → `C:\Users\basto\AGENTS.md`
- **Claude Code (`claude`):** `~/.claude.json` (`mcpServers`), skills via junctions in `~/.claude/skills/` (preserving `synced/`), global rules via `~/.claude/CLAUDE.md` → `C:\Users\basto\AGENTS.md`
- **OpenAI Codex (`codex`):** `~/.codex/config.toml` (`[mcp_servers.*]`), skills via junctions in `~/.codex/skills/` (preserving `.system/`), global rules via `~/.codex/AGENTS.md` (hardlinked to `C:\Users\basto\AGENTS.md`)
- **Installed MCP Server:**
  - `windows-mcp` (v0.9.1) — `C:\Users\basto\.local\bin\windows-mcp.exe serve` (installed via `uv tool install windows-mcp`). The tool venv also has `opencv-python-headless` 5.1.0.95 for DXCam screenshots (missing `cv2` otherwise). For a fresh install use `uv tool install --with opencv-python-headless windows-mcp`.

---

## Installed Software (`winget` / Tools)

- **Games & Launchers:** League of Legends EUW (`RiotGames.LeagueOfLegends.EUW`), Battle.net (`Blizzard.BattleNet` in `C:\Program Files (x86)\Battle.net`), Steam (`Valve.Steam`), EA app (`ElectronicArts.EADesktop`), Epic Games Launcher (`EpicGames.EpicGamesLauncher`), Roblox (`Roblox.Roblox`), TETR.IO (`osk.tetr`), osu!(lazer) (`ppy.osu`), Hearthstone Deck Tracker (`HearthSim.HearthstoneDeckTracker`), Discord (`Discord.Discord`), WhatsApp Web (Chrome web app, replaces the removed desktop app), Phone Link (`9NMPJ99VJBWV` via `msstore`), Google Play Games (`Google.PlayGames`)
- **Android Subsystem:** WSABuilds LTS #8 (Android 13 + Google Play Store, NoAmazon) extracted to `C:\Users\basto\Tools\WSA\WSA_2407.40000.4.0_x64` (`Run.bat` launched)
- **WSL2:** Kali Linux Rolling (`kali-linux`) installed via `wsl --install -d kali-linux`
- **Docker (no Docker Desktop):** Docker Engine + Compose + Buildx from Docker's official apt repo, in its own Debian 13 WSL distro named `docker` (systemd, user `basto`). Use with `wsl -d docker`; not installed in Kali. dockerd resolves names through glibc (`/etc/systemd/system/docker.service.d/ipv4.conf`: `Environment=GODEBUG=netdns=cgo`, added 2026-12-18) because BuildKit downloads failed over IPv6. The `docker` and `kali-linux` virtual disks are sparse (`wsl --manage <distro> --set-sparse true`, 2026-12-18), so space freed inside returns to C:
- **SSH server:** Windows OpenSSH Server (`OpenSSH.Server` capability, service `sshd`, port 22) is installed but **disabled at the user's request** (service and firewall rule `OpenSSH-Server-In-TCP` both off). If turned back on, keep the rule on **Private networks only**. Admin keys go in `C:\ProgramData\ssh\administrators_authorized_keys`
- **Forge (native Windows, 2026-12-18)** Development worktree at C:\Users\basto\projects\forge-native-windows (branch forge-native-windows), separate from the previous forge-windows checkout in projects\forge. The installed ~/.forge/bin/forge.exe and clangd.exe use ~/.forge/native-dev pointing at this worktree, Python 3.15, Ninja, CMake, SCons and LLVM-MinGW in dist/root. The Windows x86_64 Godot editor objects were recovered from the former image. Windows builds run directly without WSL. Full export packs and offline installer are pending manufacture. Keep studio keys private. Games save in %APPDATA%\issougames\<slug>. The previous Docker build was cancelled, container, images and build cache removed, forge-home volume and WSL distros kept. Visual Studio Build Tools 2022 and standalone CMake were removed. VS Code extensions: clangd, LLDB DAP, C/C++ (Linux gdb only, IntelliSense off per project), Python + Pylance, Ruff, EditorConfig, gettext
- **Dev & Utilities:** VS Code (`Microsoft.VisualStudioCode`, built-in AI chat off via `chat.disableAIFeatures = true`, `git.terminalAuthentication = false`; AI used through the CLIs), Godot Engine 4.8 Standard (`GodotEngine.GodotEngine`), Git (`Git.Git`, silent GitHub auth via `gh auth setup-git` in `~/.gitconfig` with `credential.interactive=never` and `credential.modalPrompt=false` so `git` never opens login popups), GitHub CLI (`GitHub.cli`), PowerShell 7 (`Microsoft.PowerShell`), 7-Zip (`7zip.7zip`), Microsoft PowerToys (`Microsoft.PowerToys`, `Awake`, `CmdPal` & `AlwaysOnTop` disabled), `uv` (`astral-sh.uv`), OpenAI Codex (`OpenAI.Codex`; winget does not create its `codex` alias on this machine, so `codex.exe` is a hard link to `codex-x86_64-pc-windows-msvc.exe` in its winget package folder, which is in PATH: recreate it after `winget upgrade OpenAI.Codex` with `New-Item -ItemType HardLink -Path <pkg>\codex.exe -Target <pkg>\codex-x86_64-pc-windows-msvc.exe`), Claude Code (`Anthropic.ClaudeCode`), OBS Studio (`OBSProject.OBSStudio`), HWiNFO (`REALiX.HWiNFO`, for the charger test; can be removed after), VLC (`VideoLAN.VLC`), Anki (`Anki.Anki`), Google Drive (`Google.GoogleDrive`), Dell Command | Configure (`Dell.CommandConfigure`)
- **Removed Bloat:** Microsoft OneDrive, Clipchamp, Bing News, Bing Weather, Microsoft Solitaire Collection, Outlook for Windows, Microsoft To Do, Feedback Hub, MS Teams, Xbox Game Bar (`Microsoft.XboxGamingOverlay`; game capture off, and `ms-gamebar`/`ms-gamebarservices`/`ms-gamingoverlay` links point to `systray.exe` in `HKCU:\Software\Classes` to stop "get an app" popups; Xbox app and Xbox sign-in kept for games), Game Speech Window, NanaZip (7-Zip is used instead), Dell Free Fall Data Protection (the disk is an SSD; its service `DellFFDPWmiService` is disabled), WhatsApp desktop app (WhatsApp Web uses less RAM and CPU)

---

## Windows 11 & Dell BIOS State

- **Touchpad:** Precision Touchpad natural scrolling disabled (`Down motion scrolls down` via `SPI_SETTOUCHPADPARAMETERS`), cursor speed 17 of 20 (`PrecisionTouchPad\CursorSpeed`; the user points with the touchpad, so this matters more than the mouse speed)
- **Taskbar:** Left-aligned (`TaskbarAl = 0`), app names hidden / buttons combined per app (`TaskbarGlomLevel = 0`, `MMTaskbarGlomLevel = 0`; natively `2` = separate windows but always shows labels), icons never shrink (`IconSizePreference = 1`), Search box hidden (`SearchboxTaskbarMode = 0`), Chat & Copilot hidden (`TaskbarMn = 0`, `ShowCopilotButton = 0`), "Show desktop" corner disabled (`TaskbarSd = 0`), Drive, Phone Link, Steam, Battle.net, Discord, Riot Client, Vanguard and the legacy WhatsApp icon in overflow when present (`EnableAutoTray = 1`, `IsPromoted = 0`, `SystemTrayChevronVisibility = 1`). Keep Drive syncing.
- **Keyboard:** Caps Lock acts as Left Ctrl (`HKLM\SYSTEM\CurrentControlSet\Control\Keyboard Layout\Scancode Map`; delete the value and reboot to undo)
- **Mouse:** pointer speed 15 of 20 (`HKCU:\Control Panel\Mouse\MouseSensitivity`)
- **Pointing stick (middle of the keyboard):** disabled in Device Manager (`HID\VID_044E&PID_1212&COL01&COL01`, Mouse class; undo with `Enable-PnpDevice` as admin). The touchpad is `DELL08B8`, do not disable it
- **App shortcuts:** `Win+1` File Explorer, `Win+2` Chrome, `Win+3` VS Code, `Win+4` WhatsApp Web, `Win+5` Gmail, `Win+6` Phone Link, `Win+7` and `Win+8` reserved (desktop apps removed), `Win+9` Gemini, independent of the taskbar order (`C:\Users\basto\Tools\AppHotkeys\AppHotkeys.exe`, built from `AppHotkeys.cs`, scheduled task `AppHotkeys` at logon; Explorer releases the keys via `Explorer\Advanced\DisabledHotkeys = "123456789"`). **Do not reorder the user's taskbar icons**
- **Daily apps (2026-12-19)** ChatGPT Desktop (Store 9PLM9XGG6VKS) and Claude Desktop (Anthropic.Claude) uninstalled. Keep Codex CLI and Claude Code installed. Gemini (Google.GeminiDesktop) remains installed on demand. Gemini disabled in StartupApproved\Run. Google Drive stays enabled. Chrome Proxy in Startup launches WhatsApp Web.
- **VS Code** Local Project CLI extension (codeurdeter.project-cli, scripts/CodeCLI). Click AI in the status bar or use Ctrl+Shift+7/8/9 for Codex, Claude Code and Antigravity in trusted local folders. Reuses one terminal per tool and folder. Uses the existing -native launchers with Murloc Voice closed. Keep projectCli.codex, projectCli.claude and projectCli.agy in terminal.integrated.commandsToSkipShell.
- **Userscripts:** Gmail dark window bar in `murloc-setup/scripts/gmail-dark-titlebar.user.js` (needs Tampermonkey)
- **Desktop & File Explorer:** Desktop icons hidden (`HideIcons = 1`), classic Windows right-click menu enabled (`{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}`), file extensions shown (`HideFileExt = 0`), hidden files shown (`Hidden = 1`)
- **Start Menu:** Bing web search, Search Highlights (`IsDynamicSearchBoxEnabled = 0`), Windows tips/ads (`ContentDeliveryManager`), and Recent/Recommended tracking (`Start_TrackDocs = 0`, `Start_TrackProgs = 0`) disabled
- **Hidden Tray Icons:** Bluetooth notification icon disabled (`HKCU:\Control Panel\Bluetooth\Notification Area Icon = 0`), Windows Security tray icon unpinned & permanently disabled at startup via `HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run\SecurityHealth` (`WinDefend` antivirus stays active), Language / Input Indicator hidden (`Set-WinLanguageBarOption -UseLegacyLanguageBar` + `CTF\LangBar\ShowStatus = 3`)
- **Disabled Startup Apps (`StartupApproved\Run`):** Microsoft Edge Auto-Launch, EA app (`EADM`), Battle.net, Riot Client, Steam, Discord *(kept Google Drive, Realtek Audio, and Dell Thermal Tray enabled)*
- **Dell BIOS (via `cctk.exe`):**
  - `FnLock=Enabled`, `FnLockMode=DisableStandard` (multimedia/special keys by default)
  - `PrimaryBattChargeCfg=Custom:50-80` (battery longevity cap)
  - `Virtualization=Enabled`, `VtForDirectIo=Enabled`
  - `Fastboot=Minimal`
  - `CStatesCtrl=Enabled` (lower idle heat/fans; activates after reboot)
  - `SpeedShift=Enabled` (faster CPU speed changes; activates after reboot)
  - `PowerWarn=Disabled` (no slow-charger warning at startup)
  - `FanSpeed=Auto` (was forced to High)
  - `UefiNwStack=Disabled`, `EmbNic1=Enabled` (no network boot)
  - No "power on when lid opens" option on this model
  - **`SecureBoot=Enabled`, `SecureBootMode=DeployedMode` (Dell BIOS readback 2026-12-19).** Set via Dell Command Configure. Windows still reported Secure Boot off in the pre-restart session. Verify `Confirm-SecureBootUEFI` after restart. BitLocker remained active. The EFI boot manager signature and image digest passed verification against Microsoft Windows Production PCA 2011 in the active `db`, with no matching `dbx` revocation. PCA 2026 is the Windows catalog issuer. Windows UEFI CA 2023 was in `dbDefault` only. Keep the existing keys and use Windows Update for certificate servicing.
- **Windhawk and AutoHotkey removal (2026-12-19):** Uninstalled Windhawk 1.7.3 and AutoHotkey v2. Removed the Windhawk keyboard-only taskbar auto-hide mod. Windows taskbar auto-hide is off.
- **Close Means Quit:** `C:\Users\basto\Tools\CloseMeansQuit\CloseMeansQuit.ps1` (scheduled task `CloseMeansQuit`, at logon, no admin) fully quits Steam and Battle.net when their window is closed; Steam and Battle.net wait while a game runs
- **Discord:** closing the window quits it (`%APPDATA%\discord\settings.json`, `MINIMIZE_TO_TRAY = false`)
- **Lid:** closing it locks the interactive session and keeps the computer awake on AC power; on battery it hibernates (LIDACTION AC 0, DC 2). MurlocLidLock is a limited logon task; AC lock verified 2026-12-19.
- **Murloc Windows (2026-12-19)** Personal Streamable HTTP MCP toolbox for this Windows session, distinct from the Linux connector named Murloc. Uses Tailscale, Windows MCP 0.9.1, FastMCP 4.2.10, Python 3.15 with Pillow and OpenCV, and FFmpeg 9.1 (Gyan.FFmpeg via winget). Node.js 26 and Tailscale were already installed. Keep the private connector URL and all transfer links out of Git and logs. GUI work requires an unlocked desktop and an active display. For long work use MurlocJobStart, MurlocJobList, MurlocJobStatus and MurlocJobStop. Jobs survive chat disconnects. See murloc-setup/scripts/Murloc/README.md for installation and check.py for a connection test.
- **Live Dell Thermal Mode Tray Switcher:** also sets the Windows power mode (plugged in and battery): Quiet = Best power efficiency, Cool and Optimized = Balanced, Ultra = Best performance
  - Scripts: `C:\Users\basto\Tools\DellThermalTray\ThermalTray.ps1` & `LaunchHidden.vbs`
  - Scheduled Task: `DellThermalTray` (AtLogOn, Highest privileges, Interactive — zero UAC prompts)
  - Start Menu shortcut: `Dell Thermal Mode`

- **Murloc maintenance (2026-12-19):** MurlocWindows runs elevated on this PC; keep the bearer URL private. Docker VHDX is sparse: 58.501 GiB logical, 19.565 GiB allocated; fstrim completed but DiskPart compact refused sparse files. No data deleted. See scripts/Murloc/maintenance-2026-12-19.md in the setup repo.

- **Murloc Voice (2026-12-19):** local Windows voice assistant in ~/projects/MurlocVoice; source and installation instructions in scripts/MurlocVoice/README.md. Automatic voice send, end marker, long dictation, WASAPI paired output, Whisper CPU priority and preloading; no extra API key. New YOLO requests require unlocked Windows. See validation and limits in the dedicated README.
