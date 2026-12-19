# MazClusterLiDAR

Adapted copy of the 8 Mar 2026 MazCluster C# source (archive left untouched).
Core Pass-2 seeding and Pass-3 refinement are unchanged. Added command-line options:

    MazCluster.exe --input pts.bin --clusters 100 --refine_iters 0 --out_labels labels.bin --out_heads heads.csv --summary_json summary.json
    MazCluster.exe --nodes 50000 --clusters 50 --seed 1 --refine_iters 3 --summary_json s.json

Options
- --input <path>        binary points: little-endian int32 N, float32[N] X, float32[N] Y (4 + 8N bytes). Without it, the original synthetic uniform [0,1000]^2 points are generated.
- --refine_iters <int>  Pass-3 iteration cap (default 50, same as original). 0 = seeding only.
- --out_labels <path>   raw little-endian int32[N] cluster IDs.
- --out_heads <path>    CSV: ClusterID,HeadNodeID,HeadX,HeadY,Count
- --summary_json <path> JSON with timings (load, Pass 2, Pass 3), iterations run, size min/max/mean/CV, SSE to heads, peak working set.
- --seed <int>          RNG seed for synthetic points (optional).
- Original options still work: --nodes, --clusters, --output (CSV NodeID,X,Y,ClusterID), --logfile, --init_mode, --energy_log.
  Calls that use none of the new options run the original code path.

Build: Release|x64 (.NET Framework 4.8). Binary: MazCluster\bin\x64\Release\MazCluster.exe
