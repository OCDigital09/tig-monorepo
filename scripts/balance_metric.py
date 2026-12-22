"""
STEP 1 - THE BALANCE METRIC DIAGNOSTIC.

Precondition for every probe: know the constraint you must enforce. The v3 probe flagged the
TIG-VALID incumbent as INFEASIBLE using node counts (max 142 vs cap 141.3), which proves that
metric is wrong. This determines the real one before anything else is built.

Uses the recovered dump only.
"""
import numpy as np

PATH = r"C:\Users\Brent\tig\hypergraph\.bench\instance_dump.bin"


def load(path):
    a = np.fromfile(path, dtype="<u4")
    n = int(a[0]); m = int(a[1]); p = 2
    he_off = a[p:p + m + 1].astype(np.int64); p += m + 1
    npins = int(he_off[m])
    he_nodes = a[p:p + npins].astype(np.int64); p += npins
    wt = a[p:p + n].astype(np.int64); p += n
    part = a[p:p + n].astype(np.int64); p += n
    return n, m, he_off, he_nodes, wt, part


def main():
    n, m, he_off, he_nodes, wt, part = load(PATH)
    k = int(part.max()) + 1
    print(f"n={n} m={m} k={k}")
    print(f"node weights wt: min={wt.min()} max={wt.max()} sum={wt.sum()} distinct={len(np.unique(wt))}")
    print(f"  (if all weights were 1, node counts and weighted load would coincide)")
    print()

    nc = np.bincount(part, minlength=k).astype(np.int64)
    wl = np.bincount(part, weights=wt, minlength=k)
    print("=== NODE COUNTS per part ===")
    print(f"  min={nc.min()} max={nc.max()} avg={n/k:.2f}  1.03x={1.03*n/k:.2f}  "
          f"ceil(1.03x)={int(np.ceil(1.03*n/k))}")
    print(f"  respects 1.03x avg? {nc.max() <= 1.03*n/k}")
    print()
    print("=== WEIGHTED LOAD per part ===")
    print(f"  min={wl.min():.1f} max={wl.max():.1f} avg={wt.sum()/k:.2f}  1.03x={1.03*wt.sum()/k:.2f}  "
          f"ceil(1.03x)={int(np.ceil(1.03*wt.sum()/k))}")
    print(f"  respects 1.03x avg? {wl.max() <= 1.03*wt.sum()/k}")
    print()
    print("=== VERDICT ===")
    if wt.min() == wt.max() == 1:
        print("  weights are all 1 -> the two metrics coincide; the discrepancy is a ROUNDING")
        print("  issue: the cap must be ceil(1.03*avg), not floor.")
    else:
        print("  weights are NOT uniform -> the constraint is on WEIGHTED load (or both).")
    print()
    print("the TIG-valid incumbent is the known-good input; whichever metric it respects")
    print("is the one a probe MUST enforce.")


main()
