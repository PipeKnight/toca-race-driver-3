using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("TOCA Race Driver 3 Recompilation")]
[assembly: AssemblyDescription("Portable launcher for TOCA Race Driver 3 Recompilation")]
[assembly: AssemblyProduct("TOCA Race Driver 3 Recompilation")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyVersion(TocaRecomp.Version + ".0")]
[assembly: AssemblyFileVersion(TocaRecomp.Version + ".0")]
[assembly: AssemblyInformationalVersion(TocaRecomp.Version)]

internal static class TocaRecomp
{
    internal const string Version = "1.1.4";
    private const string SupportPrefix = "support/";

    private const string Usage =
        "Double-click the EXE to choose or reopen a PS2 disc image.\nUsage: TocaRecomp-Windows-x64.exe --disc PATH [--data-dir PATH] [--setup-dir PATH]\n" +
        "                     [--windowed | --fullscreen] [--direct | --setup-only] [--road-america PATH]\n" +
        "                     [--dtm-mod PATH] [--no-save] [--frame-limit COUNT] [--soften-engine-cutouts]\n\n" +
        "Run TOCA Race Driver 3 for Windows 11 x64 using your retail PS2 disc.\n" +
        "--disc PATH          ISO, DVD CHD, or folder containing the extracted disc files.\n" +
        "--data-dir PATH      Saves, settings, caches, and runtime logs. Defaults to the launcher folder.\n" +
        "--setup-dir PATH     Portable toolchain and build files. Defaults to setup under the data folder.\n" +
        "--road-america PATH  Enable a locally built circuit pack and use its separate memory card.\n" +
        "--dtm-mod PATH       Load local DTM car overlays and use a separate memory card.\n" +
        "--windowed          Open a window.\n" +
        "--fullscreen        Open fullscreen (standalone default).\n" +
        "--original-aspect   Use original 4:3 output.\n" +
        "--wide-camera       Fit the race camera to the window up to 32:9.\n" +
        "--widescreen        Request 16:9 output while preserving its aspect ratio.\n" +
        "--window-size WxH    Set the output window independently of render scale.\n" +
        "--presentation MODE Use standard or sdl for the final window copy.\n" +
        "--graphics-api API  Select auto, dx12 or vulkan for rendering.\n" +
        "--road-filter off|2|4    Set the perspective texture sample count.\n" +
        "--mip-filter guest|base|blend    Select existing mip levels.\n" +
        "--render-scale N    Use 1 to 4, 6, 8, auto, low-spec or low-spec-single.\n" +
        "--controller-layout L  Use classic, racing-triggers or wheel.\n" +
        "--direct            Launch an existing build without running setup.\n" +
        "--prepare           Build the local runner and exit (--setup-only also works).\n" +
        "--inspect-disc      Print the disc's serial, revision and video mode.\n" +
        "--no-save           Run without a memory card.\n" +
        "--soften-engine-cutouts  Mix live engine loops through brief losses of volume.\n" +
        "--frame-limit COUNT Stop after this many guest frames (0 means no limit).\n" +
        "--help              Show this help message.\n" +
        "--version           Show the launcher version.";

    [DllImport("kernel32.dll")]
    private static extern uint GetConsoleProcessList(uint[] list, uint size);

    [DllImport("kernel32.dll")]
    private static extern bool FreeConsole();

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr CreateJobObject(IntPtr security, string name);

