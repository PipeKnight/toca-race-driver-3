using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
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
    internal const string Version = "1.0.18";
    private const string SupportPrefix = "support/";

    private const string Usage =
        "Double-click the EXE to choose or reopen a PS2 disc image.\nUsage: TocaRecomp-Windows-x64.exe --disc PATH [--data-dir PATH] [--setup-dir PATH]\n" +
        "                     [--windowed | --fullscreen] [--direct | --setup-only] [--road-america PATH]\n" +
        "                     [--dtm-mod PATH] [--no-save] [--frame-limit COUNT]\n\n" +
        "Run TOCA Race Driver 3 for Windows 11 x64 using your retail PS2 disc.\n" +
        "--disc PATH          ISO, DVD CHD, or folder containing the extracted disc files.\n" +
        "--data-dir PATH      Saves, settings, caches, and runtime logs. Defaults to the launcher folder.\n" +
        "--setup-dir PATH     Portable toolchain and build files. Defaults to setup under the data folder.\n" +
        "--road-america PATH  Enable a locally built circuit pack and use its separate memory card.\n" +
        "--dtm-mod PATH       Load local DTM car overlays and use a separate memory card.\n" +
        "--windowed          Open a window (default).\n" +
        "--fullscreen        Open fullscreen.\n" +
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
        "--frame-limit COUNT Stop after this many guest frames (0 means no limit).\n" +
        "--help              Show this help message.\n" +
        "--version           Show the launcher version.";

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
        bool widescreen = false, wideCamera = false;
        bool direct = false;
        bool setupOnly = false;
        bool inspectDisc = false;
        bool noSave = false;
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
                case "--wide-camera": wideCamera = true; break;
                case "--widescreen": widescreen = true; break;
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
                case "--frame-limit":
                    if (++index == args.Length || !uint.TryParse(args[index], NumberStyles.None,
                        CultureInfo.InvariantCulture, out frameLimit))
                        throw new ArgumentException("--frame-limit requires a nonnegative integer.");
                    break;
                default: throw new ArgumentException("Unknown option " + args[index] + ". Run --help for usage.");
            }
        }

        string remembered = Path.Combine(data, "disc-path.txt");
        bool standalone = Environment.GetEnvironmentVariable("RECOMPLAUNCHER") != "1";
        if (args.Length == 0 && standalone)
        {
            if (File.Exists(remembered)) disc = File.ReadAllText(remembered).Trim();
            if (string.IsNullOrEmpty(disc) || !Path.IsPathRooted(disc) || !File.Exists(disc))
            {
                if (!Environment.UserInteractive || Console.IsInputRedirected)
                    throw new ArgumentException("Provide your disc path with --disc.");
                using (var picker = new OpenFileDialog {
                    Title = "Choose your TOCA Race Driver 3 PS2 disc image",
                    Filter = "DVD images (*.iso;*.chd)|*.iso;*.chd",
                    CheckFileExists = true,
                    RestoreDirectory = true
                })
                {
                    if (picker.ShowDialog() != DialogResult.OK) return 0;
                    disc = picker.FileName;
                }
            }
        }
        if (disc == null) throw new ArgumentException("Provide your disc path with --disc.");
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
        if (!File.Exists(python))
        {
            if (direct) throw new IOException("Run --prepare before using --direct.");
            InstallPython(setup, setupOnly);
        }
        string support = PrepareSupport(data, direct);
        var command = new List<string> { "-B", "-I", "-X", "utf8", Path.Combine(support, "Run-PreparedWindows.py") };
        command.AddRange(new[] { "-Disc", disc, "-DataDirectory", data, "-SetupDirectory", setup });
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

        var startInfo = new ProcessStartInfo(python, string.Join(" ", command.ConvertAll(Quote))) { UseShellExecute = false };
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
            helper.WaitForExit();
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
            if (File.Exists(Path.Combine(target, "python.exe"))) return;
            if (reportProgress) Console.WriteLine("progress 0.02 Installing the embedded Python runtime");
            string staging = Path.Combine(tools, ".python-" + Guid.NewGuid().ToString("N"));
            string backup = staging + ".previous";
            try
            {
                using (Stream resource = typeof(TocaRecomp).Assembly.GetManifestResourceStream("bootstrap/python.zip"))
                using (var archive = new ZipArchive(resource, ZipArchiveMode.Read))
                    archive.ExtractToDirectory(staging);
                if (!File.Exists(Path.Combine(staging, "python.exe"))) throw new IOException("The embedded Python runtime is incomplete.");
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
        string temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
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
