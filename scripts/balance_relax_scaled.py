"""
BALANCE-RELAXING SEARCH - SCALED (all pairs, iterated).

Ring 233 proved the class is alive on 12 of 732 pairs, single pass: conn 7863 -> 7847.
This scales it to ALL pairs and iterates to convergence, to find the REAL number rather than
extrapolating one (projection is the error this campaign keeps punishing).

Mechanism (perception -> relax -> act), unchanged:
  1. candidates = nodes in a whose move to b reduces the GLOBAL conn
  2. if b is at cap, evict the cheapest node from b to ANY part with slack
  3. apply eviction + move only if the GLOBAL conn improves AND balance holds

Speed: per-edge part counters + an O(1) delta formula, rebuilt once per pass.

QUANTITY DISCIPLINE: the result is the GLOBAL conn (all edges), never a local pair gain.
Checks 1-6, CHECK 5 first.
"""
import numpy as np
from collections import defaultdict, Counter
import time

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
    sizes = np.bincount(part, minlength=k).astype(np.int64)
    print(f"n={n} m={m} k={k} cap={cap}", flush=True)
    print(f"CHECK 5 (known-good): max={sizes.max()} cap={cap} -> "
          f"{'PASS' if int(sizes.max())<=cap else 'FAIL'}", flush=True)
    if int(sizes.max()) > cap:
        print("  instrument broken; aborting"); return
    print(f"CHECK 1 (baseline): conn = {base}", flush=True)

    edges_of = defaultdict(list)
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            edges_of[int(v)].append(e)
    edges_of = {v: np.array(es, dtype=np.int64) for v, es in edges_of.items()}

    def build_counters(part):
        cs = []
        for e in range(m):
            cs.append(Counter(part[he_nodes[he_off[e]:he_off[e + 1]]].tolist()))
        return cs

    def delta_move(v, t, part, counters):
        """TRUE global conn delta for moving v to t, over ALL of v's edges."""
        pv = part[v]; d = 0
        for e in edges_of[v]:
            cnt = counters[e]
            was = 1 if len(cnt) > 1 else 0
            nd = len(cnt) + (1 if cnt.get(t, 0) == 0 else 0) - (1 if cnt[pv] == 1 else 0)
            would = 1 if nd > 1 else 0
            d += was - would
        return d

    pair_edges = defaultdict(list)
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        u = np.unique(part[he_nodes[s:t]])
        if len(u) == 2:
            pair_edges[(int(u[0]), int(u[1]))].append(e)
    pairs = sorted(pair_edges.items(), key=lambda kv: -len(kv[1]))
    print(f"pairs to sweep: {len(pairs)}   edges spanning 2 parts: "
          f"{sum(len(v) for _, v in pairs)}", flush=True)

    cur = part.copy()
    cur_conn = base
    t0 = time.time()
    for pss in range(12):
        counters = build_counters(cur)
        applied = 0
        for (a, b), eids in pairs:
            # PERCEIVE
            best = None
            for e in eids:
                for v in he_nodes[he_off[e]:he_off[e + 1]]:
                    v = int(v)
                    if cur[v] != a:
                        continue
                    d = delta_move(v, b, cur, counters)
                    if d > 0 and (best is None or d > best[0]):
                        best = (d, v)
            if best is None:
                continue
            gain, v = best
            # RELAX
            if sizes[b] >= cap:
                slack = np.nonzero(sizes < cap)[0]
                if len(slack) == 0:
                    continue
                ev = None
                for u in np.nonzero(cur == b)[0]:
                    for dest in slack:
                        if dest == b:
                            continue
                        c = -delta_move(int(u), int(dest), cur, counters)
                        if ev is None or c < ev[0]:
                            ev = (c, int(u), int(dest))
                if ev is None or ev[0] >= gain:
                    continue
                cost, u, dest = ev
                # ACT (trial + verify against the TRUE conn)
                old_u, old_v = cur[u], cur[v]
                cur[u] = dest; cur[v] = b
                sizes[old_v] -= 1; sizes[b] += 1
                sizes[old_u] -= 1; sizes[dest] += 1
                new_conn = conn(he_off, he_nodes, cur, m)
                okbal = int(np.bincount(cur, minlength=k).max()) <= cap
                if new_conn < cur_conn and okbal:
                    cur_conn = new_conn; applied += 1
                else:
                    cur[u] = old_u; cur[v] = old_v
                    sizes[old_v] += 1; sizes[b] -= 1
                    sizes[old_u] += 1; sizes[dest] -= 1
            else:
                old_v = cur[v]
                cur[v] = b
                sizes[old_v] -= 1; sizes[b] += 1
                new_conn = conn(he_off, he_nodes, cur, m)
                if new_conn < cur_conn:
                    cur_conn = new_conn; applied += 1
                else:
                    cur[v] = old_v; sizes[old_v] += 1; sizes[b] -= 1
        el = time.time() - t0
        print(f"  pass {pss}: conn={cur_conn}  applied={applied}  ({el:.0f}s)", flush=True)
        if applied == 0:
            break

    fs = np.bincount(cur, minlength=k)
    print()
    print(f"CHECK 3 (metric): conn {base} -> {cur_conn}   (GLOBAL, all edges)")
    print(f"CHECK 4: improvement = {base - cur_conn} ({100.0*(base-cur_conn)/base:.3f}%)")
    print(f"final balance: max={fs.max()} cap={cap} -> "
          f"{'FEASIBLE' if int(fs.max())<=cap else 'INFEASIBLE'}")
    print(f"RESULT: {'IMPROVED' if cur_conn < base else 'no gain'}")


main()
