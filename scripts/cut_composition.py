"""
Cut-composition analysis on the REAL instance + incumbent (Ring 231 follow-up).

The flow-based winner rests on a factual claim I should MEASURE before building anything:
"with ~5.9 pins/edge, most cut edges are dominated by their 2-pin structure."

If cut edges are mostly 2-pin, a max-flow on the 2-pin subgraph has real leverage.
If they are mostly multi-pin, flow on the 2-pin projection addresses the wrong thing and the
winner's premise fails - cheap to find out, and it gates the build.

Also decomposes: pin-count distribution of CUT edges, lambda (parts spanned), and which
boundary nodes participate in the most cut edges (the targeting question).

Uses the recovered dump only - no harness whose constraints I'd have to trust.
"""
import numpy as np
from collections import Counter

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
    n, m, he_off, he_nodes, wt, inc = load(PATH)
    k = int(inc.max()) + 1
    owner = inc[he_nodes]

    cut_ids, uncut_ids = [], []
    lam = []
    pins_of = []
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        seg = owner[s:t]
        u = np.unique(seg)
        pins_of.append(t - s)
        lam.append(len(u))
        (cut_ids if len(u) > 1 else uncut_ids).append(e)

    pins = np.array(pins_of)
    lam = np.array(lam)
    cut = np.zeros(m, dtype=bool); cut[cut_ids] = True
    print(f"instance n={n} m={m} k={k}")
    print(f"cut edges = {cut.sum()}   uncut = {m - int(cut.sum())}")
    print()
    print("=== PIN-COUNT DISTRIBUTION ===")
    print(f"  all edges : mean={pins.mean():.2f}  min={pins.min()} max={pins.max()}")
    if cut.sum():
        print(f"  CUT edges : mean={pins[cut].mean():.2f}")
    print()
    print("=== THE KEY QUESTION: are cut edges dominated by their 2-pin structure? ===")
    print("  cut edges by pin count:")
    for pc in sorted(set(pins[cut].tolist())):
        c = int(((pins == pc) & cut).sum())
        print(f"    {pc:>2} pins : {c:>6}  ({100.0*c/cut.sum():5.1f}% of the cut)")
    two = int(((pins <= 2) & cut).sum())
    print(f"  -> 2-pin cut edges: {two}/{int(cut.sum())} = {100.0*two/cut.sum():.1f}%")
    print()
    print("=== LAMBDA (parts spanned) for cut edges ===")
    for l in sorted(set(lam[cut].tolist())):
        c = int(((lam == l) & cut).sum())
        print(f"    spans {l} parts : {c:>6}  ({100.0*c/cut.sum():5.1f}%)")
    print()
    print("=== TARGETING: boundary nodes in the most cut edges ===")
    cnt = Counter()
    for e in cut_ids:
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            cnt[int(v)] += 1
    tot = sum(cnt.values())
    print(f"  distinct boundary nodes: {len(cnt)}   total incidences: {tot}")
    for v, c in cnt.most_common(10):
        print(f"    node {v:>5} : in {c:>4} cut edges")
    arr = np.array(sorted(cnt.values(), reverse=True))
    for frac in (0.05, 0.10, 0.20):
        idx = max(1, int(len(arr) * frac))
        print(f"  top {int(frac*100):>2}% of boundary nodes account for "
              f"{100.0*arr[:idx].sum()/tot:5.1f}% of cut-edge incidences")


main()
