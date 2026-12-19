// =============================================================================
// Objective:    Windows Forms app for large-scale 2D point clustering in O(N)
//             time. Uses an O(N,K) sparse distance structure (X/Y sort + top-K
//             neighbors per node), O(N) position arrays, and on-demand distance
//             computation—no full N×N matrix. Pass-2 seeds cluster heads and
//             assigns nodes; Pass-3 refines by reassigning to nearest head and
//             recomputing heads. Parallelized with ThreadPool for scalability.
//
// Author:     Himanshu S. Mazumdar
// Date:       2026-02-16
// Version:    2.0
// =============================================================================

using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Data;
using System.Diagnostics;
using System.Drawing;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace MagaCuster
{
    //************************************************************
    public partial class MazCluster : Form
    {
        // ---- Grid/Canvas (mirror Python grid_node_visualizer) ----
        private const int GridRows = 3;
        private const int GridCols = 3;
        private const int CanvasPadding = 6;

        private int _canvasWidth = 800;
        private int _canvasHeight = 600;
        private int _nodeSize = 30;
        private int _totalNodes = 100;
        private int _numClusters = 10;

        // ---- LiDAR/benchmark CLI controls (defaults keep original behaviour) ----
        private int _refineIterLimit = 50;      // Pass-3 iteration cap; 0 = seeding only
        private int _lastRefineItersRun = 0;    // Pass-3 iterations actually executed
        private double _lastPass2Seconds = -1;  // seeding time
        private double _lastPass3Seconds = -1;  // refinement time

        private Bitmap _nodesBitmap; 
        private Bitmap _clustersBitmap; 
        private Bitmap _clustersBitmapWithSize; 
        private bool _isShowingClusters = false; 

        /// <summary>Nodes list; populated by GenerateNodes().</summary>
        private List<Node> _nodes = new List<Node>();

        /// <summary>O(N,K) sparse distance matrix; built on Nodes/Regenerate. K > N/clusters.</summary>
        private SparseDistanceMatrix _sparseDmat;

        /// <summary>Selected node id on mouse down; -1 if none. K neighbours shown in red.</summary>
        private int _selectedNodeId = -1;
        private List<int> _selectedNeighborIds = new List<int>();

        /// <summary>After Cluster: node id -> group index (0..grpmx-1). Null if not clustered.</summary>
        private int[] _nodeGrpno;
        /// <summary>After Cluster: cluster_heads[g] = node id of head for group g.</summary>
        private List<int> _clusterHeads;
        private string _clusterStatus = "";

        /// <summary>Last DM build time (seconds); -1 if not yet built. Used for timing label.</summary>
        private float _lastDmSeconds = -1;
        /// <summary>Last clustering time (seconds); -1 if not yet run. Used for timing label.</summary>
        private float _lastClusteringSeconds = -1;

        private ClusterStats _lastClusterStats;

        private Random _rnd = new Random();

        //************************************************************
        public MazCluster()
        {
            InitializeComponent();
        }
        //************************************************************
        /// <summary>After clustering, computes statistics like avg/max radius and violation rate.</summary>
        private ClusterStats CalculateClusterStats()
        {
            if (_nodeGrpno == null || _clusterHeads == null || _nodes == null)
                return null;

            int N = _nodes.Count;
            float[] posX = new float[N];
            float[] posY = new float[N];
            foreach (var node in _nodes)
            {
                posX[node.Id] = node.X;
                posY[node.Id] = node.Y;
            }

            return CalculateClusterStats(posX, posY);
        }
        //************************************************************
        private ClusterStats CalculateClusterStats(float[] posX, float[] posY)
        {
            if (_nodeGrpno == null || _clusterHeads == null)
                return null;

            int N = posX.Length;
            int grpmx = _clusterHeads.Count;
            var stats = new ClusterStats(grpmx);

            // Calculate average and max radius for each cluster
            for (int g = 0; g < grpmx; g++)
            {
                int headId = _clusterHeads[g];
                if (headId < 0) continue;
                float maxR2 = 0;
                for (int i = 0; i < N; i++)
                {
                    if (_nodeGrpno[i] == g)
                    {
                        float d2 = Dist(headId, i, posX, posY);
                        if (d2 > maxR2)
                            maxR2 = d2;
                    }
                }
                stats.MaxRadius[g] = (float)Math.Sqrt(maxR2);
            }

            // Calculate overall stats
            float totalRadius = 0;
            for (int g = 0; g < grpmx; g++)
            {
                totalRadius += stats.MaxRadius[g];
                if (stats.MaxRadius[g] > stats.OverallMaxRadius)
                    stats.OverallMaxRadius = stats.MaxRadius[g];
            }
            stats.AvgRadius = (grpmx > 0) ? totalRadius / grpmx : 0;

            // Violation rate: assume violation if radius > 1.2 * avg
            float violationThreshold = 1.2f * stats.AvgRadius;
            int violations = 0;
            if (grpmx > 0)
            {
                for (int g = 0; g < grpmx; g++)
                {
                    if (stats.MaxRadius[g] > violationThreshold)
                        violations++;
                }
                stats.ViolationRate = (float)violations / grpmx;
            }

            return stats;
        }
        //************************************************************
        /// <summary>
        /// Populate _nodes: grid layout like Python generate_nodes().
        /// Uses current pbxCanvas size; distributes nodes evenly across cells, then shuffles.
        /// </summary>
        private void GenerateNodes()
        {
            SyncParamsFromUI();
            _nodes.Clear();
            _selectedNodeId = -1;
            _selectedNeighborIds.Clear();
            _nodeGrpno = null;
            _clusterHeads = null;
            _clusterStatus = "";

            int totalCells = GridRows * GridCols;
            float cellWidth = (_canvasWidth - 2.0f * CanvasPadding) / GridCols;
            float cellHeight = (_canvasHeight - 2.0f * CanvasPadding) / GridRows;

            int nodesPerCell = _totalNodes / totalCells;
            int extraNodes = _totalNodes % totalCells;

            int nodeCount = 0;
            for (int row = 0; row < GridRows; row++)
            {
                for (int col = 0; col < GridCols; col++)
                {
                    float cellX = CanvasPadding + col * cellWidth;
                    float cellY = CanvasPadding + row * cellHeight;

                    int cellNodes = nodesPerCell + (nodeCount < extraNodes ? 1 : 0);

                    float r = _nodeSize / 2.0f;
                    float xLo = Math.Max(cellX, CanvasPadding + r);
                    float xHi = Math.Min(cellX + cellWidth, _canvasWidth - CanvasPadding - r);
                    float yLo = Math.Max(cellY, CanvasPadding + r);
                    float yHi = Math.Min(cellY + cellHeight, _canvasHeight - CanvasPadding - r);

                    for (int i = 0; i < cellNodes; i++)
                    {
                        float x;
                        float y;
                        if (xLo < xHi && yLo < yHi)
                        {
                            x = xLo + (float)_rnd.NextDouble() * (xHi - xLo);
                            y = yLo + (float)_rnd.NextDouble() * (yHi - yLo);
                        }
                        else
                        {
                            x = cellX + cellWidth / 2.0f;
                            y = cellY + cellHeight / 2.0f;
                        }

                        _nodes.Add(new Node(_nodes.Count, x, y, row, col));
                    }
                    nodeCount += cellNodes;
                }
            }

            ShuffleNodes();
        }
        //************************************************************
        /// <summary>Fisher-Yates shuffle so node order is random (like Python random.shuffle).</summary>
        private void ShuffleNodes()
        {
            for (int i = _nodes.Count - 1; i > 0; i--)
            {
                int j = _rnd.Next(i + 1);
                Node tmp = _nodes[i];
                _nodes[i] = _nodes[j];
                _nodes[j] = tmp;
            }
        }

        //************************************************************
        private void btnExit_Click(object sender, EventArgs e)
        {
            this.Close();
        }
        //************************************************************
        private void MazCluster_Resize(object sender, EventArgs e)
        {
            if (!IsHandleCreated)
                return;
            BeginInvoke(new MethodInvoker(RefreshCanvasAfterResize));
        }

        //************************************************************
        private void MazCluster_Shown(object sender, EventArgs e)
        {
            GenerateNodes();
            try
            {
                Cursor = Cursors.WaitCursor;
                Stopwatch sw = Stopwatch.StartNew();
                BuildSparseDistanceMatrix();
                sw.Stop();
                _lastDmSeconds = (float)sw.Elapsed.TotalSeconds;
            }
            finally
            {
                Cursor = Cursors.Default;
            }
            _lastClusteringSeconds = -1;
            UpdateTimingLabel();
            DrawNodes(chkbxShowSize.Checked);
            _nodesBitmap = (Bitmap)pbxCanvas.Image.Clone();
            _clustersBitmap = null;
            _isShowingClusters = false;
        }
        //************************************************************
        /// <summary>Draw grid and all nodes on pbxCanvas (like Python draw_nodes).</summary>
        private void DrawNodes(bool showNodeSize)
        {
            if (pbxCanvas == null || _canvasWidth <= 0 || _canvasHeight <= 0)
                return;

            Bitmap bmp = new Bitmap(_canvasWidth, _canvasHeight);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                g.Clear(Color.White);
                DrawGrid(g, _canvasWidth, _canvasHeight);

                float r = _nodeSize / 2f;
                Color[] cellColors = new Color[] {
                    Color.FromArgb(255, 107, 107),   // #FF6B6B
                    Color.FromArgb(78, 205, 196),    // #4ECDC4
                    Color.FromArgb(69, 183, 209),    // #45B7D1
                    Color.FromArgb(150, 206, 180),   // #96CEB4
                    Color.FromArgb(255, 238, 173),   // #FFEEAD
                };
                Color[] clusterColors = new Color[] {
                    Color.FromArgb(230, 57, 70), Color.FromArgb(69, 123, 157), Color.FromArgb(42, 157, 143),
                    Color.FromArgb(233, 196, 106), Color.FromArgb(244, 162, 97), Color.FromArgb(155, 93, 229),
                    Color.FromArgb(0, 187, 249), Color.FromArgb(0, 245, 212), Color.FromArgb(254, 228, 64), Color.FromArgb(241, 91, 181),
                };
                Color headColor = Color.FromArgb(29, 53, 87);

                if (_nodeGrpno != null && _clusterHeads != null)
                {
                    var nodeById = new Dictionary<int, Node>(_nodes.Count);
                    foreach (Node n in _nodes)
                        nodeById[n.Id] = n;
                    using (Pen linkPen = new Pen(Color.Gray, 1f))
                    {
                        foreach (Node node in _nodes)
                        {
                            if (!IsNodeVisible(node))
                                continue;
                            int grp = node.Id < _nodeGrpno.Length ? _nodeGrpno[node.Id] : -1;
                            if (grp < 0 || grp >= _clusterHeads.Count)
                                continue;
                            int headId = _clusterHeads[grp];
                            if (headId < 0 || node.Id == headId)
                                continue;
                            Node headNode;
                            if (!nodeById.TryGetValue(headId, out headNode))
                                continue;
                            if (IsNodeVisible(headNode))
                                g.DrawLine(linkPen, node.X, node.Y, headNode.X, headNode.Y);
                        }
                    }
                }

                foreach (Node node in _nodes)
                {
                    if (!IsNodeVisible(node))
                        continue;
                    Color fillColor;
                    if (_nodeGrpno != null && node.Id < _nodeGrpno.Length)
                    {
                        int grp = _nodeGrpno[node.Id];
                        if (grp >= 0 && _clusterHeads != null && grp < _clusterHeads.Count && _clusterHeads[grp] == node.Id)
                            fillColor = headColor;
                        else if (grp >= 0)
                            fillColor = clusterColors[grp % clusterColors.Length];
                        else
                            fillColor = cellColors[(node.Row * GridCols + node.Col) % cellColors.Length];
                    }
                    else
                        fillColor = cellColors[(node.Row * GridCols + node.Col) % cellColors.Length];
                    using (SolidBrush brush = new SolidBrush(fillColor))
                    using (Pen pen = new Pen(Color.Black, 1f))
                    {
                        float x = node.X - r;
                        float y = node.Y - r;
                        g.FillEllipse(brush, x, y, _nodeSize, _nodeSize);
                        g.DrawEllipse(pen, x, y, _nodeSize, _nodeSize);
                    }
                    if (showNodeSize && _nodeSize >= 20)
                    {
                        using (SolidBrush textBrush = new SolidBrush(Color.White))
                        using (StringFormat sf = new StringFormat())
                        {
                            sf.Alignment = StringAlignment.Center;
                            sf.LineAlignment = StringAlignment.Center;
                            int fontSize = Math.Max(8, _nodeSize / 3);
                            using (Font font = new Font("Arial", fontSize))
                                g.DrawString(node.Id.ToString(), font, textBrush, node.X, node.Y, sf);
                        }
                    }
                }

                DrawSelection(g, r);

                if (showNodeSize && _nodeGrpno != null && _clusterHeads != null)
                {
                    int[] clusterPopulations = new int[_clusterHeads.Count];
                    foreach (int grp in _nodeGrpno)
                    {
                        if (grp >= 0 && grp < clusterPopulations.Length)
                            clusterPopulations[grp]++;
                    }

                    using (SolidBrush textBrush = new SolidBrush(Color.Black))
                    using (SolidBrush backgroundBrush = new SolidBrush(Color.White))
                    using (Font font = new Font("Arial", 12, FontStyle.Bold))
                    {
                        for (int i = 0; i < _clusterHeads.Count; i++)
                        {
                            int headId = _clusterHeads[i];
                            Node headNode = _nodes.Find(n => n.Id == headId);
                            if (headNode != null)
                            {
                                string text = clusterPopulations[i].ToString();
                                float x = headNode.X + _nodeSize / 2f;
                                float y = headNode.Y - _nodeSize / 2f;
                                SizeF size = g.MeasureString(text, font);
                                g.FillRectangle(backgroundBrush, x, y, size.Width, size.Height);
                                g.DrawString(text, font, textBrush, x, y);
                            }
                        }
                    }
                }
            }
            pbxCanvas.Image = bmp;
        }
        //************************************************************
        private void DrawGrid(Graphics g, int w, int h)
        {
            using (Pen pen = new Pen(Color.LightGray, 1f))
            {
                for (int col = 0; col <= GridCols; col++)
                {
                    float x = CanvasPadding + col * (float)(w - 2 * CanvasPadding) / GridCols;
                    g.DrawLine(pen, x, CanvasPadding, x, h - CanvasPadding);
                }
                for (int row = 0; row <= GridRows; row++)
                {
                    float y = CanvasPadding + row * (float)(h - 2 * CanvasPadding) / GridRows;
                    g.DrawLine(pen, CanvasPadding, y, w - CanvasPadding, y);
                }
            }
            using (SolidBrush brush = new SolidBrush(Color.LightBlue))
            using (Font font = new Font("Arial", 8f))
            {
                for (int row = 0; row < GridRows; row++)
                {
                    for (int col = 0; col < GridCols; col++)
                    {
                        float x = CanvasPadding + col * (float)(w - 2 * CanvasPadding) / GridCols + 10f;
                        float y = CanvasPadding + row * (float)(h - 2 * CanvasPadding) / GridRows + 15f;
                        g.DrawString(string.Format("({0},{1})", row, col), font, brush, x, y);
                    }
                }
            }
        }
        //************************************************************
        private bool IsNodeVisible(Node node)
        {
            float r = _nodeSize / 2f;
            return r <= node.X && node.X <= _canvasWidth - r
                && r <= node.Y && node.Y <= _canvasHeight - r;
        }
        //************************************************************
        /// <summary>Return index in _nodes of the node whose center is nearest to (canvasX, canvasY). -1 if none.</summary>
        private int FindNearestNodeIndex(int canvasX, int canvasY)
        {
            if (_nodes == null || _nodes.Count == 0)
                return -1;
            int best = -1;
            float bestD2 = float.MaxValue;
            for (int i = 0; i < _nodes.Count; i++)
            {
                Node n = _nodes[i];
                float dx = n.X - canvasX;
                float dy = n.Y - canvasY;
                float d2 = dx * dx + dy * dy;
                if (d2 < bestD2)
                {
                    bestD2 = d2;
                    best = i;
                }
            }
            return best;
        }
        //************************************************************
        /// <summary>K used for neighbour highlight (red circles). Match Python DM_K for display.</summary>
        private const int DisplayK = 100;

        /// <summary>Get K nearest neighbour node ids from sparse matrix (for algo). Row indexed by node Id.</summary>
        private List<int> GetKNeighborIds(int nodeId)
        {
            List<int> ids = new List<int>();
            if (_sparseDmat == null || nodeId < 0 || nodeId >= _sparseDmat.N)
                return ids;
            foreach (NeighborEntry e in _sparseDmat.GetRow(nodeId))
                ids.Add(e.NodeId);
            return ids;
        }
        //************************************************************
        /// <summary>Brute-force K nearest by Euclidean distance for display (circular neighbours like Python _get_k_nearest_ids).</summary>
        private List<int> GetKNeighborIdsForDisplay(int nodeId)
        {
            List<int> ids = new List<int>();
            if (_nodes == null || _nodes.Count < 2)
                return ids;
            Node sel = null;
            foreach (Node n in _nodes)
            {
                if (n.Id == nodeId) { sel = n; break; }
            }
            if (sel == null)
                return ids;
            int k = Math.Min(DisplayK, _nodes.Count - 1);
            if (k <= 0)
                return ids;

            List<KeyValuePair<float, int>> distId = new List<KeyValuePair<float, int>>();
            float sx = sel.X, sy = sel.Y;
            foreach (Node n in _nodes)
            {
                if (n.Id == nodeId)
                    continue;
                float dx = n.X - sx;
                float dy = n.Y - sy;
                float d2 = dx * dx + dy * dy;
                distId.Add(new KeyValuePair<float, int>(d2, n.Id));
            }
            distId.Sort(delegate (KeyValuePair<float, int> a, KeyValuePair<float, int> b) { return a.Key.CompareTo(b.Key); });
            for (int i = 0; i < k && i < distId.Count; i++)
                ids.Add(distId[i].Value);
            return ids;
        }
        //************************************************************
        /// <summary>Draw selection: blue ring + label on selected node, red rings on K neighbours (Python _draw_selection).</summary>
        private void DrawSelection(Graphics g, float r)
        {
            if (_selectedNodeId < 0)
                return;
            Node sel = null;
            int selIndex = -1;
            for (int i = 0; i < _nodes.Count; i++)
            {
                if (_nodes[i].Id == _selectedNodeId)
                {
                    sel = _nodes[i];
                    selIndex = i;
                    break;
                }
            }
            if (sel == null || !IsNodeVisible(sel))
                return;

            float x = sel.X, y = sel.Y;
            using (Pen bluePen = new Pen(Color.DarkBlue, 3f))
            {
                g.DrawEllipse(bluePen, x - r - 3f, y - r - 3f, _nodeSize + 6f, _nodeSize + 6f);
            }
            int fontSz = Math.Max(10, (int)(_nodeSize * 0.6f));
            float labelY = y - r - fontSz;
            using (SolidBrush brush = new SolidBrush(Color.DarkBlue))
            using (Font font = new Font("Arial", fontSz, FontStyle.Bold))
            using (StringFormat sf = new StringFormat())
            {
                sf.Alignment = StringAlignment.Center;
                sf.LineAlignment = StringAlignment.Center;
                g.DrawString(string.Format("Node {0}", _selectedNodeId), font, brush, new PointF(x, labelY), sf);
            }

            foreach (int nid in _selectedNeighborIds)
            {
                Node n = null;
                for (int i = 0; i < _nodes.Count; i++)
                {
                    if (_nodes[i].Id == nid) { n = _nodes[i]; break; }
                }
                if (n == null || !IsNodeVisible(n))
                    continue;
                float nx = n.X, ny = n.Y;
                using (Pen redPen = new Pen(Color.Red, 2f))
                    g.DrawEllipse(redPen, nx - r - 2f, ny - r - 2f, _nodeSize + 4f, _nodeSize + 4f);
            }
        }
        //************************************************************
        /// <summary>Read canvas size from pbxCanvas and node params from text boxes.</summary>
        private void SyncParamsFromUI()
        {
            if (pbxCanvas != null && pbxCanvas.ClientSize.Width > 0 && pbxCanvas.ClientSize.Height > 0)
            {
                _canvasWidth = pbxCanvas.ClientSize.Width;
                _canvasHeight = pbxCanvas.ClientSize.Height;
            }
            int n;
            if (txbxNodes != null && int.TryParse(txbxNodes.Text, out n) && n > 0)
                _totalNodes = n;

            if (txbxClusters != null && int.TryParse(txbxClusters.Text, out n) && n > 0)
                _numClusters = n;

            if (txbxNodeSize != null && int.TryParse(txbxNodeSize.Text, out n) && n > 0)
                _nodeSize = n;
        }
        //************************************************************
        /// <summary>Parse cluster count from UI; default 10.</summary>
        private int GetNumClusters()
        {
            int n;
            if (txbxClusters != null && int.TryParse(txbxClusters.Text, out n) && n >= 1)
                return Math.Min(1000, n);
            return 10;
        }
        //************************************************************
        /// <summary>Build O(N,K) sparse distance matrix with K > N/clusters. Call after GenerateNodes().</summary>
        private void BuildSparseDistanceMatrix()
        {
            _sparseDmat = null;
            if (_nodes == null || _nodes.Count < 2)
                return;

            // K must be > N/Clusters for all nodes to be connected.
            // Add a margin for safety.
            int numClusters = GetNumClusters();
            int k = (_nodes.Count / numClusters) + (int)(numClusters * 0.2) + 5;
            k = Math.Min(k, _nodes.Count - 1);

            _sparseDmat = SparseDistanceMatrix.Build(_nodes, k);
        }
        //************************************************************
        /// <summary>Update timing label: DM line and Clustering line below it.</summary>
        private void UpdateTimingLabel()
        {
            if (lblTiming == null) return;
            string dmLine = _lastDmSeconds >= 0
                ? string.Format("DM: {0:0.00} s  \nK: {1}", _lastDmSeconds, _sparseDmat != null ? _sparseDmat.K : 0)
                : "DM: —  \nK: —";
            string clusterLine = _lastClusteringSeconds >= 0
                ? string.Format("Cluster: {0:0.00} s", _lastClusteringSeconds)
                : "Clustering: —";
            lblTiming.Text = dmLine + Environment.NewLine + clusterLine;
        }
        //************************************************************
        private void pbxCanvas_MouseDown(object sender, MouseEventArgs e)
        {
            if (e.Button != MouseButtons.Left || _nodes == null || _nodes.Count == 0)
                return;
            int idx = FindNearestNodeIndex(e.X, e.Y);
            if (idx < 0)
                return;

            _selectedNodeId = _nodes[idx].Id;
            _selectedNeighborIds = GetKNeighborIdsForDisplay(_selectedNodeId);
            DrawNodes(chkbxShowSize.Checked);
        }
        //************************************************************
        public void SetNumClusters(int numClusters)
        {
            if (numClusters > 0)
                txbxClusters.Text = numClusters.ToString();
        }
        //************************************************************
        private void btnRegen_Click(object sender, EventArgs e)
        {
            GenerateNodes();
            try
            {
                Cursor = Cursors.WaitCursor;
                Stopwatch sw = Stopwatch.StartNew();
                BuildSparseDistanceMatrix();
                sw.Stop();
                _lastDmSeconds = (float)sw.Elapsed.TotalSeconds;
            }
            finally
            {
                Cursor = Cursors.Default;
            }
            _lastClusteringSeconds = -1;
            UpdateTimingLabel();
            DrawNodes(chkbxShowSize.Checked);
            _nodesBitmap = (Bitmap)pbxCanvas.Image.Clone();
            _clustersBitmap = null;
            _isShowingClusters = false;
        }
        //*********************************************************GUI
        private void btnNodes_Click(object sender, EventArgs e)
        {
            string originalText = btnNodes.Text;
            btnNodes.Text = "Wait..";
            btnClusters.Enabled = false;
            Application.DoEvents(); 

            try
            {
                btnRegen_Click(sender, e);
            }
            finally
            {
                btnNodes.Text = originalText;
                btnClusters.Enabled = true;
            }
        }
        //*********************************************************GUI
        private void pbxCanvas_Resize(object sender, EventArgs e)
        {
            if (!IsHandleCreated)
                return;
            BeginInvoke(new MethodInvoker(RefreshCanvasAfterResize));
        }
        //*********************************************************GUI
        private void RefreshCanvasAfterResize()
        {
            if (pbxCanvas == null || IsDisposed || pbxCanvas.IsDisposed)
                return;
            int w = pbxCanvas.ClientSize.Width;
            int h = pbxCanvas.ClientSize.Height;
            if (w <= 0 || h <= 0)
                return;
            if (w == _canvasWidth && h == _canvasHeight)
                return;
            _canvasWidth = w;
            _canvasHeight = h;
            GenerateNodes();
            BuildSparseDistanceMatrix();
            DrawNodes(chkbxShowSize.Checked);
        }
        //************************************************************
        /// <summary>Distance between node i and j from positions (O(1), no N×N matrix).</summary>
        private static float Dist(int i, int j, float[] posX, float[] posY)
        {
            float dx = posX[i] - posX[j];
            float dy = posY[i] - posY[j];
            return (float)Math.Sqrt(dx * dx + dy * dy);
        }
        //************************************************************
        /// <summary>Distance from point (xr, yr) to node j.</summary>
        private static float DistFromPoint(float xr, float yr, int j, float[] posX, float[] posY)
        {
            float dx = xr - posX[j];
            float dy = yr - posY[j];
            return (float)Math.Sqrt(dx * dx + dy * dy);
        }
        //************************************************************
        /// <summary>
        /// Find furthest point from Pr(xr, yr) by searching from the 4 ends of ASx and ASy.
        /// ASx = indices sorted by X (ascending), ASy = indices sorted by Y (ascending).
        /// Each round considers 4 candidates: ASx[round], ASx[N-1-round], ASy[round], ASy[N-1-round].
        /// Stops after kTrials consecutive rounds with no better distance (early exit).
        /// For research: set fullScanForResearch true to also compute true furthest over all N and compare.
        /// </summary>
        /// <param name="xr">Pr X</param>
        /// <param name="yr">Pr Y</param>
        /// <param name="posX">X coordinates</param>
        /// <param name="posY">Y coordinates</param>
        /// <param name="asx">Indices sorted by X ascending (argsort on posX)</param>
        /// <param name="asy">Indices sorted by Y ascending (argsort on posY)</param>
        /// <param name="kTrials">Stop after this many consecutive rounds with no distance improvement</param>
        /// <param name="fullScanForResearch">If true, run full O(N) scan and set fullScanBestIdx / fullScanBestDist</param>
        /// <param name="fullScanBestIdx">True furthest index (only if fullScanForResearch)</param>
        /// <param name="fullScanBestDist">True max distance (only if fullScanForResearch)</param>
        /// <returns>Furthest index found by four-ends heuristic, and its distance</returns>
        public static void FurthestFromPointByFourEnds(
            float xr, float yr, float[] posX, float[] posY,
            int[] asx, int[] asy, int kTrials,
            bool fullScanForResearch,
            out int bestIdx, out float bestDist,
            out int fullScanBestIdx, out float fullScanBestDist)
        {
            fullScanBestIdx = -1;
            fullScanBestDist = -1;
            int N = posX.Length;
            if (N == 0) { bestIdx = -1; bestDist = -1; return; }

            bestDist = -1;
            bestIdx = -1;
            int noImprove = 0;
            int round = 0;
            int maxRound = (N + 1) / 2;

            while (round < maxRound && noImprove < kTrials)
            {
                int[] cand = new int[] { asx[round], asx[N - 1 - round], asy[round], asy[N - 1 - round] };
                bool improved = false;
                for (int c = 0; c < cand.Length; c++)
                {
                    int j = cand[c];
                    if (j < 0 || j >= N) continue;
                    float d = DistFromPoint(xr, yr, j, posX, posY);
                    if (d > bestDist) { bestDist = d; bestIdx = j; improved = true; }
                }
                if (improved) noImprove = 0; else noImprove++;
                round++;
            }

            if (fullScanForResearch)
            {
                fullScanBestDist = -1;
                fullScanBestIdx = -1;
                for (int j = 0; j < N; j++)
                {
                    float d = DistFromPoint(xr, yr, j, posX, posY);
                    if (d > fullScanBestDist) { fullScanBestDist = d; fullScanBestIdx = j; }
                }
            }
        }
        //************************************************************
        /// <summary>Build ASx (indices sorted by posX ascending) and ASy (indices sorted by posY ascending). O(N log N).</summary>
        public static void BuildArgsortXY(float[] posX, float[] posY, int n, out int[] asx, out int[] asy)
        {
            int N = Math.Min(n, Math.Min(posX.Length, posY.Length));
            asx = new int[N];
            asy = new int[N];
            for (int i = 0; i < N; i++) { asx[i] = i; asy[i] = i; }
            Array.Sort(asx, (i, j) => posX[i].CompareTo(posX[j]));
            Array.Sort(asy, (i, j) => posY[i].CompareTo(posY[j]));
        }
        //************************************************************
        /// <summary>Fill posX, posY by node id (O(N)).</summary>
        private void BuildPositions(int N, float[] posX, float[] posY)
        {
            foreach (Node n in _nodes)
            {
                int id = n.Id;
                if (id >= 0 && id < N)
                {
                    posX[id] = n.X;
                    posY[id] = n.Y;
                }
            }
        }
        //************************************************************
        /// <summary>When true, first cluster head uses O(N) full scan for exact furthest; when false, uses four-ends heuristic only.</summary>
        private const bool UseExactFullScanForFirstHead = false;

        private const int FirstHeadFourEndsKTrials = 5;
        //************************************************************
        /// <summary>
        /// First cluster head: random reference point Pr, then furthest point via four-ends heuristic (or O(N) full scan if UseExactFullScanForFirstHead).
        /// Matches Python hypothesis_four_ends / grid_node_visualizer "random + furthest" idea.
        /// </summary>
        private static int GetFirstClusterHeadFromExtremes(int N, float[] posX, float[] posY, Random rnd)
        {
            if (N <= 0) return 0;
            int ndno = rnd.Next(N);
            float xr = posX[ndno];
            float yr = posY[ndno];
            int[] asx, asy;
            BuildArgsortXY(posX, posY, N, out asx, out asy);
            int bestIdx;
            float bestDist;
            int fullScanBestIdx;
            float fullScanBestDist;
            FurthestFromPointByFourEnds(xr, yr, posX, posY, asx, asy, FirstHeadFourEndsKTrials,
                UseExactFullScanForFirstHead, out bestIdx, out bestDist, out fullScanBestIdx, out fullScanBestDist);
            if (UseExactFullScanForFirstHead && fullScanBestIdx >= 0)
                return fullScanBestIdx;
            return bestIdx >= 0 ? bestIdx : 0;
        }
        //************************************************************
        /// <summary>
        /// Fast: array of indices of the top k points by max-X (largest X first).
        /// One pass, min-heap of size k → O(N log k) time, O(k) space. Good for 1M points, k=50.
        /// </summary>
        public static int[] TopKMaxX(float[] x, int n, int k = 50)
        {
            if (x == null || n <= 0 || k <= 0) return Array.Empty<int>();
            int N = Math.Min(n, x.Length);
            if (N <= k) { var r = new int[N]; for (int i = 0; i < N; i++) r[i] = i; return r; }

            var heap = new TopKMinHeap(k);
            for (int i = 0; i < N; i++)
            {
                float xi = x[i];
                if (heap.Count < k)
                    heap.Add(i, xi);
                else if (xi > heap.PeekX())
                {
                    heap.ReplaceMin(i, xi);
                }
            }
            return heap.GetIndicesSortedByXDescending();
        }
        //************************************************************
        /// <summary>Pass-2: Clustering using O(N) positions; distances on demand. Inner loops parallelized.</summary>
        private void ClusterPass2(int N, int grpmx, float[] posX, float[] posY,
            int[] grpno, int?[] clusterHeads, int[] grpsz, string initMode)
        {
            int maxThreads = Math.Max(1, Environment.ProcessorCount - 1);
            int clHd;
            float dmax;

            // 1. Seed cluster heads: pick grpmx nodes based on initMode
            var headSet = new HashSet<int>();
            if (initMode == "deterministic")
            {
                for (int i = 0; i < grpmx; i++)
                {
                    clusterHeads[i] = i;
                    headSet.Add(i);
                }
            }
            else // random (default)
            {
                for (int g = 0; g < grpmx; g++)
                {
                    int id;
                    do { id = _rnd.Next(N); } while (headSet.Contains(id));
                    clusterHeads[g] = id;
                    headSet.Add(id);
                }
            }

            for (int g = 0; g < grpmx; g++)
                grpsz[g] = N / grpmx;
            for (int i = 0; i < (N % grpmx); i++)
                grpsz[i]++;

            for (int i = 0; i < N; i++)
                grpno[i] = -1;

            // First cluster head: random node Pr, then furthest point (four-ends heuristic or O(N) full scan).
            clHd = GetFirstClusterHeadFromExtremes(N, posX, posY, _rnd);

            for (int gno = 0; gno < grpmx; gno++)
            {
                if (gno > 0)
                {
                    // Parallel: find farthest unassigned node from current clHd
                    int numChunks = Math.Min(maxThreads, N);
                    int chunkSize = Math.Max(1, (N + numChunks - 1) / numChunks);
                    float[] chunkMax = new float[numChunks];
                    int[] chunkBestJ = new int[numChunks];
                    for (int c = 0; c < numChunks; c++)
                        chunkMax[c] = -1;
                    using (ManualResetEvent done = new ManualResetEvent(false))
                    {
                        int pending = numChunks;
                        int head = clHd;
                        for (int c = 0; c < numChunks; c++)
                        {
                            int start = c * chunkSize;
                            int end = (c == numChunks - 1) ? N : Math.Min(N, start + chunkSize);
                            int ci = c;
                            ThreadPool.QueueUserWorkItem(delegate
                            {
                                float dm = -1;
                                int bj = -1;
                                for (int j = start; j < end; j++)
                                {
                                    if (grpno[j] != -1) continue;
                                    float d = Dist(head, j, posX, posY);
                                    if (d > dm) { dm = d; bj = j; }
                                }
                                chunkMax[ci] = dm;
                                chunkBestJ[ci] = bj;
                                if (Interlocked.Decrement(ref pending) == 0)
                                    done.Set();
                            });
                        }
                        done.WaitOne();
                    }
                    dmax = -1;
                    for (int c = 0; c < numChunks; c++)
                    {
                        if (chunkMax[c] > dmax)
                        { dmax = chunkMax[c]; clHd = chunkBestJ[c]; }
                    }
                }
                grpno[clHd] = gno;
                int sz = grpsz[gno];

                // Parallel: build candidate list (dist, j) then sort and assign
                int numC = Math.Min(maxThreads, N);
                int cChunk = Math.Max(1, (N + numC - 1) / numC);
                List<KeyValuePair<float, int>>[] chunkLists = new List<KeyValuePair<float, int>>[numC];
                for (int c = 0; c < numC; c++)
                    chunkLists[c] = new List<KeyValuePair<float, int>>();
                using (ManualResetEvent done = new ManualResetEvent(false))
                {
                    int pending = numC;
                    int head = clHd;
                    for (int c = 0; c < numC; c++)
                    {
                        int start = c * cChunk;
                        int end = (c == numC - 1) ? N : Math.Min(N, start + cChunk);
                        int ci = c;
                        ThreadPool.QueueUserWorkItem(delegate
                        {
                            List<KeyValuePair<float, int>> list = chunkLists[ci];
                            for (int j = start; j < end; j++)
                            {
                                if (grpno[j] == -1 || j == head)
                                    list.Add(new KeyValuePair<float, int>(Dist(head, j, posX, posY), j));
                            }
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        });
                    }
                    done.WaitOne();
                }
                List<KeyValuePair<float, int>> candidates = new List<KeyValuePair<float, int>>();
                for (int c = 0; c < numC; c++)
                    candidates.AddRange(chunkLists[c]);
                candidates.Sort((a, b) => a.Key.CompareTo(b.Key));
                for (int t = 0; t < sz && t < candidates.Count; t++)
                    grpno[candidates[t].Value] = gno;

                List<int> members = new List<int>();
                for (int j = 0; j < N; j++)
                    if (grpno[j] == gno)
                        members.Add(j);
                float cx = 0, cy = 0;
                foreach (int j in members)
                { cx += posX[j]; cy += posY[j]; }
                cx /= members.Count;
                cy /= members.Count;
                // Parallel: find best head in members (closest to centroid)
                float bestD = float.MaxValue;
                int bestJ = members[0];
                if (members.Count > 1)
                {
                    int mChunks = Math.Min(maxThreads, members.Count);
                    int mChunkSize = Math.Max(1, (members.Count + mChunks - 1) / mChunks);
                    float[] mChunkBestD = new float[mChunks];
                    int[] mChunkBestJ = new int[mChunks];
                    for (int c = 0; c < mChunks; c++)
                        mChunkBestD[c] = float.MaxValue;
                    using (ManualResetEvent done = new ManualResetEvent(false))
                    {
                        int pending = mChunks;
                        for (int c = 0; c < mChunks; c++)
                        {
                            int mStart = c * mChunkSize;
                            int mEnd = (c == mChunks - 1) ? members.Count : Math.Min(members.Count, mStart + mChunkSize);
                            int ci = c;
                            ThreadPool.QueueUserWorkItem(delegate
                            {
                                float bd = float.MaxValue;
                                int bj = members[0];
                                for (int mi = mStart; mi < mEnd; mi++)
                                {
                                    int j = members[mi];
                                    float d = (posX[j] - cx) * (posX[j] - cx) + (posY[j] - cy) * (posY[j] - cy);
                                    if (d < bd) { bd = d; bj = j; }
                                }
                                mChunkBestD[ci] = bd;
                                mChunkBestJ[ci] = bj;
                                if (Interlocked.Decrement(ref pending) == 0)
                                    done.Set();
                            });
                        }
                        done.WaitOne();
                    }
                    for (int c = 0; c < mChunks; c++)
                    {
                        if (mChunkBestD[c] < bestD)
                        { bestD = mChunkBestD[c]; bestJ = mChunkBestJ[c]; }
                    }
                    clHd = bestJ;
                }
                else
                    clHd = bestJ;
                clusterHeads[gno] = clHd;
            }
        }
        //************************************************************
        /// <summary>Pass-3: Optimize using O(N) positions; distances on demand (no N×N). Parallel over nodes and over groups.</summary>
        public static float InterlockedAdd(ref float location1, float value)
        {
            float newCurrentValue = location1;
            while (true)
            {
                float currentValue = newCurrentValue;
                float newValue = currentValue + value;
                newCurrentValue = Interlocked.CompareExchange(ref location1, newValue, currentValue);
                if (newCurrentValue == currentValue)
                    return newValue;
            }
        }
        //************************************************************
        private float OptimizePass3(int N, int grpmx, float[] posX, float[] posY,
            int[] grpno, int?[] clusterHeads, string energyLog)
        {
            int maxThreads = Math.Max(1, Environment.ProcessorCount - 1);

            float Goodness()
            {
                int numChunks = Math.Min(maxThreads, N);
                int chunkSize = Math.Max(1, (N + numChunks - 1) / numChunks);
                float[] partial = new float[numChunks];
                using (ManualResetEvent done = new ManualResetEvent(false))
                {
                    int pending = numChunks;
                    for (int c = 0; c < numChunks; c++)
                    {
                        int start = c * chunkSize;
                        int end = (c == numChunks - 1) ? N : Math.Min(N, start + chunkSize);
                        int ci = c;
                        ThreadPool.QueueUserWorkItem(delegate
                        {
                            float s = 0;
                            for (int n = start; n < end; n++)
                            {
                                if (grpno[n] < 0) continue;
                                int? h = clusterHeads[grpno[n]];
                                if (h.HasValue)
                                    s += Dist(n, h.Value, posX, posY);
                            }
                            partial[ci] = s;
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        });
                    }
                    done.WaitOne();
                }
                float sum = 0;
                for (int c = 0; c < numChunks; c++)
                    sum += partial[c];
                return sum;
            }

            float best = Goodness();
            if (!string.IsNullOrEmpty(energyLog))
            {
                try
                {
                    System.IO.File.AppendAllText(energyLog, $"0,{best}" + Environment.NewLine);
                }
                catch (Exception ex)
                {
                    Console.WriteLine("Error writing to energy log: " + ex.Message);
                }
            }
            _lastRefineItersRun = 0;
            for (int iter = 0; iter < _refineIterLimit; iter++)
            {
                _lastRefineItersRun++;
                // Parallel: reassign each node to nearest cluster head
                int nChunks = Math.Min(maxThreads, N);
                int nChunkSize = Math.Max(1, (N + nChunks - 1) / nChunks);
                long changed = 0;
                using (ManualResetEvent done = new ManualResetEvent(false))
                {
                    int pending = nChunks;
                    for (int c = 0; c < nChunks; c++)
                    {
                        int start = c * nChunkSize;
                        int end = (c == nChunks - 1) ? N : Math.Min(N, start + nChunkSize);
                        ThreadPool.QueueUserWorkItem(delegate
                        {
                            for (int i = start; i < end; i++)
                            {
                                float minD = float.MaxValue;
                                int bestG = -1;
                                for (int g = 0; g < grpmx; g++)
                                {
                                    int? h = clusterHeads[g];
                                    if (!h.HasValue) continue;
                                    float d = Dist(i, h.Value, posX, posY);
                                    if (d < minD) { minD = d; bestG = g; }
                                }
                                if (bestG != -1 && grpno[i] != bestG)
                                {
                                    grpno[i] = bestG;
                                    Interlocked.Exchange(ref changed, 1);
                                }
                            }
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        });
                    }
                    done.WaitOne();
                }

                // Update heads (efficient parallel version)
                float[] newHeadX = new float[grpmx];
                float[] newHeadY = new float[grpmx];
                int[] newGrpsz = new int[grpmx];

                // Parallel accumulation of sums and counts
                using (ManualResetEvent done = new ManualResetEvent(false))
                {
                    int pending = nChunks;
                    for (int c = 0; c < nChunks; c++)
                    {
                        int start = c * nChunkSize;
                        int end = (c == nChunks - 1) ? N : Math.Min(N, start + nChunkSize);
                        ThreadPool.QueueUserWorkItem(delegate
                        {
                            for (int i = start; i < end; i++)
                            {
                                int g = grpno[i];
                                if (g != -1)
                                {
                                    MazCluster.InterlockedAdd(ref newHeadX[g], posX[i]);
                                    MazCluster.InterlockedAdd(ref newHeadY[g], posY[i]);
                                    Interlocked.Increment(ref newGrpsz[g]);
                                }
                            }
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        });
                    }
                    done.WaitOne();
                }

                // Serial calculation of averages
                for (int g = 0; g < grpmx; g++)
                {
                    if (newGrpsz[g] > 0)
                    {
                        newHeadX[g] /= newGrpsz[g];
                        newHeadY[g] /= newGrpsz[g];
                    }
                }

                // Parallel: find node nearest to each new head
                int gChunks = Math.Min(maxThreads, grpmx);
                int gChunkSize = Math.Max(1, (grpmx + gChunks - 1) / gChunks);
                using (ManualResetEvent done = new ManualResetEvent(false))
                {
                    int pending = gChunks;
                    for (int c = 0; c < gChunks; c++)
                    {
                        int start = c * gChunkSize;
                        int end = (c == gChunks - 1) ? grpmx : Math.Min(grpmx, start + gChunkSize);
                        ThreadPool.QueueUserWorkItem(delegate
                        {
                            for (int g = start; g < end; g++)
                            {
                                if (newGrpsz[g] == 0)
                                {
                                    clusterHeads[g] = null;
                                    continue;
                                }
                                float minD = float.MaxValue;
                                int bestI = -1;
                                for (int i = 0; i < N; i++)
                                {
                                    if (grpno[i] != g) continue;
                                    float d = DistFromPoint(newHeadX[g], newHeadY[g], i, posX, posY);
                                    if (d < minD) { minD = d; bestI = i; }
                                }
                                clusterHeads[g] = bestI;
                            }
                            if (Interlocked.Decrement(ref pending) == 0)
                                done.Set();
                        });
                    }
                    done.WaitOne();
                }

                float current = Goodness();
                if (!string.IsNullOrEmpty(energyLog))
                {
                    try
                    {
                        System.IO.File.AppendAllText(energyLog, $"{iter + 1},{current}" + Environment.NewLine);
                    }
                    catch (Exception ex)
                    {
                        Console.WriteLine("Error writing to energy log: " + ex.Message);
                    }
                }
                if (current < best)
                    best = current;
                else if (changed == 0)
                    break;
            }
            return best;
        }
        //************************************************************
        /// <summary>Run Pass-2 + Pass-3 using O(N) positions only; no N×N matrix (N×K / on-demand distances).</summary>
        private void ClusterOptimize(string initMode, string energyLog)
        {
            if (_nodes == null || _nodes.Count == 0)
                return;
            int N = _nodes.Count;
            float[] posX = new float[N];
            float[] posY = new float[N];
            BuildPositions(N, posX, posY);
            ClusterOptimize(initMode, energyLog, posX, posY);
        }
        //************************************************************
        private void ClusterOptimize(string initMode, string energyLog, float[] posX, float[] posY)
        {
            int N = posX.Length;
            int grpmx = Math.Max(2, Math.Min(GetNumClusters(), N));

            int[] grpno = new int[N];
            int?[] clusterHeads = new int?[grpmx];
            int[] grpsz = new int[grpmx];

            if (!string.IsNullOrEmpty(energyLog))
            {
                try
                {
                    System.IO.File.Delete(energyLog);
                }
                catch (Exception ex)
                {
                    Console.WriteLine("Error deleting energy log: " + ex.Message);
                }
            }

            try
            {
                Cursor = Cursors.WaitCursor;
                Stopwatch sw = Stopwatch.StartNew();
                ClusterPass2(N, grpmx, posX, posY, grpno, clusterHeads, grpsz, initMode);
                sw.Stop();
                _lastPass2Seconds = sw.Elapsed.TotalSeconds;
                float finalEnergy;
                if (_refineIterLimit > 0)
                {
                    Stopwatch sw3 = Stopwatch.StartNew();
                    finalEnergy = OptimizePass3(N, grpmx, posX, posY, grpno, clusterHeads, energyLog);
                    sw3.Stop();
                    _lastPass3Seconds = sw3.Elapsed.TotalSeconds;
                }
                else
                {
                    // Seeding-only mode: Pass 3 skipped, result is the equal-size seeding.
                    _lastRefineItersRun = 0;
                    _lastPass3Seconds = 0;
                    finalEnergy = 0;
                }
                _lastClusteringSeconds = (float)(_lastPass2Seconds + _lastPass3Seconds);
            }
            finally
            {
                Cursor = Cursors.Default;
            }

            _nodeGrpno = grpno;
            _clusterHeads = new List<int>();
            for (int g = 0; g < grpmx; g++)
                _clusterHeads.Add(clusterHeads[g].HasValue ? clusterHeads[g].Value : -1);

            float txRange = (float)(0.15 * Math.Sqrt(_canvasWidth * _canvasWidth + _canvasHeight * _canvasHeight));
            int err = 0;
            for (int i = 0; i < N; i++)
            {
                if (grpno[i] < 0 || grpno[i] >= _clusterHeads.Count)
                    continue;
                int h = _clusterHeads[grpno[i]];
                if (h >= 0 && Dist(i, h, posX, posY) > txRange)
                    err++;
            }
            _clusterStatus = string.Format(" Clusters:{0} Err:{1}", grpmx, err);

            UpdateTimingLabel();
        }
        //*********************************************************GUI
        private void btnClusters_Click(object sender, EventArgs e)
        {
            if (_nodes == null || _nodes.Count == 0)
                return;

            string originalText = btnClusters.Text;
            btnClusters.Text = "Wait..";
            btnNodes.Enabled = false;
            Application.DoEvents();

            try
            {
                // Immediately show the nodes bitmap to give feedback
                if (_nodesBitmap != null)
                {
                    pbxCanvas.Image = (Bitmap)_nodesBitmap.Clone();
                    Application.DoEvents();
                }

                ClusterOptimize("random", "");
                UpdateTimingLabel();
                // Show clustering time in label immediately, before slow plot redraw
                if (lblTiming != null)
                {
                    lblTiming.Refresh();
                    Application.DoEvents();
                }

                DrawNodes(false);
                if (_clustersBitmap != null) _clustersBitmap.Dispose();
                _clustersBitmap = (Bitmap)pbxCanvas.Image.Clone();

                DrawNodes(true);
                if (_clustersBitmapWithSize != null) _clustersBitmapWithSize.Dispose();
                _clustersBitmapWithSize = (Bitmap)pbxCanvas.Image.Clone();

                pbxCanvas.Image = chkbxShowSize.Checked ? (Bitmap)_clustersBitmapWithSize.Clone() : (Bitmap)_clustersBitmap.Clone();
                _isShowingClusters = true;
            }
            finally
            {
                btnClusters.Text = originalText;
                btnNodes.Enabled = true;
            }
        }
        //*********************************************************GUI
        private void btnNodeSize_Click(object sender, EventArgs e)
        {
            string msg = "Node size >= 20 shows Node Number. \nTo change it, modify the Node Size text.\nPress Nodes button to view.";
            MessageBox.Show(msg, "Node Size Info", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        //************************************************************
        /// <summary>
        /// Saves the current node and cluster assignment data to a CSV file.
        /// Format: NodeID,X,Y,ClusterID
        /// </summary>
        /// <param name="filePath">The path to the output CSV file.</param>
        private void SaveClusteringResults(string filePath)
        {
            if (_nodes == null || _nodeGrpno == null)
            {
                Console.WriteLine("Error: Clustering has not been run yet. No data to save.");
                return;
            }
            float[] posX = new float[_nodes.Count];
            float[] posY = new float[_nodes.Count];
            for (int i = 0; i < _nodes.Count; i++)
            {
                posX[i] = _nodes[i].X;
                posY[i] = _nodes[i].Y;
            }
            SaveClusteringResults(filePath, posX, posY);
        }
        //************************************************************
        private void SaveClusteringResults(string filePath, float[] posX, float[] posY)
        {
            if (_nodeGrpno == null)
            {
                Console.WriteLine("Error: Clustering has not been run yet. No data to save.");
                return;
            }

            try
            {
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("NodeID,X,Y,ClusterID");

                for (int i = 0; i < posX.Length; i++)
                {
                    int clusterId = (i < _nodeGrpno.Length) ? _nodeGrpno[i] : -1;
                    sb.AppendLine(string.Format("{0},{1},{2},{3}", i, posX[i], posY[i], clusterId));
                }

                System.IO.File.WriteAllText(filePath, sb.ToString());
                Console.WriteLine("Successfully saved results to " + filePath);
            }
            catch (Exception ex)
            {
                Console.WriteLine("Error saving file: " + ex.Message);
            }
        }
        //************************************************************
        /// <summary>
        /// Runs the entire clustering process without a GUI. For command-line execution.
        /// </summary>
        /// <param name="numNodes">Number of nodes to generate.</param>
        /// <param name="numClusters">Number of clusters to create.</param>
        /// <param name="outputFile">Path to save the final results CSV.</param>
        public void RunHeadless(int numNodes, int numClusters, string outputFile, string logFile, string initMode, string energyLog)
        {
            Console.WriteLine($"Starting headless run: N={numNodes}, Clusters={numClusters}");

            _totalNodes = numNodes;
            SetNumClusters(numClusters);

            // Generate node positions directly into arrays for memory efficiency
            float[] posX = new float[numNodes];
            float[] posY = new float[numNodes];
            for (int i = 0; i < numNodes; i++)
            {
                posX[i] = (float)_rnd.NextDouble() * 1000;
                posY[i] = (float)_rnd.NextDouble() * 1000;
            }
            Console.WriteLine($"Generated {numNodes} node positions.");

            // Pass 1 is implicitly handled by on-demand distance calculation

            // Run clustering (Pass 2 and 3)
            Stopwatch sw = Stopwatch.StartNew();
            ClusterOptimize(initMode, energyLog, posX, posY);
            sw.Stop();
            _lastClusteringSeconds = (float)sw.Elapsed.TotalSeconds;
            Console.WriteLine($"Pass 2 & 3 (Clustering): {_lastClusteringSeconds:0.00} s");

            // Calculate stats
            _lastClusterStats = CalculateClusterStats(posX, posY);

            // Log performance
            LogPerformance(logFile, posX, posY);

            // Save the results
            if (!string.IsNullOrEmpty(outputFile))
            {
                SaveClusteringResults(outputFile, posX, posY);
            }

            Console.WriteLine("Headless run finished.");
        }
        //************************************************************
        private void LogPerformance(string logFilePath, float[] posX, float[] posY)
        {
            if (string.IsNullOrEmpty(logFilePath))
            {
                logFilePath = System.IO.Path.Combine(Application.StartupPath, "c_effect_log.txt");
            }

            _lastClusterStats = CalculateClusterStats(posX, posY);

            string logMessage;
            if (_lastClusterStats != null)
            {
                logMessage = string.Format("Nodes: {0}, Clusters: {1}, DM_Build_s: {2:0.00}, Clustering_s: {3:0.00}, AvgRadius: {4:F2}, MaxRadius: {5:F2}, ViolationRate: {6:P1}",
                                            posX.Length, GetNumClusters(), _lastDmSeconds, _lastClusteringSeconds,
                                            _lastClusterStats.AvgRadius, _lastClusterStats.OverallMaxRadius, _lastClusterStats.ViolationRate);
            }
            else
            {
                logMessage = string.Format("Nodes: {0}, Clusters: {1}, DM_Build_s: {2:0.00}, Clustering_s: {3:0.00}",
                                            posX.Length, GetNumClusters(), _lastDmSeconds, _lastClusteringSeconds);
            }

            try
            {
                System.IO.File.AppendAllText(logFilePath, logMessage + Environment.NewLine);
            }
            catch (Exception ex)
            {
                Console.WriteLine("Error writing to performance log: " + ex.Message);
            }
        }
        //************************************************************
        private void chkbxShowSize_CheckedChanged(object sender, EventArgs e)
        {
            if (_isShowingClusters)
            {
                if (chkbxShowSize.Checked && _clustersBitmapWithSize != null)
                {
                    pbxCanvas.Image = (Bitmap)_clustersBitmapWithSize.Clone();
                }
                else if (!chkbxShowSize.Checked && _clustersBitmap != null)
                {
                    pbxCanvas.Image = (Bitmap)_clustersBitmap.Clone();
                }
                else
                {
                    DrawNodes(chkbxShowSize.Checked);
                }
            }
            else
            {
                DrawNodes(chkbxShowSize.Checked);
            }
        }
        //************************************************************
    }
    //************************************************************
    /// <summary>Min-heap of (index, x) for top-k max-X: keeps k smallest x so far, so we evict min when we see larger.</summary>
    internal sealed class TopKMinHeap
    {
        private readonly int[] _idx;
        private readonly float[] _x;
        private int _count;
        //************************************************************
        public TopKMinHeap(int capacity)
        {
            _idx = new int[capacity];
            _x = new float[capacity];
            _count = 0;
        }
        //************************************************************
        public int Count => _count;

        public float PeekX() => _count > 0 ? _x[0] : float.MinValue;
        //************************************************************
        public void Add(int index, float x)
        {
            int i = _count++;
            _idx[i] = index;
            _x[i] = x;
            HeapifyUp(i);
        }
        //************************************************************
        public void ReplaceMin(int index, float x)
        {
            _idx[0] = index;
            _x[0] = x;
            HeapifyDown(0);
        }
        //************************************************************
        private void HeapifyUp(int i)
        {
            while (i > 0)
            {
                int p = (i - 1) / 2;
                if (_x[p] <= _x[i]) break;
                Swap(p, i);
                i = p;
            }
        }
        //************************************************************
        private void HeapifyDown(int i)
        {
            int k = _count;
            while (true)
            {
                int c = 2 * i + 1;
                if (c >= k) break;
                if (c + 1 < k && _x[c + 1] < _x[c]) c++;
                if (_x[i] <= _x[c]) break;
                Swap(i, c);
                i = c;
            }
        }
        //************************************************************
        private void Swap(int a, int b)
        {
            int ti = _idx[a]; _idx[a] = _idx[b]; _idx[b] = ti;
            float tx = _x[a]; _x[a] = _x[b]; _x[b] = tx;
        }
        //************************************************************
        /// <summary>Return indices of the k elements, sorted by X descending (top max-X first).</summary>
        public int[] GetIndicesSortedByXDescending()
        {
            var list = new List<KeyValuePair<float, int>>(_count);
            for (int i = 0; i < _count; i++)
                list.Add(new KeyValuePair<float, int>(_x[i], _idx[i]));
            list.Sort((a, b) => b.Key.CompareTo(a.Key));
            int[] result = new int[_count];
            for (int i = 0; i < _count; i++) result[i] = list[i].Value;
            return result;
        }
    }
    //************************************************************
    public class ClusterStats
    {
        public int ClusterCount { get; }
        public float[] MaxRadius { get; }
        public float AvgRadius { get; set; }
        public float OverallMaxRadius { get; set; }
        public float ViolationRate { get; set; }
        //************************************************************
        public ClusterStats(int clusterCount)
        {
            ClusterCount = clusterCount;
            MaxRadius = new float[clusterCount];
        }
        //***********************************************************
    }
    //************************************************************
}
