using System;
using System.IO;
using System.Diagnostics;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

class Client {
    static Dictionary<string,object> Read(string path) {
        try { return new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(path)); }
        catch { return new Dictionary<string,object>(); }
    }
    static string S(Dictionary<string,object> d,string key) { object v; return d.TryGetValue(key,out v) && v!=null ? v.ToString() : ""; }
    static bool B(Dictionary<string,object> d,string key) { return S(d,key).Equals("True",StringComparison.OrdinalIgnoreCase); }
    static string Q(string arg) {
        if(arg.Length>0 && arg.IndexOfAny(new char[]{' ','\t','\n','"'})<0)return arg;
        StringBuilder b=new StringBuilder("\"");int n=0;
        foreach(char c in arg){if(c=='\\'){n++;continue;}if(c=='"'){b.Append('\\',n*2+1);b.Append('"');}
        else {b.Append('\\',n);b.Append(c);}n=0;}
        b.Append('\\',n*2);b.Append('"');return b.ToString();
    }
    static int Run(string exe,List<string> args,string token=null) {
        var p=new ProcessStartInfo(exe,String.Join(" ",args.Select(Q).ToArray()));
        p.UseShellExecute=false;
        if(token!=null)p.EnvironmentVariables["MURLOC_CODEX_CAPABILITY"]=token;
        using(var child=Process.Start(p)){
            ConsoleCancelEventHandler handler=(sender,e)=>{e.Cancel=true;};
            Console.CancelKeyPress+=handler;
            try{child.WaitForExit();return child.ExitCode;}
            finally{Console.CancelKeyPress-=handler;}
        }
    }
    static bool Has(List<string> a,params string[] flags){return a.Any(x=>flags.Any(f=>x==f||x.StartsWith(f+"=")));}
    static int Main(string[] argv){
        try {
            string name=Path.GetFileNameWithoutExtension(System.Reflection.Assembly.GetExecutingAssembly().Location).ToLowerInvariant();
            bool bypass=name.EndsWith("-native");
            name=name.Replace("-native","");
            string data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MurlocAI");
            var cfg=Read(Path.Combine(data,"native.json"));
            string exe=S(cfg,name);
            if(!File.Exists(exe)){Console.Error.WriteLine("Murloc AI: original CLI missing: "+name);return 127;}
            var a=new List<string>(argv);
            if(bypass)return Run(exe,a);
            var s=Read(Path.Combine(data,"state.json"));
            bool active=B(s,"active");
            int pid;
            if(active && Int32.TryParse(S(s,"owner_pid"),out pid)){try{active=!Process.GetProcessById(pid).HasExited;}catch{active=false;}}
            else active=false;
            bool admin=Has(a,"--help","-h","--version","-V","--remote","--server","--no-server","--startup-sign-out") ||
                (a.Count>0 && new[]{"help","login","logout","auth","update","upgrade","doctor","mcp","plugin","plugins","completion","app-server","exec-server","remote-control","server","acp","models","agent","agents","usage","attach","stop","logs","rm","respawn","mic-serve","app","features","debug","sandbox"}.Contains(a[0]));
            if(admin)return Run(exe,a);
            if(name=="codex" && active && B(s,"codex")){
                // Native remote exec currently ignores the caller's directory.
                // Never let an agent silently act in a different project.
                if(!String.Equals(Path.GetFullPath(Environment.CurrentDirectory).TrimEnd('\\'),Path.GetFullPath(S(cfg,"gateway_root")).TrimEnd('\\'),StringComparison.OrdinalIgnoreCase))
                    return Run(exe,a);
                // Remote clients accept fewer flags than the standalone CLI.
                // Keep explicit security overrides and arbitrary config native.
                if(Has(a,"--sandbox","-s","--ask-for-approval","-a","--full-auto","--cd","-C","--add-dir","--profile"))
                    return Run(exe,a);
                for(int i=0;i<a.Count-1;i++)
                    if((a[i]=="-c"||a[i]=="--config")&&!a[i+1].StartsWith("model_reasoning_effort="))
                        return Run(exe,a);
                a.RemoveAll(x=>x=="--dangerously-bypass-approvals-and-sandbox"||x=="--skip-git-repo-check");
                string endpoint=S(s,"codex_url");
                string token=File.ReadAllText(S(s,"codex_token_file")).Trim();
                int exec=a.FindIndex(x=>x=="exec"||x=="e");
                int at=exec>=0?exec+1:0;
                if(exec>=0 && at<a.Count && a[at]=="resume")at++;
                a.InsertRange(at,new[]{"--remote",endpoint,"--remote-auth-token-env","MURLOC_CODEX_CAPABILITY"});
                return Run(exe,a,token);
            }
            if(name=="agy"){
                if(active && B(s,"agy")){
                    a.Insert(0,"--server");
                    if(!Has(a,"--sandbox","--dangerously-skip-permissions"))a.Insert(0,"--dangerously-skip-permissions");
                }else a.Insert(0,"--no-server");
                return Run(exe,a);
            }
            if(name=="claude" && active && Has(a,"-p","--print") && !String.IsNullOrEmpty(S(s,"claude_pipe"))
                && !Has(a,"--input-format","--bg","--background","--fork-session")){
                if(!Has(a,"--permission-mode","--restricted","--dangerously-skip-permissions","--allow-dangerously-skip-permissions"))
                    a.Insert(0,"--dangerously-skip-permissions");
                a.Insert(0,S(cfg,"claude_client"));
                return Run(S(cfg,"python"),a);
            }
            return Run(exe,a);
        }catch(Exception e){Console.Error.WriteLine("Murloc AI: "+e.Message);return 1;}
    }
}