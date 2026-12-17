# Fully quits Steam and Battle.net when their windows are closed (instead of staying in the tray).
# Also stops the VS Code Web server when its last page is closed (VS Code itself would wait 1 hour).
# Minimized windows count as open. Steam and Battle.net are never quit while a game is running.
# An app that starts hidden is left alone until its window has been opened once.

$created = $false
$mutex = New-Object System.Threading.Mutex($true, "Local\CloseMeansQuitMutex", [ref]$created)
if (-not $created) { exit 0 }

Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class OpenWindows {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);

    // True if any of these processes has a real, titled window (toasts and helper windows are skipped).
    public static bool Any(int[] pids) {
        var set = new HashSet<uint>();
        foreach (int p in pids) set.Add((uint)p);
        bool found = false;
        EnumWindows((h, l) => {
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (!set.Contains(pid) || !IsWindowVisible(h)) return true;
            var sb = new StringBuilder(256);
            GetWindowText(h, sb, 256);
            string title = sb.ToString();
            if (title.Length == 0 || title.StartsWith("notificationtoasts", StringComparison.OrdinalIgnoreCase)) return true;
            RECT r;
            GetWindowRect(h, out r);
            if (IsIconic(h) || (r.R - r.L > 150 && r.B - r.T > 150)) { found = true; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@

$webDir = "$HOME\Tools\VSCodeWeb"

$apps = @(
    @{
        Main    = 'steam'
        Windows = @('steam', 'steamwebhelper')
        Busy    = { (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).RunningAppID -gt 0 }
        Quit    = { param($p) Start-Process (Join-Path ((Get-ItemProperty 'HKCU:\Software\Valve\Steam').SteamPath) 'steam.exe') -ArgumentList '-shutdown' }
        Wait    = 4
    },
    @{
        Main    = 'Battle.net'
        Windows = @('Battle.net')
        Busy    = {
            # Known Blizzard games, or anything else Battle.net started
            if (Get-Process -Name 'Hearthstone*', 'Overwatch*', 'Wow*', 'Diablo*', 'SC2*', 'StarCraft*', 'Warcraft*', 'Heroes*', 'cod*' -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -notlike 'Hearthstone*Tracker*' }) { return $true }
            $ids = @((Get-Process -Name 'Battle.net' -ErrorAction SilentlyContinue).Id)
            [bool](Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -in $ids -and $_.Name -notmatch '^(Battle\.net|Agent|conhost|BlizzardError|crashpad)' })
        }
        Quit    = { param($p) $p | Stop-Process -Force -ErrorAction SilentlyContinue }
        Wait    = 5
    },
    @{
        # The server has no window. Each open page has its own "extensionHost" process, which ends when the page closes.
        # The small waiting program (code-cli) keeps running and starts the server again when needed.
        Find = { Get-Process -Name 'node' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$webDir\data\*" } }
        Open = {
            [bool](Get-CimInstance Win32_Process -Filter "Name='node.exe' AND CommandLine LIKE '%type=extensionHost%'" |
                Where-Object { $_.ExecutablePath -like "$webDir\data\*" })
        }
        Busy = { $false }
        Quit = {
            param($p)
            $cli = @((Get-Process -Name 'code-cli' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$webDir\*" }).Id)
            Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" | Where-Object { $_.ParentProcessId -in $cli } |
                ForEach-Object { taskkill.exe /PID $_.ProcessId /T /F 2>&1 | Out-Null }
        }
        Wait = 4
    }
)
foreach ($a in $apps) { $a.Seen = $false; $a.Closed = 0 }

while ($true) {
    Start-Sleep -Seconds 3
    foreach ($a in $apps) {
        $main = if ($a.Find) { @(& $a.Find) } else { @(Get-Process -Name $a.Main -ErrorAction SilentlyContinue) }
        if ($main.Count -eq 0) { $a.Seen = $false; $a.Closed = 0; continue }

        $open = if ($a.Open) { & $a.Open } else { [OpenWindows]::Any([int[]]@((Get-Process -Name $a.Windows -ErrorAction SilentlyContinue).Id)) }
        if ($open) { $a.Seen = $true; $a.Closed = 0; continue }
        if (-not $a.Seen -or (& $a.Busy)) { $a.Closed = 0; continue }

        # Several checks in a row, so switching between two windows is not mistaken for closing.
        $a.Closed++
        if ($a.Closed -ge $a.Wait) {
            & $a.Quit $main
            $a.Seen = $false
            $a.Closed = 0
        }
    }
}
