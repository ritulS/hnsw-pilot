#!/usr/bin/env python3
"""
convert_sift.py — convert SIFT .fvecs dataset files to .fbin format for hnsw_bench.

Usage:
    python convert_sift.py
Requires:
    numpy (install via: pip install numpy)
"""

import numpy as np
import struct
import os

def read_fvecs(path: str) -> np.ndarray:
    """Read a .fvecs file -> (n, d) float32 numpy array."""
    a = np.fromfile(path, dtype=np.int32)
    d = a[0]
    return a.reshape(-1, d + 1)[:, 1:].view('float32')

def write_fbin(path: str, X: np.ndarray):
    """Write numpy array to .fbin with [n, d] header."""
    n, d = X.shape
    with open(path, 'wb') as f:
        f.write(struct.pack('II', n, d))
        X.astype('float32').tofile(f)
    print(f"[write] {path}: n={n}, d={d}")

def main():
    base_path = "gist/gist_base.fvecs"
    query_path = "gist/gist_query.fvecs"

    if not (os.path.exists(base_path) and os.path.exists(query_path)):
        raise FileNotFoundError("Missing .fvecs files. Place them in the same folder.")

    base = read_fvecs(base_path)
    query = read_fvecs(query_path)

    write_fbin("gist/gist_base.fbin", base)
    write_fbin("gist/gist_query.fbin", query)
    print("Conversion complete.")

if __name__ == "__main__":
    main()
