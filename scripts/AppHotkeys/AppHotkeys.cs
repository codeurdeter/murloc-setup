// Win+1 = File Explorer, Win+2 = Chrome, Win+3 = VS Code, Win+4 = WhatsApp Web, whatever the taskbar order.
// Switches to the app if it is open (press again for its next window), otherwise starts it.
// Explorer must release these keys first: HKCU\...\Explorer\Advanced, DisabledHotkeys = "1234".
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

static class AppHotkeys
{
    class App
    {
        public string Process, WindowClass, Title, Path;
    }

    static readonly string Local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static readonly string StartMenu = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
    static readonly App[] Apps =
    {
        new App { Process = "explorer", WindowClass = "CabinetWClass", Path = "explorer.exe" },
        // Web apps also run as chrome.exe, so the window title (a regex) tells them apart
        new App { Process = "chrome", WindowClass = "Chrome_WidgetWin_1", Title = "Google Chrome$",
                  Path = @"C:\Program Files\Google\Chrome\Application\chrome.exe" },
        new App { Process = "Code", WindowClass = "Chrome_WidgetWin_1",
                  Path = Local + @"\Programs\Microsoft VS Code\Code.exe" },
        new App { Process = "chrome", WindowClass = "Chrome_WidgetWin_1", Title = "WhatsApp( Web)?$",
                  Path = StartMenu + @"\Chrome Apps\WhatsApp Web.lnk" },
    };

    [STAThread]
    static int Main()
    {
        bool first;
        using (new Mutex(true, @"Local\AppHotkeysMutex", out first))
        {
            if (!first) return 0;
            int registered = 0;
            for (int i = 0; i < Apps.Length; i++)
            {
                // At login, Explorer may need a moment
                for (int attempt = 0; attempt < 10; attempt++)
                {
                    if (RegisterHotKey(IntPtr.Zero, i, MOD_WIN | MOD_NOREPEAT, (uint)('1' + i))) { registered++; break; }
                    Thread.Sleep(500);
                }
            }
            if (registered == 0) return 1;

            MSG msg;
            while (GetMessage(out msg, IntPtr.Zero, 0, 0) > 0)
            {
                if (msg.message != WM_HOTKEY) continue;
                try { Open(Apps[(int)msg.wParam]); } catch (Exception) { /* app missing: ignore the key press */ }
            }
            return registered == Apps.Length ? 0 : 2;
        }
    }

    static void Open(App app)
    {
        List<IntPtr> windows = Find(app);
        if (windows.Count == 0)
        {
            Process.Start(new ProcessStartInfo(app.Path) { UseShellExecute = true });
            return;
        }
        // Windows are listed front to back. If the app is already in front, take its rearmost window.
        IntPtr target = windows.Contains(GetForegroundWindow()) ? windows[windows.Count - 1] : windows[0];
        if (IsIconic(target)) ShowWindow(target, SW_RESTORE);
        SetForegroundWindow(target);
    }

    static List<IntPtr> Find(App app)
    {
        var found = new List<IntPtr>();
        EnumWindows((h, l) =>
        {
            if (!IsWindowVisible(h)) return true;
            var text = new StringBuilder(512);
            GetClassName(h, text, text.Capacity);
            if (text.ToString() != app.WindowClass) return true;
            GetWindowText(h, text, text.Capacity);
            string title = text.ToString();
            if (title.Length == 0 || (app.Title != null && !Regex.IsMatch(title, app.Title))) return true;
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            try
            {
                using (Process p = Process.GetProcessById((int)pid))
                    if (string.Equals(p.ProcessName, app.Process, StringComparison.OrdinalIgnoreCase)) found.Add(h);
            }
            catch (ArgumentException) { /* process just closed */ }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    const uint MOD_WIN = 8, MOD_NOREPEAT = 0x4000, WM_HOTKEY = 0x0312;
    const int SW_RESTORE = 9;

    [StructLayout(LayoutKind.Sequential)]
    struct MSG { public IntPtr hwnd; public uint message; public IntPtr wParam, lParam; public uint time; public int x, y; }

    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h, int id, uint mods, uint vk);
    [DllImport("user32.dll")] static extern int GetMessage(out MSG m, IntPtr h, uint min, uint max);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
}
