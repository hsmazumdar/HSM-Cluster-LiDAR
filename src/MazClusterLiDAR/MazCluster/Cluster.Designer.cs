namespace MagaCuster
{
    partial class MazCluster
    {
        /// <summary>
        /// Required designer variable.
        /// </summary>
        private System.ComponentModel.IContainer components = null;

        /// <summary>
        /// Clean up any resources being used.
        /// </summary>
        /// <param name="disposing">true if managed resources should be disposed; otherwise, false.</param>
        protected override void Dispose(bool disposing)
        {
            if (disposing && (components != null))
            {
                components.Dispose();
            }
            base.Dispose(disposing);
        }

        #region Windows Form Designer generated code

        /// <summary>
        /// Required method for Designer support - do not modify
        /// the contents of this method with the code editor.
        /// </summary>
        private void InitializeComponent()
        {
            this.pnlMenu = new System.Windows.Forms.Panel();
            this.chkbxShowSize = new System.Windows.Forms.CheckBox();
            this.lblTiming = new System.Windows.Forms.Label();
            this.btnExit = new System.Windows.Forms.Button();
            this.btnNodeSize = new System.Windows.Forms.Button();
            this.txbxNodeSize = new System.Windows.Forms.TextBox();
            this.btnClusters = new System.Windows.Forms.Button();
            this.txbxClusters = new System.Windows.Forms.TextBox();
            this.btnNodes = new System.Windows.Forms.Button();
            this.txbxNodes = new System.Windows.Forms.TextBox();
            this.pnlCanvas = new System.Windows.Forms.Panel();
            this.pbxCanvas = new System.Windows.Forms.PictureBox();
            this.pnlMenu.SuspendLayout();
            this.pnlCanvas.SuspendLayout();
            ((System.ComponentModel.ISupportInitialize)(this.pbxCanvas)).BeginInit();
            this.SuspendLayout();
            // 
            // pnlMenu
            // 
            this.pnlMenu.Controls.Add(this.chkbxShowSize);
            this.pnlMenu.Controls.Add(this.lblTiming);
            this.pnlMenu.Controls.Add(this.btnExit);
            this.pnlMenu.Controls.Add(this.btnNodeSize);
            this.pnlMenu.Controls.Add(this.txbxNodeSize);
            this.pnlMenu.Controls.Add(this.btnClusters);
            this.pnlMenu.Controls.Add(this.txbxClusters);
            this.pnlMenu.Controls.Add(this.btnNodes);
            this.pnlMenu.Controls.Add(this.txbxNodes);
            this.pnlMenu.Dock = System.Windows.Forms.DockStyle.Right;
            this.pnlMenu.Location = new System.Drawing.Point(591, 0);
            this.pnlMenu.Margin = new System.Windows.Forms.Padding(0);
            this.pnlMenu.Name = "pnlMenu";
            this.pnlMenu.Size = new System.Drawing.Size(137, 448);
            this.pnlMenu.TabIndex = 1;
            // 
            // chkbxShowSize
            // 
            this.chkbxShowSize.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.chkbxShowSize.AutoSize = true;
            this.chkbxShowSize.Location = new System.Drawing.Point(7, 398);
            this.chkbxShowSize.Margin = new System.Windows.Forms.Padding(2);
            this.chkbxShowSize.Name = "chkbxShowSize";
            this.chkbxShowSize.Size = new System.Drawing.Size(76, 17);
            this.chkbxShowSize.TabIndex = 9;
            this.chkbxShowSize.Text = "Show Size";
            this.chkbxShowSize.UseVisualStyleBackColor = true;
            this.chkbxShowSize.CheckedChanged += new System.EventHandler(this.chkbxShowSize_CheckedChanged);
            // 
            // lblTiming
            // 
            this.lblTiming.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.lblTiming.Font = new System.Drawing.Font("Microsoft Sans Serif", 10F, System.Drawing.FontStyle.Bold, System.Drawing.GraphicsUnit.Point, ((byte)(0)));
            this.lblTiming.Location = new System.Drawing.Point(4, 177);
            this.lblTiming.Margin = new System.Windows.Forms.Padding(3);
            this.lblTiming.Name = "lblTiming";
            this.lblTiming.Size = new System.Drawing.Size(130, 63);
            this.lblTiming.TabIndex = 7;
            this.lblTiming.Text = "DM: —\r\nClustering: —";
            this.lblTiming.TextAlign = System.Drawing.ContentAlignment.MiddleLeft;
            // 
            // btnExit
            // 
            this.btnExit.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.btnExit.FlatStyle = System.Windows.Forms.FlatStyle.Popup;
            this.btnExit.Location = new System.Drawing.Point(4, 420);
            this.btnExit.Name = "btnExit";
            this.btnExit.Size = new System.Drawing.Size(130, 23);
            this.btnExit.TabIndex = 6;
            this.btnExit.Text = "Exit";
            this.btnExit.UseVisualStyleBackColor = true;
            this.btnExit.Click += new System.EventHandler(this.btnExit_Click);
            // 
            // btnNodeSize
            // 
            this.btnNodeSize.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.btnNodeSize.FlatStyle = System.Windows.Forms.FlatStyle.Popup;
            this.btnNodeSize.Location = new System.Drawing.Point(4, 150);
            this.btnNodeSize.Name = "btnNodeSize";
            this.btnNodeSize.Size = new System.Drawing.Size(130, 23);
            this.btnNodeSize.TabIndex = 5;
            this.btnNodeSize.Text = "Node Size";
            this.btnNodeSize.UseVisualStyleBackColor = true;
            this.btnNodeSize.Click += new System.EventHandler(this.btnNodeSize_Click);
            // 
            // txbxNodeSize
            // 
            this.txbxNodeSize.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.txbxNodeSize.Location = new System.Drawing.Point(4, 123);
            this.txbxNodeSize.Name = "txbxNodeSize";
            this.txbxNodeSize.Size = new System.Drawing.Size(130, 20);
            this.txbxNodeSize.TabIndex = 4;
            this.txbxNodeSize.Text = "3";
            this.txbxNodeSize.TextAlign = System.Windows.Forms.HorizontalAlignment.Center;
            // 
            // btnClusters
            // 
            this.btnClusters.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.btnClusters.FlatStyle = System.Windows.Forms.FlatStyle.Popup;
            this.btnClusters.Location = new System.Drawing.Point(4, 96);
            this.btnClusters.Name = "btnClusters";
            this.btnClusters.Size = new System.Drawing.Size(130, 23);
            this.btnClusters.TabIndex = 3;
            this.btnClusters.Text = "Clusters";
            this.btnClusters.UseVisualStyleBackColor = true;
            this.btnClusters.Click += new System.EventHandler(this.btnClusters_Click);
            // 
            // txbxClusters
            // 
            this.txbxClusters.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.txbxClusters.Location = new System.Drawing.Point(4, 69);
            this.txbxClusters.Name = "txbxClusters";
            this.txbxClusters.Size = new System.Drawing.Size(130, 20);
            this.txbxClusters.TabIndex = 2;
            this.txbxClusters.Text = "10";
            this.txbxClusters.TextAlign = System.Windows.Forms.HorizontalAlignment.Center;
            // 
            // btnNodes
            // 
            this.btnNodes.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.btnNodes.FlatStyle = System.Windows.Forms.FlatStyle.Popup;
            this.btnNodes.Location = new System.Drawing.Point(4, 40);
            this.btnNodes.Name = "btnNodes";
            this.btnNodes.Size = new System.Drawing.Size(130, 23);
            this.btnNodes.TabIndex = 1;
            this.btnNodes.Text = "Nodes";
            this.btnNodes.UseVisualStyleBackColor = true;
            this.btnNodes.Click += new System.EventHandler(this.btnNodes_Click);
            // 
            // txbxNodes
            // 
            this.txbxNodes.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Left) 
            | System.Windows.Forms.AnchorStyles.Right)));
            this.txbxNodes.Location = new System.Drawing.Point(4, 13);
            this.txbxNodes.Name = "txbxNodes";
            this.txbxNodes.Size = new System.Drawing.Size(130, 20);
            this.txbxNodes.TabIndex = 0;
            this.txbxNodes.Text = "300";
            this.txbxNodes.TextAlign = System.Windows.Forms.HorizontalAlignment.Center;
            // 
            // pnlCanvas
            // 
            this.pnlCanvas.Controls.Add(this.pbxCanvas);
            this.pnlCanvas.Dock = System.Windows.Forms.DockStyle.Fill;
            this.pnlCanvas.Location = new System.Drawing.Point(0, 0);
            this.pnlCanvas.Margin = new System.Windows.Forms.Padding(0);
            this.pnlCanvas.Name = "pnlCanvas";
            this.pnlCanvas.Padding = new System.Windows.Forms.Padding(3);
            this.pnlCanvas.Size = new System.Drawing.Size(591, 448);
            this.pnlCanvas.TabIndex = 2;
            // 
            // pbxCanvas
            // 
            this.pbxCanvas.Dock = System.Windows.Forms.DockStyle.Fill;
            this.pbxCanvas.Location = new System.Drawing.Point(3, 3);
            this.pbxCanvas.Margin = new System.Windows.Forms.Padding(0);
            this.pbxCanvas.Name = "pbxCanvas";
            this.pbxCanvas.Size = new System.Drawing.Size(585, 442);
            this.pbxCanvas.TabIndex = 0;
            this.pbxCanvas.TabStop = false;
            this.pbxCanvas.MouseDown += new System.Windows.Forms.MouseEventHandler(this.pbxCanvas_MouseDown);
            this.pbxCanvas.Resize += new System.EventHandler(this.pbxCanvas_Resize);
            // 
            // MazCluster
            // 
            this.AutoScaleDimensions = new System.Drawing.SizeF(6F, 13F);
            this.AutoScaleMode = System.Windows.Forms.AutoScaleMode.Font;
            this.ClientSize = new System.Drawing.Size(728, 448);
            this.Controls.Add(this.pnlCanvas);
            this.Controls.Add(this.pnlMenu);
            this.Margin = new System.Windows.Forms.Padding(0);
            this.Name = "MazCluster";
            this.Text = "Mega Cluster";
            this.Shown += new System.EventHandler(this.MazCluster_Shown);
            this.Resize += new System.EventHandler(this.MazCluster_Resize);
            this.pnlMenu.ResumeLayout(false);
            this.pnlMenu.PerformLayout();
            this.pnlCanvas.ResumeLayout(false);
            ((System.ComponentModel.ISupportInitialize)(this.pbxCanvas)).EndInit();
            this.ResumeLayout(false);

        }

        #endregion

        private System.Windows.Forms.Panel pnlMenu;
        private System.Windows.Forms.Label lblTiming;
        private System.Windows.Forms.Button btnExit;
        private System.Windows.Forms.Button btnNodeSize;
        private System.Windows.Forms.TextBox txbxNodeSize;
        private System.Windows.Forms.Button btnClusters;
        private System.Windows.Forms.TextBox txbxClusters;
        private System.Windows.Forms.Button btnNodes;
        private System.Windows.Forms.TextBox txbxNodes;
        private System.Windows.Forms.Panel pnlCanvas;
        private System.Windows.Forms.PictureBox pbxCanvas;
        private System.Windows.Forms.CheckBox chkbxShowSize;
    }
}

