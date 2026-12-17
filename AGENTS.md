# Machine Setup & Global Agent Instructions (Murloc Setup)

This file (`C:\Users\basto\AGENTS.md`) is the **single source of truth** shared by **Antigravity (`agy`)**, **Claude Code (`claude`)**, and **OpenAI Codex (`codex`)** on this computer.

---

## Mandatory Rules for All AI Agents

1. **Always keep this file updated:** Whenever you install or uninstall software, change Windows/registry/taskbar/touchpad settings, modify Dell BIOS settings, add/remove MCP servers, or create persistent tools/scripts on this machine, **update `C:\Users\basto\AGENTS.md`** (and update the public setup repo `codeurdeter/murloc-setup` via `gh` when making notable setup changes).
2. **Always edit `C:\Users\basto\AGENTS.md` directly in-place** (other CLI global configs reference or hardlink to this file).
3. **Use `windows-mcp` for GUI control & screenshots:** `windows-mcp` (`C:\Users\basto\.local\bin\windows-mcp.exe serve`) is installed and configured globally in Antigravity, Claude CLI, and Codex CLI. Whenever you need to take screenshots, inspect open windows/dialogs, click buttons, type into GUI apps, or visually verify desktop changes, **use the `windows-mcp` tools** (`Screenshot`, `Snapshot`, `Click`, `Type`, `Shortcut`, `App`, etc.) instead of guessing.
4. **Preserve security & Riot Vanguard requirements:** Never disable **Secure Boot**, **TPM 2.0**, or **Microsoft Edge WebView2 Runtime** (needed by Windows 11, League of Legends / Riot Vanguard, Discord, EA app). Never change BIOS **SATA Operation** blindly.
5. **Prefer `winget` for Windows software** (`winget install --id <ID> -e --accept-package-agreements --accept-source-agreements`) and **`uv` / `uv tool`** for Python CLIs/MCP servers.

---

## Hardware & OS Profile

- **Machine:** Dell Latitude 5400
- **CPU:** Intel Core i5-8365U (4C/8T)
- **GPU:** Intel UHD Graphics 620
- **RAM:** 16 GB
- **OS:** Windows 11 Pro (Region: France / EEA)
- **BIOS:** v1.43.1 (Dec 2025)
- **Setup Repo:** `https://github.com/codeurdeter/murloc-setup` (GitHub CLI `gh` authenticated as `codeurdeter`)

---

## Configured MCP Servers & AI CLIs

- **Antigravity (`agy`):** `~/.gemini/config/mcp_config.json`, global rules via `~/.gemini/config/GEMINI.md` → `C:\Users\basto\AGENTS.md`
- **Claude Code (`claude`):** `~/.claude.json`, global rules via `~/.claude/CLAUDE.md` → `C:\Users\basto\AGENTS.md`
- **OpenAI Codex (`codex`):** `~/.codex/config.toml`, global rules via `~/.codex/AGENTS.md` (hardlinked to `C:\Users\basto\AGENTS.md`)
- **Installed MCP Server:**
  - `windows-mcp` (v0.9.1) — `C:\Users\basto\.local\bin\windows-mcp.exe serve` (installed via `uv tool install windows-mcp`)

---

## Installed Software (`winget` / Tools)

