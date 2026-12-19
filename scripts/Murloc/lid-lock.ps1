$ErrorActionPreference='Stop'
$log=Join-Path $PSScriptRoot 'lid-lock.log'
try {
 Add-Type -AssemblyName System.Windows.Forms
 Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition 'using System;
using System.IO;
using System.Windows.Forms;
using System.Runtime.InteropServices;
public sealed class MurlocLidWindow : NativeWindow {
 [DllImport("user32.dll",SetLastError=true)] static extern IntPtr RegisterPowerSettingNotification(IntPtr h,ref Guid g,int f);
 [DllImport("user32.dll",SetLastError=true)] static extern bool LockWorkStation();
 [DllImport("user32.dll")] static extern bool UnregisterPowerSettingNotification(IntPtr h);
 static Guid lid=new Guid("BA3E0F4D-B817-4094-A2D1-D56379E6A0F3");
 IntPtr registration; string log;
 MurlocLidWindow(string path) {
  log=path; CreateHandle(new CreateParams { Caption="Murloc lid lock" });
  registration=RegisterPowerSettingNotification(Handle,ref lid,0);
  if(registration==IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
  Write("Lid notification registered");
 }
 void Write(string s) {try {File.AppendAllText(log,DateTime.Now.ToString("s")+" "+s+Environment.NewLine);}catch{}}
 protected override void WndProc(ref Message m) {
  if(m.Msg==0x218 && m.WParam.ToInt64()==0x8013 && m.LParam!=IntPtr.Zero) {
   Guid g=(Guid)Marshal.PtrToStructure(m.LParam,typeof(Guid));
   if(g==lid && Marshal.ReadInt32(m.LParam,16)>=4) {
    int state=Marshal.ReadInt32(m.LParam,20);
    if(state==0) Write("Lid closed; LockWorkStation="+LockWorkStation());
    else Write("Lid opened");
   }
  }
  base.WndProc(ref m);
 }
 public static void Run(string path) {
  var w=new MurlocLidWindow(path);
  try {Application.Run();} finally {UnregisterPowerSettingNotification(w.registration);w.DestroyHandle();}
 }
}'
 [MurlocLidWindow]::Run($log)
} catch { Add-Content -LiteralPath $log -Value ("ERROR: "+$_); throw }
