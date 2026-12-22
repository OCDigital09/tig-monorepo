"""
PAIRWISE FLOW PROBE v3 - BALANCE-CONSTRAINED (the version hMetis/KaHyPar actually use).

Why v2 failed: the UNCONSTRAINED min-cut's optimum is to move the whole region to one side,
which empties the cut between the pair (gain 128/128) and violates balance. That is the
textbook degenerate solution - it is WHY the real flow refinement is always balance-bounded.

v3 constrains it properly. Rather than a full bounded min-cost flow (heavy), it uses the
standard practical approach: compute the min-cut side, then apply only the PREFIX of the
move that keeps both parts within the cap, ordered by each node's individual cut gain.

QUANTITY DISCIPLINE (learned from 5 artefacts in this line):
  - the flow VALUE is the min-cut CAPACITY (a boundary size, always > 0 when connected)
  - the GAIN is (cut edges between a,b now) - (cut edges after the applied move)
  - only the GAIN is reported as a result; the flow value is printed as a diagnostic only

Five checks; CHECK 5 (known-good input must pass) runs first.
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
        print("  instrument broken; aborting"); return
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

    top_pairs = sorted(pair_edges.items(), key=lambda kv: -len(kv[1]))[:10]
    cur = part.copy()
    total_gain = 0
    print(f"\n=== BALANCE-CONSTRAINED pairwise flow (conn now {base}) ===")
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
            print(f"  pair ({a},{b}): flow failed ({type(ex).__name__})"); continue

        residual = g.toarray() - res.flow
        seen = np.zeros(nr + 2, dtype=bool); stack = [S]; seen[S] = True
        while stack:
            x = stack.pop()
            for y in np.nonzero(residual[x])[0]:
                if not seen[y] and residual[x, y] > 0:
                    seen[y] = True; stack.append(int(y))
        # candidates: T-side region nodes currently in a (flow says they belong with b)
        cand = [region[i] for i in range(nr) if not seen[i] and cur[region[i]] == a]
        if not cand:
            print(f"  pair ({a:>2},{b:>2}): edges={len(eids):>3} region={nr:>3} "
                  f"flow={res.flow_value:>4}  no candidate nodes (diagnostic only)")
            continue

        # per-node individual gain: how many cut edges stop being cut if this node alone moves
        def solo_gain(v):
            gcount = 0
            for e in edges_of[v]:
                s, t = he_off[e], he_off[e + 1]
                pins = cur[he_nodes[s:t]]
                if len(np.unique(pins)) > 1:
                    # would the edge become uncut if v moved to b?
                    trial = pins.copy()
                    trial[he_nodes[s:t] == v] = b
                    if len(np.unique(trial)) == 1:
                        gcount += 1
            return gcount

        cand.sort(key=solo_gain, reverse=True)
        # BALANCE-CONSTRAINED PREFIX: apply only as many as fit within the cap
        trial = cur.copy()
        tsizes = np.bincount(trial, minlength=k).astype(np.int64)
        cur_cut = sum(1 for e in eids if len(np.unique(cur[he_nodes[he_off[e]:he_off[e + 1]]])) > 1)
        applied = 0
        for v in cand:
            if tsizes[b] + 1 <= cap:
                trial[v] = b
                tsizes[a] -= 1; tsizes[b] += 1
                applied += 1
        if applied == 0:
            print(f"  pair ({a:>2},{b:>2}): edges={len(eids):>3} region={nr:>3} "
                  f"flow={res.flow_value:>4}  cap-blocked (no room in part {b})")
            continue
        new_cut = sum(1 for e in eids
                      if len(np.unique(trial[he_nodes[he_off[e]:he_off[e + 1]]])) > 1)
        gain = cur_cut - new_cut
        bal_ok = int(tsizes.max()) <= cap
        print(f"  pair ({a:>2},{b:>2}): edges={len(eids):>3} region={nr:>3} "
              f"flow={res.flow_value:>4}  applied={applied:>3}/{len(cand):>3}  "
              f"GAIN={gain:>3}  balance={'OK' if bal_ok else 'VIOLATES'}")
        if gain > 0 and bal_ok:
            cur = trial
            total_gain += gain

    final_conn = conn(he_off, he_nodes, cur, m)
    fsizes = np.bincount(cur, minlength=k)
    print()
    print(f"CHECK 3 (metric): conn {base} -> {final_conn}   (this is the c005 objective)")
    print(f"CHECK 4: total applied GAIN = {total_gain}")
    print(f"final balance: max={fsizes.max()} cap={cap} -> "
          f"{'FEASIBLE' if int(fsizes.max()) <= cap else 'INFEASIBLE'}")
    if final_conn < base:
        print("RESULT: balance-constrained flow IMPROVED the incumbent -> class is alive")
    else:
        print("RESULT: no feasible positive gain -> the class is a fixed point here")


main()
