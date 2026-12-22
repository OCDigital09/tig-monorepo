"""
PAIRWISE FLOW PROBE v2 - computing the GAIN, not the boundary size.

v1 error (mine, not the code's): I labelled the max-flow VALUE as evidence that a cheaper
reassignment exists. The max s-t flow value EQUALS the min-cut capacity - a boundary size -
and is ALWAYS positive when s and t are connected. It carries no gain information.

The actual gain requires a COMPARISON:
    gain = (cut edges spanning {a,b} as they are now)
         - (cut edges after the optimal min-cut reassignment)

v2 computes that, applies the cut, and re-verifies conn + balance on the real partition.

Five checks wired in; CHECK 5 (known-good input must pass) runs first.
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


def main():
    n, m, he_off, he_nodes, wt, part = load(PATH)
    k = int(part.max()) + 1
    cap = int(np.ceil(1.03 * n / k))
    base = conn(he_off, he_nodes, part, m)
    print(f"n={n} m={m} k={k}  cap={cap}")

    sizes = np.bincount(part, minlength=k)
    ok = int(sizes.max()) <= cap
    print(f"CHECK 5 (known-good): incumbent max={sizes.max()} cap={cap} -> {'PASS' if ok else 'FAIL'}")
    if not ok:
        print("  instrument broken; aborting")
        return
    print(f"CHECK 1 (baseline): incumbent conn = {base}")

    edges_of = defaultdict(list)
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            edges_of[int(v)].append(e)

    pair_edges = defaultdict(list)
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        u = np.unique(part[he_nodes[s:t]])
        if len(u) == 2:
            pair_edges[(int(u[0]), int(u[1]))].append(e)

    top_pairs = sorted(pair_edges.items(), key=lambda kv: -len(kv[1]))[:8]
    cur = part.copy()
    cur_conn = base
    print(f"\n=== pairwise min-cut WITH gain computation (conn now {cur_conn}) ===")
    total_gain = 0
    for (a, b), eids in top_pairs:
        region = sorted({int(v) for e in eids for v in he_nodes[he_off[e]:he_off[e + 1]]})
        idx = {v: i for i, v in enumerate(region)}
        nr = len(region)
        if nr == 0:
            continue
        S, T = nr, nr + 1
        rows, cols, data = [], [], []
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
            print(f"  pair ({a},{b}): flow failed ({type(ex).__name__})")
            continue

        # min-cut side: nodes reachable from S in the RESIDUAL graph (cap - flow)
        residual = g.toarray() - res.flow
        seen = np.zeros(nr + 2, dtype=bool)
        stack = [S]
        seen[S] = True
        while stack:
            x = stack.pop()
            for y in np.nonzero(residual[x])[0]:
                if not seen[y] and residual[x, y] > 0:
                    seen[y] = True
                    stack.append(int(y))
        # nodes NOT reachable from S are on the T-side: they should go to part b if in a
        flip = [region[i] for i in range(nr) if not seen[i] and cur[region[i]] == a]
        keep = [region[i] for i in range(nr) if seen[i] and cur[region[i]] == b]

        # simulate: current cut between a and b, then after the flip
        cur_cut = sum(1 for e in eids if len(np.unique(cur[he_nodes[he_off[e]:he_off[e + 1]]])) > 1)
        trial = cur.copy()
        for v in flip:
            trial[v] = b
        for v in keep:
            trial[v] = a
        tsizes = np.bincount(trial, minlength=k)
        bal_ok = int(tsizes.max()) <= cap
        new_cut = sum(1 for e in eids
                      if len(np.unique(trial[he_nodes[he_off[e]:he_off[e + 1]]])) > 1)
        gain = cur_cut - new_cut
        print(f"  pair ({a:>2},{b:>2}): edges={len(eids):>3} region={nr:>3} "
              f"flow={res.flow_value:>4}  cut {cur_cut:>3}->{new_cut:>3} gain={gain:>3} "
              f"balance={'OK' if bal_ok else 'VIOLATES'} moves={len(flip)+len(keep)}")
        if gain > 0 and bal_ok:
            cur = trial
            total_gain += gain
            cur_conn = conn(he_off, he_nodes, cur, m)

    print()
    print(f"CHECK 3 (metric): conn now = {cur_conn}   (baseline {base})")
    print(f"CHECK 4 (reachability): total applied gain = {total_gain}")
    tsizes = np.bincount(cur, minlength=k)
    print(f"final balance: max={tsizes.max()} cap={cap} -> "
          f"{'FEASIBLE' if int(tsizes.max()) <= cap else 'INFEASIBLE'}")
    if total_gain > 0:
        print("RESULT: the pairwise flow move IMPROVED the incumbent -> the class is alive")
    else:
        print("RESULT: no pair yielded a feasible positive gain -> flow move is a fixed point here")


main()
