// Win+1 = File Explorer, Win+2 = Chrome, Win+3 = VS Code, Win+4 = WhatsApp Web, Win+5 = Gmail, Win+6 = Phone Link.
// Win+7 = ChatGPT, Win+8 = Claude, Win+9 = Gemini.
// Switches to the app if it is open (press again for its next window), otherwise starts it.
// Explorer must release these keys first: HKCU\...\Explorer\Advanced, DisabledHotkeys = "123456789".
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
        public string Process, WindowClass, Title, Path, AppID, Arguments;
        public DateTime LastLaunch;
    }

    static readonly string Local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static readonly string StartMenu = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
    static readonly App[] Apps =
    {
        new App { Process = "explorer", WindowClass = "CabinetWClass", Path = "explorer.exe" },
        // Use the shell app ID to separate Chrome web apps, with title fallback for older Chrome.
        new App { Process = "chrome", WindowClass = "Chrome_WidgetWin_1", AppID = "Chrome", Title = "Google Chrome$",
                  Path = @"C:\Program Files\Google\Chrome\Application\chrome.exe" },
        new App { Process = "Code", WindowClass = "Chrome_WidgetWin_1",
                  Path = Local + @"\Programs\Microsoft VS Code\Code.exe" },
        new App { Process = "chrome", WindowClass = "Chrome_WidgetWin_1", AppID = "Chrome._crx_hnpfjngllnfapefoaidbinmjnm", Title = "WhatsApp( Web)?$",
                  Path = StartMenu + @"\Chrome Apps\WhatsApp Web.lnk" },
        new App { Process = "chrome", WindowClass = "Chrome_WidgetWin_1",
                  AppID = "Chrome._crx_fmgjjmmmlfcabfkddbjimcfncm", Title = "Gmail$",
                  Path = StartMenu + @"\Chrome Apps\Gmail.lnk" },
        new App { Process = "PhoneExperienceHost", WindowClass = "WinUIDesktopWin32WindowClass",
                  Path = "explorer.exe", Arguments = @"shell:AppsFolder\Microsoft.YourPhone_8wekyb3d8bbwe!App" },
        new App { Process = "ChatGPT", WindowClass = "Chrome_WidgetWin_1",
                  Path = "explorer.exe", Arguments = @"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!App" },
        new App { Process = "claude", WindowClass = "Chrome_WidgetWin_1",
                  Path = Local + @"\AnthropicClaude\claude.exe" },
        new App { Process = "Gemini", WindowClass = "Chrome_WidgetWin_1",
                  Path = Local + @"\Google\Gemini\Gemini.exe" },
    };

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--check")
        {
            for (int i = 0; i < Apps.Length; i++)
                Console.WriteLine("Win+{0} {1}: {2} windows", i + 1, Apps[i].Process, Find(Apps[i]).Count);
            return 0;
        }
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
            try { File.WriteAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "registered.txt"), registered + "/" + Apps.Length); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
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
            if ((DateTime.UtcNow - app.LastLaunch).TotalSeconds < 3) return;
            Process.Start(new ProcessStartInfo(app.Path, app.Arguments ?? "") { UseShellExecute = true });
            app.LastLaunch = DateTime.UtcNow;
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
            if (title.Length == 0) return true;
            if (app.AppID != null)
            {
                string id = AppId(h);
                if (String.IsNullOrEmpty(id) ? !Regex.IsMatch(title, app.Title) : id != app.AppID) return true;
            }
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

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore
    {
        void GetCount(out uint count);
        void GetAt(uint index, out Key key);
        void GetValue(ref Key key, out Prop value);
    }
    [StructLayout(LayoutKind.Sequential, Pack=4)]
    struct Key { public Guid fmtid; public uint id; }
    [StructLayout(LayoutKind.Explicit, Size=24)]
    struct Prop { [FieldOffset(0)] public ushort type; [FieldOffset(8)] public IntPtr ptr; }
    [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr h, ref Guid iid, out IPropertyStore store);
    [DllImport("ole32.dll")] static extern int PropVariantClear(ref Prop prop);
    static string AppId(IntPtr h)
    {
        Guid iid = typeof(IPropertyStore).GUID;
        IPropertyStore store;
        if (SHGetPropertyStoreForWindow(h, ref iid, out store) != 0) return null;
        try
        {
            var key = new Key { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), id = 5 };
            Prop prop;
            store.GetValue(ref key, out prop);
            try { return prop.type == 31 ? Marshal.PtrToStringUni(prop.ptr) : null; }
            finally { PropVariantClear(ref prop); }
        }
        catch (COMException) { return null; }
        finally { Marshal.ReleaseComObject(store); }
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
