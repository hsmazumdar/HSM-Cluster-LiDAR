using System;
using System.Collections.Generic;
using System.Threading;

namespace MagaCuster
{
    //************************************************************
    /// <summary>One entry in the sparse row: neighbor node id and distance.</summary>
    public struct NeighborEntry
    {
        public int NodeId;
        public float Distance;
        public NeighborEntry(int nodeId, float distance)
        {
            NodeId = nodeId;
            Distance = distance;
        }
    }
    //************************************************************
    /// <summary>O(N,K) sparse distance matrix: X/Y sort and top-K candidates per node. Row index = node Id (matches Python).</summary>
    public class SparseDistanceMatrix
    {
        private readonly List<NeighborEntry>[] _rows;
        public int N { get; private set; }
        public int K { get; private set; }
        //************************************************************
        public SparseDistanceMatrix(int n, int k)
        {
            N = n;
            K = k;
            _rows = new List<NeighborEntry>[n];
            for (int i = 0; i < n; i++)
                _rows[i] = new List<NeighborEntry>();
        }
        //************************************************************
        /// <summary>Get the list of up to K nearest neighbors for node with given node Id (0..N-1).</summary>
        public List<NeighborEntry> GetRow(int nodeId)
        {
            if (nodeId < 0 || nodeId >= N)
                return new List<NeighborEntry>();
            return _rows[nodeId];
        }
        //************************************************************
        /// <summary>Cap neighbors per node so storage stays O(N*K_max). Clustering uses on-demand Dist(), not this matrix.</summary>
        private const int MaxNeighborsPerNode = 500;
        //************************************************************
        /// <summary>
        /// Build sparse matrix from nodes using Python algo: points indexed by node Id, K = window size, k_common = neighbors kept.
        /// </summary>
        public static SparseDistanceMatrix Build(List<Node> nodes, int numClusters)
        {
            int n = nodes == null ? 0 : nodes.Count;
            if (n < 2)
                return null;
            int clusters = Math.Max(1, numClusters);
            int kCommon = (n / clusters) + 1;
            kCommon = Math.Max(2, kCommon);
            kCommon = Math.Min(kCommon, n - 1);
            kCommon = Math.Min(kCommon, MaxNeighborsPerNode);

            int K = Math.Min(100, n - 1);
            K = Math.Max(K, kCommon);
            K = Math.Min(K, MaxNeighborsPerNode);
            int halfK = K / 2;

            SparseDistanceMatrix mat = new SparseDistanceMatrix(n, kCommon);

            float[] x = new float[n];
            float[] y = new float[n];
            foreach (Node node in nodes)
            {
                int id = node.Id;
                if (id >= 0 && id < n)
                {
                    x[id] = node.X;
                    y[id] = node.Y;
                }
            }

            int[] xOrder = Argsort(x);
            int[] yOrder = Argsort(y);

            int[] xRank = new int[n];
            int[] yRank = new int[n];
            for (int i = 0; i < n; i++)
            {
                xRank[xOrder[i]] = i;
                yRank[yOrder[i]] = i;
            }

            int maxThreads = Math.Max(1, Environment.ProcessorCount - 1);
            int chunkSize = Math.Max(1, (n + maxThreads - 1) / maxThreads);
            int numChunks = Math.Min(maxThreads, n);
            using (ManualResetEvent done = new ManualResetEvent(false))
            {
                int pending = numChunks;
                for (int c = 0; c < numChunks; c++)
                {
                    int start = c * chunkSize;
                    int end = (c == numChunks - 1) ? n : Math.Min(n, start + chunkSize);
                    ThreadPool.QueueUserWorkItem(delegate
                    {
                        try
                        {
                            for (int i = start; i < end; i++)
                                BuildRow(mat, i, n, halfK, kCommon, xOrder, yOrder, xRank, yRank, x, y);
                        }
                        finally
                        {
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        }
                    });
                }
                done.WaitOne();
            }

            return mat;
        }
        //************************************************************
        private static void BuildRow(SparseDistanceMatrix mat, int i, int n, int halfK, int kCommon,
            int[] xOrder, int[] yOrder, int[] xRank, int[] yRank, float[] x, float[] y)
        {
            int rx = xRank[i];
            int ry = yRank[i];
            int xStart = Math.Max(0, rx - halfK);
            int xEnd = Math.Min(n, rx + halfK + 1);
            int yStart = Math.Max(0, ry - halfK);
            int yEnd = Math.Min(n, ry + halfK + 1);

            Dictionary<int, bool> xSet = new Dictionary<int, bool>();
            for (int t = xStart; t < xEnd; t++)
                xSet[xOrder[t]] = true;
            Dictionary<int, bool> ySet = new Dictionary<int, bool>();
            for (int t = yStart; t < yEnd; t++)
                ySet[yOrder[t]] = true;

            List<int> common = new List<int>();
            foreach (int j in xSet.Keys)
            {
                if (j != i && ySet.ContainsKey(j))
                    common.Add(j);
            }

            if (common.Count < kCommon)
            {
                List<int> union = new List<int>();
                foreach (int j in xSet.Keys)
                    if (j != i) union.Add(j);
                foreach (int j in ySet.Keys)
                    if (j != i && !xSet.ContainsKey(j)) union.Add(j);
                if (union.Count > 0)
                {
                    SortIndicesByDistance(union, i, x, y);
                    int take = Math.Min(kCommon, union.Count);
                    common.Clear();
                    for (int t = 0; t < take; t++)
                        common.Add(union[t]);
                }
            }
            else
            {
                SortIndicesByDistance(common, i, x, y);
                int take = Math.Min(kCommon, common.Count);
                if (take < common.Count)
                {
                    List<int> trimmed = new List<int>(take);
                    for (int t = 0; t < take; t++)
                        trimmed.Add(common[t]);
                    common = trimmed;
                }
            }

            List<NeighborEntry> row = mat._rows[i];
            row.Clear();
            float xi = x[i], yi = y[i];
            foreach (int j in common)
            {
                float dx = x[j] - xi;
                float dy = y[j] - yi;
                float d = (float)Math.Sqrt(dx * dx + dy * dy);
                row.Add(new NeighborEntry(j, d));
            }
        }
        //************************************************************
        private static int[] Argsort(float[] a)
        {
            int n = a.Length;
            int[] idx = new int[n];
            for (int i = 0; i < n; i++)
                idx[i] = i;
            Array.Sort(idx, delegate (int i, int j) { return a[i].CompareTo(a[j]); });
            return idx;
        }
        //************************************************************
        private static void SortIndicesByDistance(List<int> indices, int i, float[] x, float[] y)
        {
            float xi = x[i], yi = y[i];
            indices.Sort(delegate (int a, int b)
            {
                float da = (x[a] - xi) * (x[a] - xi) + (y[a] - yi) * (y[a] - yi);
                float db = (x[b] - xi) * (x[b] - xi) + (y[b] - yi) * (y[b] - yi);
                return da.CompareTo(db);
            });
        }
        //************************************************************
    }
}
