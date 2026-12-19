using System;

namespace MagaCuster
{
    //************************************************************
    /// <summary>
    /// Single node on the grid. Mirrors Python: id, x, y, row, col.
    /// </summary>
    public class Node
    {
        public int Id;
        public float X;
        public float Y;
        public int Row;
        public int Col;
        //************************************************************
        public Node(int id, float x, float y, int row, int col)
        {
            Id = id;
            X = x;
            Y = y;
            Row = row;
            Col = col;
        }
        //************************************************************
    }
    //************************************************************

}
