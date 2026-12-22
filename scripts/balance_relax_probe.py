"""
BALANCE-RELAXING SEARCH PROBE (the layer's pipeline, now evidence-backed).

Ring 233 finding: the balance-constrained flow probe had 9 of 10 pairs CAP-BLOCKED. The
improving moves exist; there is nowhere to put them. That is the operating layer's measured
gap, now confirmed by two independent lines.

Pipeline (perceive -> relax -> act):
  1. PERCEIVE: for a pair (a,b), find the candidate nodes the flow says want to move into b.
  2. RELAX   : b is at cap, so free room by evicting low-cost nodes from b to a part WITH slack.
  3. ACT     : take the improving move.

Difference from the earlier capacity-freeing chain that measured NULL: that used greedy
eviction and a SINGLE destination. Here candidates are chosen by flow-identified cut gain and
the eviction considers MULTIPLE destinations.

QUANTITY DISCIPLINE (6 artefacts earned this): the number reported as the result is the
GLOBAL conn delta, recomputed over ALL edges - never a local pair gain.

Checks 1-6 from the protocol, with CHECK 5 (known-good input must pass) first.
"""
import numpy as np
from collections import defaultdict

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
    print(f"n={n} m={m} k={k} cap={cap}")
    print(f"CHECK 5 (known-good): max={sizes.max()} cap={cap} -> {'PASS' if int(sizes.max())<=cap else 'FAIL'}")
    if int(sizes.max()) > cap:
        print("  instrument broken; aborting"); return
    print(f"CHECK 1 (baseline): conn = {base}")

    # parts with slack = the destinations for eviction
    slack_parts = [c for c in range(k) if sizes[c] < cap]
    print(f"parts with slack: {len(slack_parts)}/{k}   "
          f"total slack = {int((cap - sizes).clip(min=0).sum())}")

    edges_of = defaultdict(list)
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            edges_of[int(v)].append(e)

    def global_delta_move(v, target, cur):
        """TRUE global conn delta if v moves to target - counts ALL of v's edges."""
        before = 0; after = 0
        for e in edges_of[v]:
            s, t = he_off[e], he_off[e + 1]
            pins = cur[he_nodes[s:t]]
            if len(np.unique(pins)) > 1:
                before += 1
            trial = pins.copy()
            trial[he_nodes[s:t] == v] = target
            if len(np.unique(trial)) > 1:
                after += 1
        return before - after

    pair_edges = defaultdict(list)
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        u = np.unique(part[he_nodes[s:t]])
        if len(u) == 2:
            pair_edges[(int(u[0]), int(u[1]))].append(e)

    cur = part.copy()
    cur_conn = base
    print(f"\n=== balance-relaxing search (conn now {cur_conn}) ===")
    applied_total = 0
    for (a, b), eids in sorted(pair_edges.items(), key=lambda kv: -len(kv[1]))[:12]:
        # PERCEIVE: nodes in a whose move to b reduces the GLOBAL conn
        cands = []
        for e in eids:
            for v in he_nodes[he_off[e]:he_off[e + 1]]:
                v = int(v)
                if cur[v] == a:
                    d = global_delta_move(v, b, cur)
                    if d > 0:
                        cands.append((d, v))
        if not cands:
            continue
        cands.sort(reverse=True)
        gain, v = cands[0]

        # RELAX: if b is at cap, evict the cheapest node from b to a slack part
        if sizes[b] >= cap:
            best_ev = None
            for u in np.nonzero(cur == b)[0]:
                for dest in slack_parts:
                    if dest == b:
                        continue
                    d = global_delta_move(int(u), int(dest), cur)
                    cost = -d
                    if best_ev is None or cost < best_ev[0]:
                        best_ev = (cost, int(u), int(dest))
            if best_ev is None or best_ev[0] >= gain:
                continue
            cost, u, dest = best_ev
            # ACT: apply the eviction, then the improving move
            cur[u] = dest; sizes[b] -= 1; sizes[dest] += 1
            cur[v] = b;    sizes[a] -= 1; sizes[b] += 1
            new_conn = conn(he_off, he_nodes, cur, m)
            delta = cur_conn - new_conn
            ok = int(np.bincount(cur, minlength=k).max()) <= cap
            print(f"  pair ({a:>2},{b:>2}): RELAX evict node {u} -> part {dest} (cost {cost}), "
                  f"then move node {v} (gain {gain})  conn {cur_conn}->{new_conn} "
                  f"({'OK' if ok else 'VIOLATES'})")
            if delta > 0 and ok:
                cur_conn = new_conn
                applied_total += delta
            else:
                cur[u] = b; sizes[b] += 1; sizes[dest] -= 1     # revert
                cur[v] = a; sizes[a] += 1; sizes[b] -= 1
        else:
            cur[v] = b; sizes[a] -= 1; sizes[b] += 1
            new_conn = conn(he_off, he_nodes, cur, m)
            delta = cur_conn - new_conn
            if delta > 0:
                cur_conn = new_conn
                applied_total += delta
                print(f"  pair ({a:>2},{b:>2}): direct move node {v} (gain {gain}) "
                      f"conn {cur_conn + delta}->{cur_conn}")
            else:
                cur[v] = a; sizes[a] += 1; sizes[b] -= 1

    print()
    print(f"CHECK 3 (metric): conn {base} -> {cur_conn}   (GLOBAL, all edges)")
    print(f"CHECK 4: total applied global gain = {applied_total}")
    fs = np.bincount(cur, minlength=k)
    print(f"final balance: max={fs.max()} cap={cap} -> "
          f"{'FEASIBLE' if int(fs.max())<=cap else 'INFEASIBLE'}")
    if cur_conn < base:
        print("RESULT: balance relaxation IMPROVED the incumbent -> pipeline is alive")
    else:
        print("RESULT: no feasible global gain -> pipeline is a fixed point here")


main()
