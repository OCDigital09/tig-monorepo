"""
PROPER multilevel probe v2 - the missing piece from v1.

v1 (Ring 222, falsified) tested a CRUDE multilevel: a RANDOM coarsest-level partition plus a
SINGLE final refine, with no refinement on the way up. That is not the KaHyPar construction.

v2 adds the two things that actually give the family its strength:
  1. a real INITIAL partition at the coarsest level (greedy best-part), not random
  2. REFINEMENT AT EVERY UNCOARSENING LEVEL (refine -> uncoarsen -> refine -> ... -> refine)

Everything else is held identical to v1: same instance, same constant refiner, same metric,
so the numbers are directly comparable to:
    incumbent (unweighted cut) = 7863
    v1 random-coarsest start   = 9324
Conjecture: the proper construction reaches a basin at least as good as the incumbent.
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


def conn(he_off, he_nodes, part, m):
    owner = part[he_nodes]
    cut = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        if t > s and owner[s:t].min() != owner[s:t].max():
            cut += 1
    return cut


def node_edges(n, he_off, he_nodes, m):
    ne = [[] for _ in range(n)]
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            ne[v].append(e)
    return ne


def heavy_edge_match(n, he_off, he_nodes, m, rng):
    ne = node_edges(n, he_off, he_nodes, m)
    mate = -np.ones(n, dtype=np.int64)
    nxt = 0
    for v in rng.permutation(n):
        if mate[v] != -1:
            continue
        cnt = {}
        for e in ne[v]:
            for u in he_nodes[he_off[e]:he_off[e + 1]]:
                if u != v:
                    cnt[u] = cnt.get(u, 0) + 1
        best, bw = -1, 0
        for u, w in cnt.items():
            if mate[u] == -1 and w > bw:
                best, bw = u, w
        mate[v] = nxt
        if best != -1:
            mate[best] = nxt
        nxt += 1
    return mate, nxt


def greedy_refine(he_off, he_nodes, part, n, m, k, rounds, rng, ne=None):
    """Constant refiner (same as v1): move a node to the part that stops the most cut edges."""
    if ne is None:
        ne = node_edges(n, he_off, he_nodes, m)
    for _ in range(rounds):
        moved = 0
        for v in rng.permutation(n):
            cur = part[v]
            cnt = np.zeros(k, dtype=np.int64)
            for e in ne[v]:
                s, t = he_off[e], he_off[e + 1]
                seg = part[he_nodes[s:t]]
                uniq = np.unique(seg)
                if len(uniq) == 1 and uniq[0] == cur:
                    cnt[uniq[0]] += 1
            best, bg = cur, 0
            for c in range(k):
                if c != cur and cnt[c] > bg:
                    best, bg = c, cnt[c]
            if bg > 0:
                part[v] = best
                moved += 1
        if moved == 0:
            break
    return part


def greedy_initial(he_off, he_nodes, n, m, k, rng):
    """A REAL initial partition at the coarsest level: assign each node to the part that
    stops the most of its incident edges (not random)."""
    ne = node_edges(n, he_off, he_nodes, m)
    part = rng.integers(0, k, size=n)
    counts = np.zeros(k, dtype=np.int64)
    for v in range(n):
        counts[:] = 0
        for e in ne[v]:
            s, t = he_off[e], he_off[e + 1]
            for u in he_nodes[s:t]:
                if u != v:
                    counts[part[u]] += 1
        part[v] = int(np.argmax(counts))
    return part


def build_hierarchy(n, he_off, he_nodes, m, rng, levels):
    """Coarsen and REMEMBER each level's hypergraph so we can refine on the way up."""
    snap = [(n, he_off, he_nodes, m)]
    maps = []
    cn, c_off, c_nodes, cm = n, he_off, he_nodes, m
    for _ in range(levels):
        mate, nn = heavy_edge_match(cn, c_off, c_nodes, cm, rng)
        if nn >= cn * 0.9:
            break
        maps.append(mate)
        new_off = [0]
        new_nodes = []
        for e in range(cm):
            seg = c_nodes[c_off[e]:c_off[e + 1]]
            for x in np.unique(mate[seg]):
                new_nodes.append(int(x))
            new_off.append(len(new_nodes))
        c_off = np.array(new_off, dtype=np.int64)
        c_nodes = np.array(new_nodes, dtype=np.int64)
        cm = len(new_off) - 1
        cn = nn
        snap.append((cn, c_off, c_nodes, cm))
    return snap, maps


def main():
    rng = np.random.default_rng(12345)
    n, m, he_off, he_nodes, wt, inc = load(PATH)
    k = int(inc.max()) + 1
    base = conn(he_off, he_nodes, inc, m)
    print(f"instance: n={n} m={m} k={k} pins={len(he_nodes)}")
    print(f"incumbent (unweighted cut)        = {base}")
    print(f"v1 random-coarsest start          = 9324  (crude, no per-level refine)")

    snap, maps = build_hierarchy(n, he_off, he_nodes, m, rng, 4)
    print(f"hierarchy: {len(maps)} level(s), coarsest n={snap[-1][0]}")
    if not maps:
        print("RESULT: no usable level -> inconclusive")
        return

    # 1) REAL initial partition at the coarsest level
    cn, c_off, c_nodes, cm = snap[-1]
    cur = greedy_initial(c_off, c_nodes, cn, cm, k, rng)
    print(f"coarsest initial (greedy, raw)    = {conn(c_off, c_nodes, cur, cm)} (on the coarse graph)")

    # 2) UNCOARSEN, REFINING AT EVERY LEVEL (the piece v1 was missing)
    for lvl in range(len(maps) - 1, -1, -1):
        mate = maps[lvl]
        cur = cur[mate]                       # project down to this level's node set
        ln, l_off, l_nodes, lm = snap[lvl]
        cur = greedy_refine(l_off, l_nodes, cur, ln, lm, k, 3, rng)
        print(f"  after refining at level {lvl} (n={ln}): conn={conn(l_off, l_nodes, cur, lm)}")

    final = conn(he_off, he_nodes, cur, m)
    print()
    print(f"v2 PROPER multilevel (final)      = {final}")

    # ---- FEASIBILITY CHECK (the probe MUST enforce the problem's rules) ----
    # c005 is a BALANCED k-way partition: every part <= ~1.03x the average size.
    sizes = np.bincount(cur, minlength=k)
    avg = n / k
    print()
    print("FEASIBILITY (the balance constraint the probe must respect):")
    print(f"  parts used : {int((sizes > 0).sum())} / {k}")
    print(f"  part sizes : min={sizes.min()}  max={sizes.max()}  avg={avg:.1f}")
    print(f"  cap (1.03x): {1.03 * avg:.1f}")
    if sizes.max() <= 1.03 * avg:
        print("  -> FEASIBLE (balanced); the conn number is meaningful")
    else:
        print("  -> *** INFEASIBLE ***: parts exceed the cap, so the low conn is an")
        print("     artefact of an unbalanced partition, NOT a real gain.")

    print()
    print(f"incumbent                         = {base}")
    if final <= base and sizes.max() <= 1.03 * avg:
        print(f"RESULT: proper multilevel reaches a better basin AND is feasible -> PASSES")
    else:
        print(f"RESULT: v2 is either worse ({final} > {base}) or INFEASIBLE -> not a valid pass")


main()
