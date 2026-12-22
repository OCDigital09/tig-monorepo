"""
Heavy-edge coarsening probe on the REAL c005 instance (the recovered dump).

Conjecture Ring 222. Design: HOLD THE REFINER CONSTANT, VARY ONLY THE START.
  A) the real 2M-refined incumbent partition   (the shipped solution)
  B) an independent heavy-edge multilevel construction
Run the SAME bounded CPU refiner on both and compare final conn.
Falsified if B's refined conn is NOT lower than A's.

Why this design: the earlier HU-LNS probe used a random-start FM baseline and passed
6/6, then measured null against the real incumbent. Holding the refiner constant removes
that whole class of error - the only thing that differs is where the search starts.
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
    """c005 objective: number of hyperedges whose pins span more than one part."""
    owner = part[he_nodes]
    cut = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        if t > s and owner[s:t].min() != owner[s:t].max():
            cut += 1
    return cut


def node_edges(n, he_off, he_nodes, m):
    """node -> list of incident edge ids."""
    ne = [[] for _ in range(n)]
    for e in range(m):
        for v in he_nodes[he_off[e]:he_off[e + 1]]:
            ne[v].append(e)
    return ne


def heavy_edge_match(n, he_off, he_nodes, m, rng):
    """One level of heavy-edge matching: pair each unvisited node with the neighbour
    sharing the most hyperedges. Returns (map_old_to_new, new_n)."""
    ne = node_edges(n, he_off, he_nodes, m)
    order = rng.permutation(n)
    mate = -np.ones(n, dtype=np.int64)
    nxt = 0
    for v in order:
        if mate[v] != -1:
            continue
        # count shared edges with each neighbour of v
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


def coarsen_levels(n, he_off, he_nodes, m, rng, levels):
    """Build a coarsening hierarchy. Returns list of (mate, new_n) per level."""
    out = []
    cn, c_off, c_nodes, cm = n, he_off, he_nodes, m
    for _ in range(levels):
        mate, nn = heavy_edge_match(cn, c_off, c_nodes, cm, rng)
        if nn >= cn * 0.9:            # matching too weak to help; stop
            break
        out.append((mate, nn))
        # contract the hypergraph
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
    return out, cn, c_off, c_nodes, cm


def greedy_refine(he_off, he_nodes, part, n, m, k, rounds, rng):
    """A BOUNDED CPU refiner, held constant across both arms: repeatedly move a node to
    the part that most reduces cut edges, accepting only strict improvements."""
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
                    for u in uniq:
                        cnt[u] += 1          # this edge would stop being cut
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


def main():
    rng = np.random.default_rng(12345)
    n, m, he_off, he_nodes, wt, inc = load(PATH)
    k = int(inc.max()) + 1
    print(f"instance: n={n} m={m} k={k} pins={len(he_nodes)}")
    print(f"incumbent conn (as shipped)      = {conn(he_off, he_nodes, inc, m)}")

    # ---- arm A: refine FROM the incumbent (expect: already a fixed point) ----
    A = greedy_refine(he_off, he_nodes, inc.copy(), n, m, k, 6, rng)
    connA = conn(he_off, he_nodes, A, m)
    print(f"arm A  (refine from incumbent)   = {connA}   (delta {connA - conn(he_off, he_nodes, inc, m):+d})")

    # ---- arm B: heavy-edge multilevel start, then the SAME refiner ----
    levels, cn, c_off, c_nodes, cm = coarsen_levels(n, he_off, he_nodes, m, rng, 4)
    print(f"coarsening: {len(levels)} level(s), coarsest n={cn} m={cm}")
    if not levels:
        print("RESULT: coarsening produced no usable level -> probe inconclusive")
        return
    coarse_part = rng.integers(0, k, size=cn)          # fresh start at the coarsest level
    # project coarsest -> finest. `mate` maps THIS level's node -> the NEXT (coarser) level's
    # node, so the finest partition is obtained by successive indexing: cur = cur[mate].
    cur = coarse_part
    for mate, nn in reversed(levels):
        cur = cur[mate]
    B0 = cur
    print(f"arm B  (multilevel start, raw)   = {conn(he_off, he_nodes, B0, m)}")
    B = greedy_refine(he_off, he_nodes, B0.copy(), n, m, k, 6, rng)
    connB = conn(he_off, he_nodes, B, m)
    print(f"arm B  (multilevel + same refine)= {connB}")

    print()
    if connB < connA:
        print(f"RESULT: multilevel start reaches a BETTER basin ({connB} < {connA}) -> probe PASSES")
    else:
        print(f"RESULT: multilevel start does NOT beat the incumbent-refined arm "
              f"({connB} >= {connA}) -> conjecture FALSIFIED")


main()
