using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;

namespace MagaCuster
{
    //************************************************************
    /// <summary>
    /// Options for the benchmark / LiDAR command-line mode.
    /// </summary>
    public class LidarCliOptions
    {
        public int Nodes = 1000;
        public int Clusters = 10;
        public string OutputFile = "";
        public string LogFile = "";
        public string InitMode = "random";
        public string EnergyLog = "";
        public string InputFile = "";
        public int RefineIters = 50;
        public string OutLabels = "";
        public string OutHeads = "";
        public string SummaryJson = "";
        public int Seed = int.MinValue;   // optional fixed RNG seed for synthetic runs
    }
    //************************************************************

    public partial class MazCluster
    {
        //************************************************************
        /// <summary>
        /// Reads a binary 2D point file: little-endian int32 N, then float32[N] X, then float32[N] Y.
        /// </summary>
        public static void ReadBinaryPoints(string path, out float[] posX, out float[] posY)
        {
            using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            using (BinaryReader br = new BinaryReader(fs))
            {
                if (!BitConverter.IsLittleEndian)
                    throw new NotSupportedException("Only little-endian platforms are supported.");
                int n = br.ReadInt32();
                if (n <= 0)
                    throw new InvalidDataException("Input file reports N = " + n);
                long expected = 4L + 8L * n;
                if (fs.Length < expected)
                    throw new InvalidDataException("Input file too short: " + fs.Length + " bytes, expected " + expected);
                posX = ReadFloatBlock(br, n);
                posY = ReadFloatBlock(br, n);
            }
        }
        //************************************************************
        private static float[] ReadFloatBlock(BinaryReader br, int n)
        {
            float[] a = new float[n];
            const int chunk = 1 << 20; // floats per chunk
            byte[] buf = new byte[chunk * 4];
            int done = 0;
            while (done < n)
            {
                int take = Math.Min(chunk, n - done);
                int bytes = take * 4;
                int got = 0;
                while (got < bytes)
                {
                    int r = br.Read(buf, got, bytes - got);
                    if (r <= 0) throw new EndOfStreamException("Unexpected end of input file.");
                    got += r;
                }
                Buffer.BlockCopy(buf, 0, a, done * 4, bytes);
                done += take;
            }
            return a;
        }
        //************************************************************
        /// <summary>
        /// Writes int32 cluster IDs as raw little-endian binary.
        /// </summary>
        public static void WriteBinaryLabels(string path, int[] labels, int n)
        {
            using (FileStream fs = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
            {
                const int chunk = 1 << 20;
                byte[] buf = new byte[chunk * 4];
                int done = 0;
                while (done < n)
                {
                    int take = Math.Min(chunk, n - done);
                    Buffer.BlockCopy(labels, done * 4, buf, 0, take * 4);
                    fs.Write(buf, 0, take * 4);
                    done += take;
                }
            }
        }
        //************************************************************
        private static string JsonStr(string s)
        {
            if (s == null) return "null";
            return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";
        }
        //************************************************************
        private static string F(double v, string fmt)
        {
            return v.ToString(fmt, CultureInfo.InvariantCulture);
        }
        //************************************************************
        /// <summary>
        /// Headless run with optional binary input, refinement cap and binary/JSON outputs.
        /// Core Pass-2 seeding and Pass-3 refinement are the original methods, unchanged.
        /// </summary>
        public void RunHeadlessLidar(LidarCliOptions o)
        {
            Stopwatch swTotal = Stopwatch.StartNew();
            _refineIterLimit = Math.Max(0, o.RefineIters);

            float[] posX, posY;
            string inputDesc;
            // --seed fixes the RNG for every run, including --input (file) runs: Pass-2 initial
            // head picks and the random reference point of the first head then become reproducible.
            if (o.Seed != int.MinValue) _rnd = new Random(o.Seed);
            Stopwatch swLoad = Stopwatch.StartNew();
            if (!string.IsNullOrEmpty(o.InputFile))
            {
                ReadBinaryPoints(o.InputFile, out posX, out posY);
                inputDesc = o.InputFile;
                Console.WriteLine("Loaded " + posX.Length + " points from " + o.InputFile);
            }
            else
            {
                if (o.Seed != int.MinValue) _rnd = new Random(o.Seed);
                int numNodes = o.Nodes;
                posX = new float[numNodes];
                posY = new float[numNodes];
                for (int i = 0; i < numNodes; i++)
                {
                    posX[i] = (float)_rnd.NextDouble() * 1000;
                    posY[i] = (float)_rnd.NextDouble() * 1000;
                }
                inputDesc = "synthetic_uniform_0_1000";
                Console.WriteLine("Generated " + numNodes + " node positions.");
            }
            swLoad.Stop();

            int N = posX.Length;
            _totalNodes = N;
            SetNumClusters(o.Clusters);
            int C = Math.Max(2, Math.Min(o.Clusters, N));
            Console.WriteLine("Starting headless run: N=" + N + ", Clusters=" + C + ", refine_iters=" + _refineIterLimit + ", init_mode=" + o.InitMode);

            Stopwatch sw = Stopwatch.StartNew();
            ClusterOptimize(o.InitMode, o.EnergyLog, posX, posY);
            sw.Stop();
            _lastClusteringSeconds = (float)sw.Elapsed.TotalSeconds;
            Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "Pass 2 (seeding): {0:0.000} s; Pass 3 (refinement, {1} iters): {2:0.000} s",
                _lastPass2Seconds, _lastRefineItersRun, _lastPass3Seconds));

            _lastClusterStats = CalculateClusterStats(posX, posY);
            LogPerformance(o.LogFile, posX, posY);

            if (!string.IsNullOrEmpty(o.OutputFile))
                SaveClusteringResults(o.OutputFile, posX, posY);