    [DllImport("kernel32.dll")]
    private static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] limits, uint size);

    [DllImport("kernel32.dll")]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    // Whoever ends this program, for example in the Task Manager, ends only this one process. Windows then ends the setup or the
    // game with it, because nobody else holds the job. From my port of the first WRC (1c14f6d).
    private static IntPtr together;

    private static bool EndTogether(bool wanted)
    {
        var limits = new byte[144];  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION of a 64-bit program
        if (wanted) limits[17] = 0x20;  // LimitFlags at 16: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, 0x2000
        return SetInformationJobObject(together, 9, limits, (uint)limits.Length);
    }

    private static void TieTogether()
    {
        together = CreateJobObject(IntPtr.Zero, null);
        if (together == IntPtr.Zero || !EndTogether(true) || !AssignProcessToJobObject(together, Process.GetCurrentProcess().Handle))
            Console.Error.WriteLine("The parts of the setup are not tied together");
    }

    [STAThread]
    private static int Main(string[] args)
    {
        if (Array.IndexOf(args, "--help") >= 0)
        {
            Console.WriteLine(Usage);
            return 0;
        }
        if (args.Length == 1 && args[0] == "--version")
        {
            Console.WriteLine("TOCA Race Driver 3 Recompilation " + Version);
            return 0;
        }

        try
        {
            int status = Launch(args);
            if (status != 0 && args.Length == 0)
                ShowFailure("Setup or launch stopped with code " + status + ". See the console for details.");
            return status;
        }
        catch (ArgumentException error)
        {
            Console.Error.WriteLine(error.Message);
            if (args.Length == 0) ShowFailure(error.Message);
            return 2;
        }
        catch (Win32Exception error)
        {
            Console.Error.WriteLine("Could not start the Windows launcher helper. " + error.Message);
            if (args.Length == 0) ShowFailure(error.Message);
            return 3;
        }
        catch (IOException error)
        {
            Console.Error.WriteLine("Could not access the launcher files. " + error.Message);
            if (args.Length == 0) ShowFailure(error.Message);
            return 3;
        }
        catch (UnauthorizedAccessException error)
        {
            Console.Error.WriteLine("Could not access the launcher files. " + error.Message);
            if (args.Length == 0) ShowFailure(error.Message);
            return 3;
        }
    }

    private static void ShowFailure(string message)
    {
        if (Environment.UserInteractive && !Console.IsInputRedirected &&
            Environment.GetEnvironmentVariable("RECOMPLAUNCHER") != "1")
            MessageBox.Show(message, "TOCA Race Driver 3", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    private static int Launch(string[] args)
    {
        string disc = null;
        string data = Environment.GetEnvironmentVariable("RECOMPLAUNCHER") == "1"
            ? Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA") : null;
        if (string.IsNullOrEmpty(data)) data = AppDomain.CurrentDomain.BaseDirectory;
        string setup = null;
        string roadAmerica = null;
        string dtmMod = null;
        string display = null;
        string graphicsApi = null;
        string presentation = null;
        string renderScale = null, roadFilter = null, mipFilter = null;
        string windowSize = null;
        string controllerLayout = null;
        string picture = null;
        bool direct = false;
        bool setupOnly = false;
        bool inspectDisc = false;
        bool noSave = false;
        bool softenEngine = false;
        uint frameLimit = 0;

        for (int index = 0; index < args.Length; index++)
        {
            switch (args[index])
            {
                case "--disc": disc = ReadPath(args, ref index); break;
                case "--data-dir": data = ReadPath(args, ref index); break;
                case "--setup-dir": setup = ReadPath(args, ref index); break;
                case "--road-america": roadAmerica = ReadPath(args, ref index); break;
                case "--dtm-mod": dtmMod = ReadPath(args, ref index); break;
                case "--windowed":
                case "--fullscreen":
                    if (display != null && display != args[index])
                        throw new ArgumentException("Choose either --windowed or --fullscreen.");
                    display = args[index];
                    break;
                case "--direct": direct = true; break;
                case "--wide-camera":
                case "--original-aspect":
                case "--widescreen": picture = args[index]; break;
                case "--controller-layout":
                    if (++index == args.Length || (args[index] != "classic" && args[index] != "racing-triggers" && args[index] != "wheel"))
                        throw new ArgumentException("Controller layout must be classic, racing-triggers or wheel.");
                    controllerLayout = args[index];
                    break;
                case "--window-size":
                    if (++index == args.Length)
                        throw new ArgumentException("--window-size requires WIDTHxHEIGHT.");
                    string[] parts = args[index].Split('x');
                    int width, height;
                    if (parts.Length != 2 || !Int32.TryParse(parts[0], out width) ||
                        !Int32.TryParse(parts[1], out height) ||
                        width < 320 || width > 7680 || height < 240 || height > 4320)
                        throw new ArgumentException("Window size must be between 320x240 and 7680x4320.");
                    windowSize = width + "x" + height;
                    break;
                case "--presentation":
                    if (++index == args.Length || (args[index] != "standard" && args[index] != "sdl"))
                        throw new ArgumentException("--presentation requires standard or sdl.");
                    presentation = args[index];
                    break;
                case "--graphics-api":
                    if (++index == args.Length || (args[index] != "auto" &&
                        args[index] != "vulkan" && args[index] != "dx12"))
                        throw new ArgumentException("--graphics-api requires auto, dx12, or vulkan.");
                    graphicsApi = args[index];
                    break;
                case "--road-filter":
                    if (++index == args.Length || (args[index] != "off" && args[index] != "2" && args[index] != "4"))
                        throw new ArgumentException("Choose --road-filter off, 2 or 4.");
                    roadFilter = args[index] == "off" ? "0" : args[index];
                    break;
                case "--mip-filter":
                    if (++index == args.Length || (args[index] != "guest" && args[index] != "base" && args[index] != "blend"))
                        throw new ArgumentException("Choose --mip-filter guest, base or blend.");
                    mipFilter = args[index];
                    break;
                case "--render-scale":
                    if (++index == args.Length || (args[index] != "auto" &&
                        args[index] != "low-spec" && args[index] != "low-spec-single" &&
                        (args[index].Length != 1 || "123468".IndexOf(args[index][0]) < 0)))
                        throw new ArgumentException("--render-scale requires auto, low-spec, low-spec-single, 1, 2, 3, 4, 6 or 8.");
                    renderScale = args[index];
                    break;
                case "--prepare":
                case "--setup-only": setupOnly = true; break;
                case "--inspect-disc": inspectDisc = true; break;
                case "--no-save": noSave = true; break;
                case "--soften-engine-cutouts": softenEngine = true; break;
                case "--frame-limit":
                    if (++index == args.Length || !uint.TryParse(args[index], NumberStyles.None,
                        CultureInfo.InvariantCulture, out frameLimit))
                        throw new ArgumentException("--frame-limit requires a nonnegative integer.");
                    break;
                default: throw new ArgumentException("Unknown option " + args[index] + ". Run --help for usage.");
            }
        }

        // A launcher starts the finished game: no empty console window of our own beside it. One that somebody else
        // uses, such as a terminal, stays. (Taken from our Wangan Midnight launcher.)
        bool quiet = direct && GetConsoleProcessList(new uint[2], 2) < 2;
        if (quiet) FreeConsole();

        bool standalone = Environment.GetEnvironmentVariable("RECOMPLAUNCHER") != "1";
        bool portable = standalone && !direct && !setupOnly && !inspectDisc;
        var screen = new DiscDisplay(data, portable, display, picture, windowSize != null);
        string remembered = Path.Combine(data, "disc-path.txt");
        if (disc == null && (args.Length == 0 && standalone) && File.Exists(remembered))
            disc = File.ReadAllText(remembered).Trim();
        if (args.Length == 0 && portable && Environment.UserInteractive && !Console.IsInputRedirected)
        {
            disc = screen.SelectDisc(disc, "TOCA Race Driver 3", "DVD images (*.iso;*.chd)|*.iso;*.chd", portable && args.Length == 0);
            if (disc == null) return 0;
        }
        if (String.IsNullOrEmpty(disc)) throw new ArgumentException("Provide your disc path with --disc.");
        display = screen.Mode;
        if (graphicsApi == null && portable && String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_GPU_BACKEND")))
            graphicsApi = screen.Graphics;
        if (renderScale == null && portable &&
            String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_SCALE")) &&
            String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_AUTO_SCALE")) &&
            String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_LOW_SPEC_PROFILE")))
            renderScale = screen.Scale;
        bool wideCamera = screen.Picture == "--wide-camera";
        bool widescreen = screen.Picture == "--widescreen";
        if (portable && display == "--windowed" && (wideCamera || widescreen) && windowSize == null &&
            String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_WINDOW_SIZE")) &&
            renderScale != "low-spec" && renderScale != "low-spec-single") windowSize = "1280x720";
        if (direct && setupOnly) throw new ArgumentException("Choose either --direct or --setup-only.");
        if (setup == null) setup = Path.Combine(data, "setup");
        if (!File.Exists(disc) && !Directory.Exists(disc))
            throw new ArgumentException("Disc source does not exist: " + disc);
        if (direct && !Directory.Exists(setup))
            throw new IOException("This build is not prepared. Run once without --direct to set up the game.");
        if (roadAmerica != null && !Directory.Exists(roadAmerica))
            throw new ArgumentException("Road America add-on directory does not exist: " + roadAmerica);
        if (dtmMod != null && !Directory.Exists(dtmMod))
            throw new ArgumentException("DTM mod directory does not exist: " + dtmMod);

        string python = Path.Combine(setup, "tools", "python", "python.exe");
        string toolRoot = Path.Combine(setup, "tools");
        ToolIntegrity.CheckRoot(toolRoot);
        if (!ToolIntegrity.Matches(Path.Combine(toolRoot, "python"), "python"))
        {
            if (direct) throw new IOException("Run --prepare before using --direct.");
            InstallPython(setup, setupOnly);
        }
        TieTogether();
        string support = PrepareSupport(data, direct);
        var command = new List<string> { "-B", "-I", "-X", "utf8", Path.Combine(support, "Run-PreparedWindows.py") };
        command.AddRange(new[] { "-Disc", disc, "-DataDirectory", data, "-SetupDirectory", setup });
        foreach (var name in ToolIntegrity.ToolNames)
        {
            if (name == "python" || ToolIntegrity.Matches(Path.Combine(toolRoot, name), name)) continue;
            if (direct) throw new IOException("Missing or damaged " + name + ". Run --prepare to repair the tools.");
            command.AddRange(new[] { "-RepairTool", name });
        }
        if (direct) command.Add("-Direct");
        if (setupOnly) command.Add("-SetupOnly");
        if (inspectDisc) command.Add("-InspectDisc");
        if (noSave) command.Add("-NoSave");
        if (wideCamera) command.Add("-WideCamera");
        if (widescreen) command.Add("-Widescreen");
        if (roadAmerica != null)
        {
            command.Add("-RoadAmericaDirectory");
            command.Add(roadAmerica);
        }
        if (dtmMod != null)
        {
            command.Add("-DtmModDirectory");
            command.Add(dtmMod);
        }
        if (display == "--fullscreen" || (display == null &&
            Environment.GetEnvironmentVariable("RECOMPLAUNCHER") == "1" &&
            Environment.GetEnvironmentVariable("RECOMPLAUNCHER_MODE") == "bigpicture"))
            command.Add("-Fullscreen");
        if (frameLimit != 0)
        {
            command.Add("-FrameLimit");
            command.Add(frameLimit.ToString(CultureInfo.InvariantCulture));
        }

        var startInfo = new ProcessStartInfo(python, string.Join(" ", command.ConvertAll(Quote))) {
            UseShellExecute = false,
            CreateNoWindow = quiet, RedirectStandardOutput = quiet, RedirectStandardError = quiet
        };
        if (softenEngine || (portable && screen.EngineBlend && Environment.GetEnvironmentVariable("PS2_TOCA_ENGINE_BLEND") == null))
            startInfo.EnvironmentVariables["PS2_TOCA_ENGINE_BLEND"] = "1";
        if (windowSize != null) startInfo.EnvironmentVariables["PS2_WINDOW_SIZE"] = windowSize;
        if (presentation != null)
            startInfo.EnvironmentVariables["PS2_TOCA_SDL_PRESENT"] = presentation == "sdl" ? "1" : "0";
        if (graphicsApi == "auto") startInfo.EnvironmentVariables.Remove("PS2_GPU_BACKEND");
        else if (graphicsApi != null) startInfo.EnvironmentVariables["PS2_GPU_BACKEND"] = graphicsApi;
        if (renderScale == "low-spec" || renderScale == "low-spec-single")
        {
            var env = startInfo.EnvironmentVariables;
            env["PS2_LOW_SPEC_PROFILE"] = renderScale;
            env["PS2_HW_CHECK_THREADS"] = "0";
            env["PS2_NO_VU_THREAD"] = "1";
            env["PS2_EE_LIVE_JOBS"] = "1";
            env["PS2_VU_LIVE_JOBS"] = "1";
            if (renderScale == "low-spec-single") env["PS2_ONE_THREAD"] = "1";
            if (windowSize == null && !command.Contains("-Fullscreen")) env["PS2_WINDOW_SIZE"] = "640x480";
            renderScale = "1";
        }
        if (roadFilter != null) startInfo.EnvironmentVariables["PS2_ROAD_AF"] = roadFilter;
        if (mipFilter != null) startInfo.EnvironmentVariables["PS2_MIP_FILTER"] = mipFilter;
        if (renderScale != null)
        {
            startInfo.EnvironmentVariables["PS2_AUTO_SCALE"] = renderScale == "auto" ? "1" : "0";
            if (renderScale != "auto") startInfo.EnvironmentVariables["PS2_SCALE"] = renderScale;
        }
        if (controllerLayout != null) startInfo.EnvironmentVariables["PS2_PAD_PROFILE"] = controllerLayout;
        using (var discHandle = File.Exists(disc) ? File.Open(disc, FileMode.Open, FileAccess.Read, FileShare.Read) : null)
        using (Process helper = Process.Start(startInfo))
        {
            if (quiet)
            {
                // Without a console the messages have to be passed on to whoever started this program.
                var said = new[] {
                    helper.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput()),
                    helper.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError())
                };
                try { Task.WaitAll(said); } catch (AggregateException) { }
            }
            helper.WaitForExit();
            // An editor that the player opened from the game with keys.ini belongs to the job too. It stays open.
            EndTogether(false);
            if (helper.ExitCode == 0 && standalone && !inspectDisc && !noSave &&
                roadAmerica == null && dtmMod == null && File.Exists(disc))
            {
                try { File.WriteAllText(remembered, Path.GetFullPath(disc)); }
                catch (IOException) { Console.Error.WriteLine("Could not remember the disc path."); }
                catch (UnauthorizedAccessException) { Console.Error.WriteLine("Could not remember the disc path."); }
            }
            return helper.ExitCode;
        }
    }

    private static void InstallPython(string setup, bool reportProgress)
    {
        string tools = Directory.CreateDirectory(Path.Combine(setup, "tools")).FullName;
        string target = Path.Combine(tools, "python");
        using (File.Open(Path.Combine(tools, ".python-bootstrap.lock"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None))
        {
            if (ToolIntegrity.Matches(target, "python")) return;
            if (reportProgress) Console.WriteLine("progress 0.02 Installing the embedded Python runtime");
            string staging = Path.Combine(tools, ".python-" + Guid.NewGuid().ToString("N"));
            string backup = staging + ".previous";
            try
            {
                using (Stream resource = typeof(TocaRecomp).Assembly.GetManifestResourceStream("bootstrap/python.zip"))
                using (var archive = new ZipArchive(resource, ZipArchiveMode.Read))
                    archive.ExtractToDirectory(staging);
                if (!ToolIntegrity.Matches(staging, "python")) throw new IOException("The embedded Python runtime is incomplete.");
                if (Directory.Exists(target)) Directory.Move(target, backup);
                try { Directory.Move(staging, target); }
                catch (IOException)
                {
                    if (Directory.Exists(backup)) Directory.Move(backup, target);
                    throw;
                }
            }
            finally { if (Directory.Exists(staging)) Directory.Delete(staging, true); }
        }
    }

    private static string PrepareSupport(string data, bool direct)
    {
        Assembly launcher = typeof(TocaRecomp).Assembly;
        // Different builds can use the same data directory without replacing each other's setup files.
        string directory = Path.Combine(data, ".launcher", launcher.ManifestModule.ModuleVersionId.ToString("N"));
        string[] resources = direct
            ? new[] { "Run-PreparedWindows.py", "Inspect-GameDisc.py", "WindowsBackend.json", "recomplauncher.json" }
                .Select(name => SupportPrefix + name).ToArray()
            : launcher.GetManifestResourceNames().Where(name => name.StartsWith(SupportPrefix, StringComparison.Ordinal)).ToArray();
        foreach (string name in resources)
        {
            string relative = name.Substring(SupportPrefix.Length).Replace('/', Path.DirectorySeparatorChar);
            string file = Path.Combine(directory, relative);
            using (Stream resource = launcher.GetManifestResourceStream(name))
            using (var contents = new MemoryStream())
            {
                if (resource == null) throw new IOException("The embedded launcher file is missing: " + relative);
                resource.CopyTo(contents);
                WriteSupportFile(file, contents.ToArray());
            }
        }
        return directory;
    }

    private static void WriteSupportFile(string file, byte[] contents)
    {
        if (MatchesSupportFile(file, contents)) return;

        Directory.CreateDirectory(Path.GetDirectoryName(file));
        string temporary = Path.Combine(Path.GetDirectoryName(file), Guid.NewGuid().ToString("N") + ".tmp");
        try
        {
            File.WriteAllBytes(temporary, contents);
            if (File.Exists(file))
                File.Replace(temporary, file, null, true);
            else
                File.Move(temporary, file);
        }
        catch (IOException)
        {
            // Another launch may have published the same complete file while this copy was being written.
            if (!MatchesSupportFile(file, contents)) throw;
        }
        finally
        {
            File.Delete(temporary);
        }
    }

    private static bool MatchesSupportFile(string file, byte[] contents)
    {
        try
        {
            using (var saved = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            {
                if (saved.Length != contents.Length) return false;
                byte[] bytes = new byte[contents.Length];
                int offset = 0;
                while (offset < bytes.Length)
                {
                    int read = saved.Read(bytes, offset, bytes.Length - offset);
                    if (read == 0) return false;
                    offset += read;
                }
                return bytes.SequenceEqual(contents);
            }
        }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
    }

    private static string ReadPath(string[] args, ref int index)
    {
        string option = args[index++];
        if (index == args.Length || string.IsNullOrWhiteSpace(args[index]) || args[index].StartsWith("--", StringComparison.Ordinal))
            throw new ArgumentException(option + " requires a path.");
        return Path.GetFullPath(args[index]);
    }

    private static string Quote(string value)
    {
        if (value.Length != 0 && value.IndexOfAny(new[] { ' ', '\t', '"' }) == -1) return value;
        var result = new StringBuilder("\"");
        int slashes = 0;
        foreach (char character in value)
        {
            if (character == '\\')
            {
                slashes++;
                continue;
            }
            if (character == '"') result.Append('\\', slashes + 1);
            result.Append('\\', slashes).Append(character);
            slashes = 0;
        }
        return result.Append('\\', slashes * 2).Append('"').ToString();
    }
}

// Standalone display preferences. Managed and diagnostic launches keep their own defaults.
internal sealed class DiscDisplay
{
    internal string Mode, Picture;
    readonly string file;
    readonly bool fixedMode, fixedPicture;
    ComboBox modes, pictures, scales, graphics;
    CheckBox blend;
    internal bool EngineBlend;
    internal string Scale, Graphics;
    static readonly string[] Backends = { null, "dx12", "vulkan" };
    static readonly string[] Scales = { null, "auto", "low-spec", "low-spec-single", "1", "2", "3", "4", "6", "8" };
    static readonly string[] Modes = { "--fullscreen", "--windowed" };
    static readonly string[] Pictures = { "--wide-camera", "--widescreen", "--original-aspect" };

    internal DiscDisplay(string data, bool standalone, string mode, string picture, bool sized)
    {
        file = Path.Combine(data, "display.txt");
        Mode = mode;
        Picture = picture;
        if (!standalone) return;
        fixedMode = mode != null || sized;
        fixedPicture = picture != null;
        string[] saved = File.Exists(file) ? File.ReadAllLines(file) : new string[0];
        // Keep the original two-line format compatible with older launchers.
        string apiFile = Path.Combine(data, "graphics-api.txt");
        string blendFile = Path.Combine(data, "engine-blend.txt");
        EngineBlend = File.Exists(blendFile) && File.ReadAllText(blendFile).Trim() == "1";
        if (File.Exists(apiFile))
        {
            string value = File.ReadAllText(apiFile).Trim();
            if (Array.IndexOf(Backends, value) > 0) Graphics = value;
        }
        string scaleFile = Path.Combine(data, "render-scale.txt");
        if (File.Exists(scaleFile))
        {
            string value = File.ReadAllText(scaleFile).Trim();
            if (Array.IndexOf(Scales, value) > 0) Scale = value;
        }
        if (Mode == null)
            Mode = sized ? Modes[1] : saved.Length == 2 && Array.IndexOf(Modes, saved[0]) >= 0 ? saved[0] : Modes[0];
        if (!fixedPicture)
            Picture = saved.Length == 2 && Array.IndexOf(Pictures, saved[1]) >= 0 ? saved[1] : Pictures[0];
    }

    internal void Attach(FlowLayoutPanel panel)
    {
        modes = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList, Enabled = !fixedMode };
        modes.Items.AddRange(new[] { "Display: Fullscreen", "Display: Windowed" });
        modes.SelectedIndex = Array.IndexOf(Modes, Mode);
        pictures = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList, Enabled = !fixedPicture };
        pictures.Items.AddRange(new[] { "Picture: Fit race camera to screen (up to 32:9)",
                                        "Picture: Request 16:9", "Picture: Original 4:3" });
        pictures.SelectedIndex = Array.IndexOf(Pictures, Picture);
        panel.Controls.Add(modes);
        panel.Controls.Add(pictures);
        scales = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList };
        scales.Items.AddRange(new[] { "Render scale: Use game settings", "Auto (2x to 1x if needed)",
            "Low Spec (1x)", "Low Spec (1x, single thread)", "1x (native)", "2x", "3x",
            "4x", "6x (very demanding)", "8x (very demanding)" });
        scales.SelectedIndex = Array.IndexOf(Scales, Scale);
        panel.Controls.Add(scales);
        graphics = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList };
        graphics.Items.AddRange(new[] { "Graphics API: Automatic", "Graphics API: Direct3D 12", "Graphics API: Vulkan" });
        graphics.SelectedIndex = Array.IndexOf(Backends, Graphics);
        panel.Controls.Add(graphics);
        blend = new CheckBox { Text = "Soften engine cutouts", Checked = EngineBlend, AutoSize = true };
        panel.Controls.Add(blend);
    }

    internal void Accept()
    {
        if (!fixedMode) Mode = Modes[modes.SelectedIndex];
        if (!fixedPicture) Picture = Pictures[pictures.SelectedIndex];
        if (fixedMode || fixedPicture) return;
        Directory.CreateDirectory(Path.GetDirectoryName(file));
        File.WriteAllLines(file, new[] { Mode, Picture });
        Graphics = Backends[graphics.SelectedIndex];
        EngineBlend = blend.Checked;
        File.WriteAllText(Path.Combine(Path.GetDirectoryName(file), "engine-blend.txt"), EngineBlend ? "1" : "0");
        File.WriteAllText(Path.Combine(Path.GetDirectoryName(file), "graphics-api.txt"), Graphics ?? "");
        Scale = Scales[scales.SelectedIndex];
        File.WriteAllText(Path.Combine(Path.GetDirectoryName(file), "render-scale.txt"), Scale ?? "");
    }

    string QuickFile { get { return Path.Combine(Path.GetDirectoryName(file), "quick-play.txt"); } }

    // Only skip the form. Keep the same disc checks, runner selection and update path.
    internal bool CanResume(string previous, bool shift, bool allowChd)
    {
        if (shift || String.IsNullOrEmpty(previous) || !File.Exists(QuickFile)) return false;
        if (!previous.EndsWith(".iso", StringComparison.OrdinalIgnoreCase) &&
            !(allowChd && previous.EndsWith(".chd", StringComparison.OrdinalIgnoreCase))) return false;
        try {
            return String.Equals(File.ReadAllText(QuickFile), previous, StringComparison.OrdinalIgnoreCase)
                && File.Exists(previous);
        }
        catch (IOException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
    }

    internal void RememberChoice(string path, bool enabled)
    {
        if (enabled || File.Exists(QuickFile))
            File.WriteAllText(QuickFile, enabled ? Path.GetFullPath(path) : "");
    }

    internal string SelectDisc(string previous, string title, string filter, bool quickAllowed)
    {
        bool resume = quickAllowed && CanResume(previous, false, filter.Contains("*.chd"));
        if (resume && (Control.ModifierKeys & Keys.Shift) == 0) return previous;
        Application.EnableVisualStyles();
        using (var form = new Form { Text = title, StartPosition = FormStartPosition.CenterScreen,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, AutoScaleMode = AutoScaleMode.Font })
        {
            var panel = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false,
                Padding = new Padding(14), AutoSize = true, Dock = DockStyle.Fill };
            form.Controls.Add(panel);
            panel.Controls.Add(new Label { Text = "PS2 disc image", AutoSize = true });
            var path = new TextBox { Text = previous, Width = 340 };
            panel.Controls.Add(path);
            var browse = new Button { Text = "Browse...", Width = 110, Height = 30 };
            browse.Click += delegate {
                using (var picker = new OpenFileDialog { Title = title, Filter = filter, RestoreDirectory = true })
                {
                    if (File.Exists(path.Text)) picker.FileName = path.Text;
                    if (picker.ShowDialog(form) == DialogResult.OK) path.Text = picker.FileName;
                }
            };
            panel.Controls.Add(browse);
            Attach(panel);
            var quick = new CheckBox { Text = "Skip this screen next time (hold Shift for settings)",
                                       AutoSize = true, Checked = resume };
            if (quickAllowed) panel.Controls.Add(quick);
            var play = new Button { Text = "Play", Width = 340, Height = 36 };
            play.Click += delegate {
                string value = path.Text.Trim().Trim('"');
                string ext = Path.GetExtension(value).ToLowerInvariant();
                if (File.Exists(value) && (ext == ".iso" || (ext == ".chd" && filter.Contains("*.chd"))))
                {
                    path.Text = value;
                    form.DialogResult = DialogResult.OK;
                }
                else MessageBox.Show(form, "Choose an existing disc image.", title);
            };
            panel.Controls.Add(play);
            form.AcceptButton = play;
            if (form.ShowDialog() != DialogResult.OK) return null;
            Accept();
            if (quickAllowed) RememberChoice(path.Text, quick.Checked);
            return path.Text;
        }
    }
}
