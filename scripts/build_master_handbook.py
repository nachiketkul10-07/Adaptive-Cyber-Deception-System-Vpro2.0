"""
Top-level entry point to compile docs/ADCS_Master_Project_Handbook.docx
"""

import sys
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.handbook_builder.build_handbook import build_master_handbook

if __name__ == "__main__":
    out_file = "docs/ADCS_Master_Project_Handbook.docx"
    if len(sys.argv) > 1:
        out_file = sys.argv[1]
    build_master_handbook(out_file)
