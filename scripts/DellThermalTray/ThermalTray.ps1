Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Single-instance guard
$createdNew = $false
$mutex = New-Object System.Threading.Mutex($true, "Local\DellThermalTrayMutex", [ref]$createdNew)
if (-not $createdNew) {
    exit 0
}

$cctk = "C:\Program Files (x86)\Dell\Command Configure\X86_64\cctk.exe"
if (-not (Test-Path $cctk)) {
    [System.Windows.Forms.MessageBox]::Show("Dell Command | Configure (cctk.exe) not found.", "Dell Thermal Mode", "OK", "Error") | Out-Null
    exit 1
}

[System.Windows.Forms.Application]::EnableVisualStyles()

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class IconHelper {
    [DllImport("user32.dll", CharSet = CharSet.Auto)]
    public static extern bool DestroyIcon(IntPtr handle);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr FindWindow(string className, string windowName);
}
public class WindowsPowerMode {
    [DllImport("powrprof.dll")] static extern uint PowerSetUserConfiguredACPowerMode(ref Guid mode);
    [DllImport("powrprof.dll")] static extern uint PowerSetUserConfiguredDCPowerMode(ref Guid mode);
    // Settings > System > Power: sets "Plugged in" and "On battery"
    public static bool Set(string mode) {
        Guid g = new Guid(mode);
        return PowerSetUserConfiguredACPowerMode(ref g) == 0 & PowerSetUserConfiguredDCPowerMode(ref g) == 0;
    }
}
"@

# Windows power mode that goes with each Dell mode
$efficiency  = "961cc777-2547-4f9d-8174-7d86181b8a7a"
$balanced    = "00000000-0000-0000-0000-000000000000"
$performance = "ded574b5-45a0-4f42-8737-46345c09c238"
$windowsModes = @{
    "Quiet"            = $efficiency
    "Cool"             = $balanced
    "Optimized"        = $balanced
    "UltraPerformance" = $performance
}

function New-ModeIcon {
    param([string]$Letter, [System.Drawing.Color]$BgColor)
    $bmp = New-Object System.Drawing.Bitmap(32, 32)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::Transparent)

    $brush = New-Object System.Drawing.SolidBrush($BgColor)
    $g.FillEllipse($brush, 1, 1, 30, 30)

    $font = New-Object System.Drawing.Font("Segoe UI", 15, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $textBrush = [System.Drawing.Brushes]::White
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $rect = New-Object System.Drawing.RectangleF(0, 1, 32, 31)
    $g.DrawString($Letter, $font, $textBrush, $rect, $sf)

    $hIcon = $bmp.GetHicon()
    $icon = [System.Drawing.Icon]::FromHandle($hIcon).Clone()
    [IconHelper]::DestroyIcon($hIcon) | Out-Null

    $sf.Dispose()
    $font.Dispose()
    $brush.Dispose()
    $g.Dispose()
    $bmp.Dispose()
    return $icon
}

$icons = @{
    "Quiet"            = New-ModeIcon "Q" ([System.Drawing.Color]::FromArgb(34, 158, 84))
    "Optimized"        = New-ModeIcon "O" ([System.Drawing.Color]::FromArgb(0, 120, 212))
    "UltraPerformance" = New-ModeIcon "U" ([System.Drawing.Color]::FromArgb(216, 59, 1))
    "Cool"             = New-ModeIcon "C" ([System.Drawing.Color]::FromArgb(0, 153, 188))
    "Working"          = New-ModeIcon "." ([System.Drawing.Color]::FromArgb(110, 110, 110))
}

$labels = @{
    "Quiet"            = "Quiet"
    "Optimized"        = "Optimized"
    "UltraPerformance" = "Ultra Performance"
    "Cool"             = "Cool"
}

$notifyIcon = New-Object System.Windows.Forms.NotifyIcon
$notifyIcon.Icon = $icons["Working"]
$notifyIcon.Text = "Dell Thermal Mode: Checking..."
$notifyIcon.Visible = $true

$menu = New-Object System.Windows.Forms.ContextMenuStrip

$script:modeItems = @{}
$modesOrder = @(
    @{ Key = "Quiet";            Label = "Quiet  (Least fan noise)" },
    @{ Key = "Cool";             Label = "Cool  (Cooler to touch)" },
    @{ Key = "Optimized";        Label = "Optimized  (Everyday use)" },
    @{ Key = "UltraPerformance"; Label = "Ultra Performance  (Games)" }
)

$script:activeProc = $null
$script:pendingMode = $null
$script:currentMode = $null

function Set-MenuEnabled([bool]$enabled) {
    foreach ($k in $script:modeItems.Keys) {
        $script:modeItems[$k].Enabled = $enabled
    }
    $refreshItem.Enabled = $enabled
}

function Update-UIForMode([string]$mode) {
    $script:currentMode = $mode
    foreach ($k in $script:modeItems.Keys) {
        $script:modeItems[$k].Checked = ($k -eq $mode)
    }
    if ($icons.ContainsKey($mode)) {
        $notifyIcon.Icon = $icons[$mode]
    } else {
        $notifyIcon.Icon = $icons["Working"]
    }
    $nice = if ($labels.ContainsKey($mode)) { $labels[$mode] } else { $mode }
    $notifyIcon.Text = "Dell Thermal Mode: $nice"
}