            int[] labels = _nodeGrpno;
            int Cact = _clusterHeads.Count;

            // cluster sizes, SSE (sum of distances point->head, as in Pass 3 "Goodness"), SSE2
            long[] counts = new long[Cact];
            double sse = 0, sse2 = 0;
            int unassigned = 0;
            for (int i = 0; i < N; i++)
            {
                int g = labels[i];
                if (g < 0 || g >= Cact) { unassigned++; continue; }
                counts[g]++;
                int h = _clusterHeads[g];
                if (h >= 0)
                {
                    double dx = (double)posX[i] - posX[h];
                    double dy = (double)posY[i] - posY[h];
                    double d = Math.Sqrt(dx * dx + dy * dy);
                    sse += d;
                    sse2 += dx * dx + dy * dy;
                }
            }
            long cmin = long.MaxValue, cmax = long.MinValue, nonEmpty = 0;
            for (int g = 0; g < Cact; g++)
            {
                if (counts[g] < cmin) cmin = counts[g];
                if (counts[g] > cmax) cmax = counts[g];
                if (counts[g] > 0) nonEmpty++;
            }
            double mean = (double)N / Cact;
            double var = 0;
            for (int g = 0; g < Cact; g++) var += (counts[g] - mean) * (counts[g] - mean);
            double sd = Math.Sqrt(var / Cact);
            double cv = mean > 0 ? sd / mean : 0;

            if (!string.IsNullOrEmpty(o.OutLabels))
            {
                WriteBinaryLabels(o.OutLabels, labels, N);
                Console.WriteLine("Saved binary labels to " + o.OutLabels);
            }

            if (!string.IsNullOrEmpty(o.OutHeads))
            {
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("ClusterID,HeadNodeID,HeadX,HeadY,Count");
                for (int g = 0; g < Cact; g++)
                {
                    int h = _clusterHeads[g];
                    if (h >= 0)
                        sb.AppendLine(g + "," + h + "," + F(posX[h], "R") + "," + F(posY[h], "R") + "," + counts[g]);
                    else
                        sb.AppendLine(g + ",-1,,," + counts[g]);
                }
                File.WriteAllText(o.OutHeads, sb.ToString());
                Console.WriteLine("Saved heads to " + o.OutHeads);
            }

            swTotal.Stop();
            long peak = Process.GetCurrentProcess().PeakWorkingSet64;

            StringBuilder js = new StringBuilder();
            js.AppendLine("{");
            js.AppendLine("  \"input\": " + JsonStr(inputDesc) + ",");
            js.AppendLine("  \"N\": " + N + ",");
            js.AppendLine("  \"clusters_requested\": " + o.Clusters + ",");
            js.AppendLine("  \"clusters\": " + Cact + ",");
            js.AppendLine("  \"non_empty_clusters\": " + nonEmpty + ",");
            js.AppendLine("  \"unassigned_points\": " + unassigned + ",");
            js.AppendLine("  \"init_mode\": " + JsonStr(o.InitMode) + ",");
            js.AppendLine("  \"refine_iters_limit\": " + _refineIterLimit + ",");
            js.AppendLine("  \"refine_iters_run\": " + _lastRefineItersRun + ",");
            js.AppendLine("  \"load_s\": " + F(swLoad.Elapsed.TotalSeconds, "0.000") + ",");
            js.AppendLine("  \"pass2_seeding_s\": " + F(_lastPass2Seconds, "0.000") + ",");
            js.AppendLine("  \"pass3_refinement_s\": " + F(_lastPass3Seconds, "0.000") + ",");
            js.AppendLine("  \"clustering_s\": " + F(_lastPass2Seconds + _lastPass3Seconds, "0.000") + ",");
            js.AppendLine("  \"total_s\": " + F(swTotal.Elapsed.TotalSeconds, "0.000") + ",");
            js.AppendLine("  \"size_min\": " + cmin + ",");
            js.AppendLine("  \"size_max\": " + cmax + ",");
            js.AppendLine("  \"size_mean\": " + F(mean, "0.###") + ",");
            js.AppendLine("  \"size_cv\": " + F(cv, "0.#####") + ",");
            js.AppendLine("  \"size_max_over_mean\": " + F(cmax / mean, "0.#####") + ",");
            js.AppendLine("  \"size_min_over_mean\": " + F(cmin / mean, "0.#####") + ",");
            js.AppendLine("  \"sse_sum_dist_to_head\": " + F(sse, "0.###") + ",");
            js.AppendLine("  \"sse2_sum_sq_dist_to_head\": " + F(sse2, "0.###") + ",");
            js.AppendLine("  \"avg_radius\": " + (_lastClusterStats != null ? F(_lastClusterStats.AvgRadius, "0.####") : "null") + ",");
            js.AppendLine("  \"max_radius\": " + (_lastClusterStats != null ? F(_lastClusterStats.OverallMaxRadius, "0.####") : "null") + ",");
            js.AppendLine("  \"peak_working_set_bytes\": " + peak + ",");
            js.AppendLine("  \"peak_working_set_mb\": " + F(peak / 1048576.0, "0.#") + ",");
            js.AppendLine("  \"threads_logical\": " + Environment.ProcessorCount + ",");
            js.AppendLine("  \"is_64bit_process\": " + (Environment.Is64BitProcess ? "true" : "false"));
            js.AppendLine("}");
            string json = js.ToString();
            if (!string.IsNullOrEmpty(o.SummaryJson))
            {
                File.WriteAllText(o.SummaryJson, json);
                Console.WriteLine("Saved summary to " + o.SummaryJson);
            }
            Console.WriteLine("SUMMARY_JSON " + json.Replace("\r\n", " ").Replace("\n", " "));
            Console.WriteLine("Headless run finished.");
        }
        //************************************************************
    }
}
