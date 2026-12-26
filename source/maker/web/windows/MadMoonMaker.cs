// MadMoonMaker.exe: the maker as a Windows app, one file that opens with a double-click (make-exe.py builds it;
// maker/README.md, "The Windows app"). It holds the whole site, gives it to this computer's own browser and to nothing
// else (http://localhost:8642, the address every preview has had, so what the browser keeps for it, the ROMs and the
// projects, is there), and opens the editor in a window of its own. Nothing's installed: Windows has all it needs (.NET
// Framework 4.5 or later, in every Windows 10 and 11). It ends by itself once its last window's closed; till then its
// icon is by the clock, with Open and Close.
//
// Built without a site in it, it opens the one beside it: a "site" folder, else its own folder (the repository's, as
// it's downloaded). For the tests, --serve opens no window, and shows no icon.
//
// C# 5 and no more, so that Windows' own compiler can build it too.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("MadMoonMaker")]
[assembly: AssemblyProduct("MadMoonMaker")]
[assembly: AssemblyDescription("MadMoonMaker")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.5")]

static class MadMoonMaker
{
    const int FirstPort = 8642, LastPort = 8662;
    const string Start = "editor/index.html";
    const string About = "MadMoonMaker app ";  // What a running one answers at /app/about, its build after it
    // The browsers that can open an address in a window of its own (--app), with all they keep for it in their tabs
    static readonly string[] Windowed = { "chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "chromium.exe" };
    // A page tells the app it's there, and that it's gone (each page has this after it)
    const string Alive = "(() => {\n" +
        "  const page = Math.random().toString(36).slice(2);\n" +
        "  const here = () => fetch('/app/here?' + page, { cache: 'no-store' }).catch(() => {});\n" +
        "  here();\n" +
        "  setInterval(here, 20000);\n" +
        "  addEventListener('pageshow', (e) => { if (e.persisted) here(); });\n" +
        "  addEventListener('pagehide', () => navigator.sendBeacon('/app/gone?' + page));\n" +
        "})();\n";
    static readonly byte[] AliveTag = Encoding.UTF8.GetBytes("<script src=\"/app/alive.js\"></script>\n");
    static readonly Dictionary<string, string> Types = new Dictionary<string, string> {
        { ".html", "text/html; charset=utf-8" }, { ".js", "text/javascript; charset=utf-8" },
        { ".mjs", "text/javascript; charset=utf-8" }, { ".css", "text/css; charset=utf-8" },
        { ".json", "application/json" }, { ".svg", "image/svg+xml" }, { ".png", "image/png" }, { ".jpg", "image/jpeg" },
        { ".gif", "image/gif" }, { ".ico", "image/x-icon" }, { ".webp", "image/webp" }, { ".wasm", "application/wasm" },
        { ".zip", "application/zip" }, { ".txt", "text/plain; charset=utf-8" }, { ".md", "text/plain; charset=utf-8" },
        { ".woff", "font/woff" }, { ".woff2", "font/woff2" }, { ".ttf", "font/ttf" }, { ".mp3", "audio/mpeg" },
        { ".ogg", "audio/ogg" }, { ".wav", "audio/wav" }, { ".xml", "application/xml" }
    };

    static Dictionary<string, byte[]> held;  // The site in this file: a path -> its bytes; null: the folder's
    static string folder;                    // ... and that folder, a separator after it
    static string build;                     // Which build this is: another one that runs makes way for it
    static string address;
    static HttpListener listener;

    [STAThread]
    static int Main(string[] args)
    {
        bool window = Array.IndexOf(args, "--serve") < 0;
        try {
            if (window) Application.EnableVisualStyles();
            if (!FindSite()) {
                Say("The rest of MadMoonMaker isn't beside this file. Keep it in the folder it came in, and open it there.");
                return 1;
            }
            if (!Listen(window)) return 0;
            Thread serving = new Thread(Serve);
            serving.IsBackground = true;
            serving.Start();
            if (window) Open();
            else Console.WriteLine(address);
            Stay(window);
            listener.Close();
            return 0;
        } catch (Exception e) {
            if (!window) Console.Error.WriteLine(e);
            else Say("MadMoonMaker couldn't open.\n\n" + e.Message);
            return 1;
        }
    }

    static void Say(string text)
    {
        MessageBox.Show(text, "MadMoonMaker", MessageBoxButtons.OK, MessageBoxIcon.Information);
    }

    // ------------------------------------------------------------------------------------------------------- the site
    static bool FindSite()
    {
        Assembly me = Assembly.GetExecutingAssembly();
        using (Stream zip = me.GetManifestResourceStream("site.zip")) {
            if (zip != null) {
                held = new Dictionary<string, byte[]>();
                using (ZipArchive site = new ZipArchive(zip, ZipArchiveMode.Read)) {
                    foreach (ZipArchiveEntry entry in site.Entries) {
                        using (Stream from = entry.Open())
                        using (MemoryStream to = new MemoryStream()) {
                            from.CopyTo(to);
                            held[entry.FullName] = to.ToArray();
                        }
                    }
                }
                using (StreamReader id = new StreamReader(me.GetManifestResourceStream("build.txt"))) {
                    build = id.ReadToEnd().Trim();
                }
                return true;
            }
        }
        string here = Path.GetDirectoryName(Path.GetFullPath(me.Location));
        foreach (string at in new[] { Path.Combine(here, "site"), here }) {
            if (!File.Exists(Path.Combine(at, "editor", "index.html"))) continue;
            folder = at.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            build = folder;
            return true;
        }
        return false;
    }

    // A path's file, or null
    static byte[] Read(string path)
    {
        if (held != null) {
            byte[] data;
            return held.TryGetValue(path, out data) ? data : null;
        }
        string full = Path.GetFullPath(Path.Combine(folder, path.Replace('/', Path.DirectorySeparatorChar)));
        return full.StartsWith(folder, StringComparison.OrdinalIgnoreCase) && File.Exists(full) ? File.ReadAllBytes(full) :
            null;
    }

    // ----------------------------------------------------------------------------------------------------- the address
    // The first address of its own from 8642 on; false: there's nothing left to do (one that was open already has shown
    // its window, or the person would rather not). The address is what a browser keeps the projects by, so the first one
    // is only passed over for a program that has nothing to do with the maker
    static bool Listen(bool window)
    {
        for (int port = FirstPort; port <= LastPort; port++) {
            for (int tries = 0; ; tries++) {
                listener = new HttpListener();
                address = "http://localhost:" + port + "/";
                listener.Prefixes.Add(address);
                try {
                    listener.Start();
                    return true;
                } catch (Exception) {
                    try { listener.Close(); } catch (Exception) { }
                }
                string there = Ask("app/about", null);
                if (there != null && there.StartsWith(About)) {
                    if (there.Substring(About.Length) == build) {
                        if (window) Open();
                        return false;
                    }
                    if (tries > 20) break;
                    Ask("app/quit", "quit");  // (another build of it: this one takes its place)
                    Thread.Sleep(250);
                    continue;
                }
                string version = Ask("version.json", null);
                if (version == null || version.IndexOf("MadMoonMaker", StringComparison.Ordinal) < 0 || !window) break;
                DialogResult again = MessageBox.Show("An earlier preview of MadMoonMaker is still running, in its small " +
                    "black window.\n\nClose that window, then press Retry.", "MadMoonMaker", MessageBoxButtons.RetryCancel,
                    MessageBoxIcon.Information);
                if (again != DialogResult.Retry) return false;
            }
        }
        throw new InvalidOperationException("Another program is using every address it could have. Restart the computer, " +
            "and try again.");
    }

    static string Ask(string path, string word)
    {
        try {
            HttpWebRequest request = (HttpWebRequest)WebRequest.Create(address + path);
            request.Proxy = null;
            request.Timeout = 3000;
            if (word != null) request.Headers.Add("X-MadMoonMaker", word);
            using (WebResponse answer = request.GetResponse())
            using (StreamReader text = new StreamReader(answer.GetResponseStream())) return text.ReadToEnd();
        } catch (Exception) {
            return null;
        }
    }

    // ----------------------------------------------------------------------------------------------------- the serving
    static void Serve()
    {
        while (listener.IsListening) {
            HttpListenerContext asked;
            try {
                asked = listener.GetContext();
            } catch (Exception) {
                return;
            }
            ThreadPool.QueueUserWorkItem(delegate {
                try {
                    Answer(asked);
                } catch (Exception) {  // (a page that left before its file was sent)
                }
                try { asked.Response.Close(); } catch (Exception) { }
            });
        }
    }

    static void Answer(HttpListenerContext asked)
    {
        HttpListenerRequest request = asked.Request;
        string path = Uri.UnescapeDataString(request.Url.AbsolutePath).TrimStart('/');
        asked.Response.Headers.Add("Cache-Control", "no-cache");
        if (path.StartsWith("app/")) {
            OfTheApp(asked, path.Substring(4), request.Url.Query.TrimStart('?'));
            return;
        }
        if (path.Length > 0 && !path.EndsWith("/") && Path.GetExtension(path).Length == 0 &&
            Read(path + "/index.html") != null) {
            asked.Response.Redirect("/" + path + "/");
            return;
        }
        if (path.Length == 0 || path.EndsWith("/")) path += "index.html";
        byte[] data = Read(path);
        int status = 200;
        if (data == null) {
            status = 404;
            path = "404.html";
            data = Read(path) ?? new byte[0];
        }
        string type;
        if (!Types.TryGetValue(Path.GetExtension(path).ToLowerInvariant(), out type)) type = "application/octet-stream";
        Send(asked, status, type, data, path.EndsWith(".html") ? AliveTag : null);
    }

    static void OfTheApp(HttpListenerContext asked, string what, string page)
    {
        if (what == "alive.js") {
            Send(asked, 200, Types[".js"], Encoding.UTF8.GetBytes(Alive), null);
            return;
        }
        if (what == "about") {
            Send(asked, 200, Types[".txt"], Encoding.UTF8.GetBytes(About + build), null);
            return;
        }
        lock (Pages) {
            if (what == "here" && page.Length > 0) {
                Pages[page] = Environment.TickCount;
                seen = true;
            } else if (what == "gone") {
                Pages.Remove(page);
                left = Environment.TickCount;
            } else if (what == "quit" && SaysQuit(asked)) {
                quit = true;
            } else {
                asked.Response.StatusCode = 404;
                return;
            }
        }
        asked.Response.StatusCode = 204;
    }

    // (a header of its own, which no web page can send here)
    static bool SaysQuit(HttpListenerContext asked)
    {
        return asked.Request.Headers["X-MadMoonMaker"] == "quit";
    }

    static void Send(HttpListenerContext asked, int status, string type, byte[] data, byte[] after)
    {
        HttpListenerResponse answer = asked.Response;
        answer.StatusCode = status;
        answer.ContentType = type;
        answer.ContentLength64 = data.Length + (after == null ? 0 : after.Length);
        if (asked.Request.HttpMethod == "HEAD") return;
        answer.OutputStream.Write(data, 0, data.Length);
        if (after != null) answer.OutputStream.Write(after, 0, after.Length);
    }

    // ------------------------------------------------------------------------------------------------------ the window
    static void Open()
    {
        string page = address + Start;
        try {
            string browser = TheirBrowser();
            if (browser != null && Array.IndexOf(Windowed, Path.GetFileName(browser).ToLowerInvariant()) >= 0) {
                ProcessStartInfo start = new ProcessStartInfo(browser, "--app=" + page);
                start.UseShellExecute = false;
                Process.Start(start);
                return;
            }
        } catch (Exception) {  // (opened as any address is, then)
        }
        try {
            Process.Start(page);
        } catch (Exception) {
            Say("MadMoonMaker is running, but no browser opened. Open this address in Chrome or Edge:\n\n" + page);
        }
    }

    // The person's own browser's file, as Windows has it: where their projects from earlier previews are
    static string TheirBrowser()
    {
        string kind = Value(Registry.CurrentUser,
                            @"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice", "ProgId");
        string command = kind == null ? null : Value(Registry.ClassesRoot, kind + @"\shell\open\command", "");
        if (command == null) return null;
        string file = command.StartsWith("\"") ? command.Substring(1).Split('"')[0] : command.Split(' ')[0];
        return File.Exists(file) ? file : null;
    }

    static string Value(RegistryKey root, string path, string name)
    {
        using (RegistryKey key = root.OpenSubKey(path)) return key == null ? null : key.GetValue(name) as string;
    }

    // ------------------------------------------------------------------------------------------------ till they've gone
    const int Soon = 8000;                // How long after the last page went it ends, unless another comes
    const int Lost = 60 * 60 * 1000;      // ... and a page nothing's heard from any more counts as gone
    const int Asleep = 60 * 1000;         // A longer gap than this between two looks: the computer slept
    static readonly Dictionary<string, int> Pages = new Dictionary<string, int>();
    static bool seen, quit;
    static int left, looked = Environment.TickCount;

    static bool Done()
    {
        lock (Pages) {
            int now = Environment.TickCount, slept = unchecked(now - looked);
            looked = now;
            List<string> all = new List<string>(Pages.Keys);
            foreach (string page in all) {
                if (slept > Asleep) Pages[page] = now;
                else if (unchecked(now - Pages[page]) > Lost) {
                    Pages.Remove(page);
                    left = now;
                }
            }
            return quit || (seen && Pages.Count == 0 && unchecked(now - left) > Soon);
        }
    }

    static void Stay(bool window)
    {
        if (!window) {
            while (!Done()) Thread.Sleep(500);
            return;
        }
        using (NotifyIcon icon = new NotifyIcon()) {
            icon.ContextMenu = new ContextMenu(new[] {
                new MenuItem("Open MadMoonMaker", delegate { Open(); }),
                new MenuItem("Close MadMoonMaker", delegate { Application.Exit(); })
            });
            icon.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            icon.Text = "MadMoonMaker is running";
            icon.DoubleClick += delegate { Open(); };
            icon.Visible = true;
            System.Windows.Forms.Timer look = new System.Windows.Forms.Timer();
            look.Interval = 1000;
            look.Tick += delegate { if (Done()) Application.Exit(); };
            look.Start();
            Application.Run();
            icon.Visible = false;
        }
    }
}