function Start-CctkCommand([string]$argsStr, [string]$targetMode) {
    if ($null -ne $script:activeProc) { return }
    $script:pendingMode = $targetMode
    Set-MenuEnabled $false
    $notifyIcon.Icon = $icons["Working"]
    if ($targetMode) {
        $nice = $labels[$targetMode]
        $notifyIcon.Text = "Dell Thermal Mode: Switching to $nice..."
    } else {
        $notifyIcon.Text = "Dell Thermal Mode: Reading..."
    }

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $cctk
    $psi.Arguments = $argsStr
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $proc.Start() | Out-Null
    $script:activeProc = $proc
    $pollTimer.Start()
}

foreach ($m in $modesOrder) {
    $item = New-Object System.Windows.Forms.ToolStripMenuItem($m.Label)
    $item.Tag = $m.Key
    $item.Add_Click({
        param($sender, $e)
        $target = [string]$sender.Tag
        Start-CctkCommand "--ThermalManagement=$target" $target
    })
    $menu.Items.Add($item) | Out-Null
    $script:modeItems[$m.Key] = $item
}

$menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator)) | Out-Null

$refreshItem = New-Object System.Windows.Forms.ToolStripMenuItem("Refresh current mode")
$refreshItem.Add_Click({
    Start-CctkCommand "--ThermalManagement" $null
})
$menu.Items.Add($refreshItem) | Out-Null

$exitItem = New-Object System.Windows.Forms.ToolStripMenuItem("Exit")
$exitItem.Add_Click({
    $notifyIcon.Visible = $false
    $notifyIcon.Dispose()
    [System.Windows.Forms.Application]::Exit()
})
$menu.Items.Add($exitItem) | Out-Null

$notifyIcon.ContextMenuStrip = $menu

# Also open the menu on left-click for convenience
$notifyIcon.Add_MouseClick({
    param($sender, $e)
    if ($e.Button -eq [System.Windows.Forms.MouseButtons]::Left) {
        $mi = [System.Windows.Forms.NotifyIcon].GetMethod("ShowContextMenu", [System.Reflection.BindingFlags]"Instance,NonPublic")
        $mi.Invoke($notifyIcon, $null)
    }
})

$pollTimer = New-Object System.Windows.Forms.Timer
$pollTimer.Interval = 200
$pollTimer.Add_Tick({
    if ($null -eq $script:activeProc) {
        $pollTimer.Stop()
        return
    }
    if ($script:activeProc.HasExited) {
        $pollTimer.Stop()
        $out = $script:activeProc.StandardOutput.ReadToEnd()
        $err = $script:activeProc.StandardError.ReadToEnd()
        $code = $script:activeProc.ExitCode
        $script:activeProc.Dispose()
        $script:activeProc = $null

        # Only after a switch from this menu, so a Windows mode chosen by hand is kept at startup
        if ($code -eq 0 -and $script:pendingMode) {
            try { [WindowsPowerMode]::Set($windowsModes[$script:pendingMode]) | Out-Null } catch {}
        }

        $combined = "$out`n$err"
        if ($combined -match "ThermalManagement=([A-Za-z]+)") {
            $detected = $Matches[1]
            Update-UIForMode $detected
        } elseif ($code -eq 0 -and $script:pendingMode) {
            Update-UIForMode $script:pendingMode
        } else {
            if ($script:currentMode) {
                Update-UIForMode $script:currentMode
            } else {
                $notifyIcon.Text = "Dell Thermal Mode: Unknown"
            }
        }
        $script:pendingMode = $null
        Set-MenuEnabled $true
    }
})

# Re-add the icon after the taskbar (re)starts. At logon the tray may not be ready yet,
# and an elevated process does not get Explorer's "TaskbarCreated" message.
$script:trayHwnd = [IntPtr]::Zero
$script:trayTicks = 0
$trayTimer = New-Object System.Windows.Forms.Timer
$trayTimer.Interval = 5000
$trayTimer.Add_Tick({
    $h = [IconHelper]::FindWindow("Shell_TrayWnd", $null)
    if ($h -ne $script:trayHwnd) {
        $script:trayHwnd = $h
        $script:trayTicks = 0
    }
    if ($h -eq [IntPtr]::Zero -or $script:trayTicks -gt 6) { return }
    $script:trayTicks++
    if ($script:trayTicks -eq 2 -or $script:trayTicks -eq 6) {
        $notifyIcon.Visible = $false
        $notifyIcon.Visible = $true
    }
})
$trayTimer.Start()

# Initial read on startup
Start-CctkCommand "--ThermalManagement" $null

$appContext = New-Object System.Windows.Forms.ApplicationContext
[System.Windows.Forms.Application]::Run($appContext)

$mutex.ReleaseMutex() | Out-Null
$mutex.Dispose()
