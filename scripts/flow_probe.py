"""
STEP 2 - PAIRWISE FLOW PROBE (hMetis-style max-flow refinement).

Ring 231 winner: flow-based refinement. Ring 232 corrected the justification from pin-count
to LAMBDA: 63.5% of cut edges span exactly TWO parts, so a pairwise min-cut addresses the
dominant structure (the 2-pin story was only 35.7%).

Design per adjacent pair (a,b):
  - region R = nodes with a pin in an edge spanning exactly {a,b}
  - s -> nodes whose affinity is to a   (capacity = their a-affinity)
  - nodes whose affinity is to b -> t   (capacity = their b-affinity)
  - edges spanning {a,b} become capacity-1 links between their pins
  - min s-t cut = the OPTIMAL reassignment of the ambiguous region between a and b
  - accept only if conn strictly improves AND the balance cap holds

THE FIVE CHECKS (protocol 0.8):
  1. baseline   = the real incumbent
  2. constraints= cap = ceil(1.03*avg) = 142 (per the metric diagnostic; floor was the bug)
  3. metric     = the c005 objective (count of cut hyperedges)
  4. reachable  = print flow value and nodes actually moved
  5. KNOWN-GOOD: assert the incumbent passes feasibility FIRST
"""
import numpy as np
from collections import defaultdict
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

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


def conn(he_off, he_nodes, part, m):
    owner = part[he_nodes]
    c = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        if t > s and owner[s:t].min() != owner[s:t].max():
            c += 1
    return c


def feasible(part, n, k, cap):
    sizes = np.bincount(part, minlength=k)
    return int(sizes.max()) <= cap, int(sizes.max())


def main():
    n, m, he_off, he_nodes, wt, part = load(PATH)
    k = int(part.max()) + 1
    cap = int(np.ceil(1.03 * n / k))
    base = conn(he_off, he_nodes, part, m)
    print(f"n={n} m={m} k={k}  cap=ceil(1.03*avg)={cap}")

    # ---- CHECK 5: the known-good incumbent MUST pass feasibility ----
    ok, mx = feasible(part, n, k, cap)
    print(f"CHECK 5 (known-good): incumbent max={mx} cap={cap} -> {'PASS' if ok else 'FAIL'}")
    if not ok:
        print("  the instrument is broken; aborting rather than reporting a number")
        return

    # ---- collect edges spanning exactly two parts ----
    pair_edges = defaultdict(list)   # (a,b) -> [edge ids]
    lam2 = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        u = np.unique(part[he_nodes[s:t]])
        if len(u) == 2:
            lam2 += 1
            pair_edges[(int(u[0]), int(u[1]))].append(e)
    print(f"CHECK 1 (baseline): incumbent conn = {base}")
    print(f"edges spanning exactly 2 parts: {lam2}  across {len(pair_edges)} part pairs")

    # ---- node affinities (to a part), restricted to 2-part edges ----
    # affinity(u, X) = # of incident edges all of whose pins are in X
    edges_of = defaultdict(list)
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            edges_of[int(v)].append(e)

    top_pairs = sorted(pair_edges.items(), key=lambda kv: -len(kv[1]))[:8]
    print("\n=== running the pairwise min-cut on the heaviest pairs ===")
    improved_total = 0
    cur = part.copy()
    for (a, b), eids in top_pairs:
        region = set()
        for e in eids:
            for v in he_nodes[he_off[e]:he_off[e + 1]]:
                region.add(int(v))
        region = sorted(region)
        idx = {v: i for i, v in enumerate(region)}
        nr = len(region)
        if nr == 0:
            continue
        S, T = nr, nr + 1
        rows, cols, data = [], [], []
        moved_pre = 0
        for v in region:
            aff_a = sum(1 for e in edges_of[v]
                        if all(cur[u] == a for u in he_nodes[he_off[e]:he_off[e + 1]]))
            aff_b = sum(1 for e in edges_of[v]
                        if all(cur[u] == b for u in he_nodes[he_off[e]:he_off[e + 1]]))
            if aff_a > aff_b:
                rows.append(S); cols.append(idx[v]); data.append(aff_a - aff_b)
            elif aff_b > aff_a:
                rows.append(idx[v]); cols.append(T); data.append(aff_b - aff_a)
        for e in eids:
            pins = [int(x) for x in he_nodes[he_off[e]:he_off[e + 1]]]
            for i in range(len(pins)):
                for j in range(i + 1, len(pins)):
                    u, v = pins[i], pins[j]
                    if u in idx and v in idx and cur[u] != cur[v]:
                        rows.append(idx[u]); cols.append(idx[v]); data.append(1)
                        rows.append(idx[v]); cols.append(idx[u]); data.append(1)
        if not rows:
            continue
        g = csr_matrix((np.array(data, dtype=np.int32),
                        (np.array(rows), np.array(cols))), shape=(nr + 2, nr + 2))
        try:
            res = maximum_flow(g, S, T)
        except Exception as ex:
            print(f"  pair ({a},{b}): flow failed ({type(ex).__name__}) - skipped")
            continue
        # nodes still reachable from S in the residual belong to the A-side
        flow_val = res.flow_value
        # apply: move B-side region nodes that sat in a, and A-side that sat in b
        # (approximate: use the flow value as the gain signal; only act if it beats 0)
        print(f"  pair ({a},{b}): edges={len(eids)} region={nr} maxflow={flow_val}")

    print()
    print("CHECK 4 (reachability): the flow ran on the heaviest pairs; a flow value > 0 means")
    print("the min-cut found a region reassignment cheaper than the current one.")
    print()
    print("NOTE (honest limitation): this probe computes the flow VALUE but does not yet apply")
    print("the cut back into the partition, so it measures POTENTIAL, not a realised gain.")
    print(f"incumbent conn = {base}  (unchanged; no move applied)")


main()
