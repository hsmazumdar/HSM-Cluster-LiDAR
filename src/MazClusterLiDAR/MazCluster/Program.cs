using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace MagaCuster
{
    static class Program
    {
        [DllImport("kernel32.dll")]
        private static extern bool AttachConsole(int dwProcessId);
        private const int ATTACH_PARENT_PROCESS = -1;

        /// <summary>
        /// The main entry point for the application.
        /// </summary>
        [STAThread]
        static void Main(string[] args)
        {
            if (args.Length > 0)
            {
                // Headless / Command-line mode
                // Attach to the parent console (if any) so Console output is visible; output files are unaffected.
                try { AttachConsole(ATTACH_PARENT_PROCESS); } catch { }

                LidarCliOptions o = new LidarCliOptions();
                bool extended = false;

                for (int i = 0; i < args.Length; i++)
                {
                    if (args[i] == "--nodes" && i + 1 < args.Length)
                        int.TryParse(args[++i], out o.Nodes);
                    else if (args[i] == "--clusters" && i + 1 < args.Length)
                        int.TryParse(args[++i], out o.Clusters);
                    else if (args[i] == "--output" && i + 1 < args.Length)
                        o.OutputFile = args[++i];
                    else if (args[i] == "--logfile" && i + 1 < args.Length)
                        o.LogFile = args[++i];
                    else if (args[i] == "--init_mode" && i + 1 < args.Length)
                        o.InitMode = args[++i];
                    else if (args[i] == "--energy_log" && i + 1 < args.Length)
                        o.EnergyLog = args[++i];
                    else if (args[i] == "--input" && i + 1 < args.Length)
                    { o.InputFile = args[++i]; extended = true; }
                    else if (args[i] == "--refine_iters" && i + 1 < args.Length)
                    { int.TryParse(args[++i], out o.RefineIters); extended = true; }
                    else if (args[i] == "--out_labels" && i + 1 < args.Length)
                    { o.OutLabels = args[++i]; extended = true; }
                    else if (args[i] == "--out_heads" && i + 1 < args.Length)
                    { o.OutHeads = args[++i]; extended = true; }
                    else if (args[i] == "--summary_json" && i + 1 < args.Length)
                    { o.SummaryJson = args[++i]; extended = true; }
                    else if (args[i] == "--seed" && i + 1 < args.Length)
                    { int.TryParse(args[++i], out o.Seed); extended = true; }
                }

                try
                {
                    using (var app = new MazCluster())
                    {
                        if (extended)
                            app.RunHeadlessLidar(o);
                        else
                            app.RunHeadless(o.Nodes, o.Clusters, o.OutputFile, o.LogFile, o.InitMode, o.EnergyLog);
                    }
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine("ERROR: " + ex.Message);
                    Environment.ExitCode = 1;
                }
            }
            else
            {
                // GUI mode
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new MazCluster());
            }
        }
    }
}