- **Games & Launchers:** League of Legends EUW (`RiotGames.LeagueOfLegends.EUW`), Battle.net (`Blizzard.BattleNet` in `C:\Program Files (x86)\Battle.net`), Steam (`Valve.Steam`), EA app (`ElectronicArts.EADesktop`), Epic Games Launcher (`EpicGames.EpicGamesLauncher`), Roblox (`Roblox.Roblox`), TETR.IO (`osk.tetr`), osu!(lazer) (`ppy.osu`), Hearthstone Deck Tracker (`HearthSim.HearthstoneDeckTracker`), Discord (`Discord.Discord`), WhatsApp (`9NKSQGP7F2NH` via `msstore`), Google Play Games (`Google.PlayGames`)
- **Android Subsystem:** WSABuilds LTS #8 (Android 13 + Google Play Store, NoAmazon) extracted to `C:\Users\basto\Tools\WSA\WSA_2407.40000.4.0_x64` (`Run.bat` launched)
- **Dev & Utilities:** VS Code (`Microsoft.VisualStudioCode`), Godot Engine 4.8 Standard (`GodotEngine.GodotEngine`), Git (`Git.Git`), GitHub CLI (`GitHub.cli`), PowerShell 7 (`Microsoft.PowerShell`), 7-Zip (`7zip.7zip`), Microsoft PowerToys (`Microsoft.PowerToys`), `uv` (`astral-sh.uv`), OpenAI Codex (`OpenAI.Codex`), Claude Code (`Anthropic.ClaudeCode`), OBS Studio (`OBSProject.OBSStudio`), VLC (`VideoLAN.VLC`), Google Drive (`Google.GoogleDrive`), Dell Command | Configure (`Dell.CommandConfigure`)
- **Removed Bloat:** Microsoft OneDrive, Clipchamp, Bing News, Bing Weather, Microsoft Solitaire Collection, Outlook for Windows, Microsoft To Do, Feedback Hub, MS Teams

---

## Windows 11 & Dell BIOS State

- **Touchpad:** Precision Touchpad natural scrolling disabled (`Down motion scrolls down` via `SPI_SETTOUCHPADPARAMETERS`)
- **Taskbar:** Left-aligned (`TaskbarAl = 0`), Never combine buttons (`TaskbarGlomLevel = 2`, `MMTaskbarGlomLevel = 2`), Search box hidden (`SearchboxTaskbarMode = 0`), Chat & Copilot hidden (`TaskbarMn = 0`, `ShowCopilotButton = 0`), "Show desktop" corner disabled (`TaskbarSd = 0`), all useful tray icons promoted (`EnableAutoTray = 0`, `NotifyIconSettings\*\IsPromoted = 1`) and ordered logically via `UIOrderList` (**Games/Chat** → **Sync/Phone** → **Hardware/Dell Thermal Mode** next to Volume/Battery)
- **Desktop & File Explorer:** Desktop icons hidden (`HideIcons = 1`), classic Windows right-click menu enabled (`{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}`), file extensions shown (`HideFileExt = 0`), hidden files shown (`Hidden = 1`)
- **Start Menu:** Bing web search, Search Highlights (`IsDynamicSearchBoxEnabled = 0`), Windows tips/ads (`ContentDeliveryManager`), and Recent/Recommended tracking (`Start_TrackDocs = 0`, `Start_TrackProgs = 0`) disabled
- **Hidden Tray Icons:** Bluetooth notification icon disabled (`HKCU:\Control Panel\Bluetooth\Notification Area Icon = 0`), Windows Security tray icon unpinned & disabled at startup (`WinDefend` antivirus stays active)
- **Disabled Startup Apps (`StartupApproved\Run`):** Microsoft Edge Auto-Launch, EA app (`EADM`), Battle.net, Riot Client, Steam, Discord *(kept Google Drive, Realtek Audio, and Dell Thermal Tray enabled)*
- **Dell BIOS (via `cctk.exe`):**
  - `FnLock=Enabled`, `FnLockMode=DisableStandard` (multimedia/special keys by default)
  - `PrimaryBattChargeCfg=Custom:50-80` (battery longevity cap)
  - `Virtualization=Enabled`, `VtForDirectIo=Enabled`
  - `Fastboot=Minimal`
  - `CStatesCtrl=Enabled` (lower idle heat/fans; activates after reboot)
- **Live Dell Thermal Mode Tray Switcher:**
  - Scripts: `C:\Users\basto\Tools\DellThermalTray\ThermalTray.ps1` & `LaunchHidden.vbs`
  - Scheduled Task: `DellThermalTray` (AtLogOn, Highest privileges, Interactive — zero UAC prompts)
  - Start Menu shortcut: `Dell Thermal Mode`
