"""
Multilevel probe v3 - with the BALANCE CONSTRAINT ENFORCED.

v1 (crude)  : random coarsest start, no per-level refine            -> falsified (9324)
v2 (proper) : real initial + per-level refine, NO BALANCE ENFORCED  -> RETIRED (2568 was
              an artefact: 3/64 parts used, max 6971 vs a cap of 141)

THE LESSON BEING APPLIED: a probe must enforce the problem's CONSTRAINTS, not just measure
its objective. c005 is a BALANCED k-way partition: every part <= 1.03 x average size.

v3 enforces the cap in BOTH the initial partition and the refiner (a move is rejected if it
would push the target part over the cap). Same instance, same metric, same constant refiner.

Bar: the incumbent, measured feasible, unweighted cut = 7863.
"""
import numpy as np

PATH = r"C:\Users\Brent\tig\hypergraph\.bench\instance_dump.bin"
K_BAL = 1.03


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


def balanced_refine(he_off, he_nodes, part, n, m, k, rounds, rng, ne=None, cap=None):
    """Constant refiner, now CAP-AWARE: a node moves only if the target part stays <= cap."""
    if ne is None:
        ne = node_edges(n, he_off, he_nodes, m)
    if cap is None:
        cap = int(np.floor(K_BAL * n / k))
    sizes = np.bincount(part, minlength=k).astype(np.int64)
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
                if c != cur and cnt[c] > bg and sizes[c] + 1 <= cap:
                    best, bg = c, cnt[c]
            if bg > 0:
                part[v] = best
                sizes[cur] -= 1
                sizes[best] += 1
                moved += 1
        if moved == 0:
            break
    return part, sizes


def balanced_initial(n, m, k, rng, cap):
    """A FEASIBLE starting partition: round-robin to the emptiest parts, respecting the cap."""
    part = np.zeros(n, dtype=np.int64)
    sizes = np.zeros(k, dtype=np.int64)
    for v in range(n):
        for c in range(k):
            if sizes[c] < cap:
                part[v] = c
                sizes[c] += 1
                break
    return part, sizes


def build_hierarchy(n, he_off, he_nodes, m, rng, levels):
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


def report_feasible(part, n, k, label):
    sizes = np.bincount(part, minlength=k)
    avg = n / k
    cap = K_BAL * avg
    ok = sizes.max() <= cap
    print(f"  {label}: parts={int((sizes>0).sum())}/{k} min={sizes.min()} max={sizes.max()} "
          f"cap={cap:.1f} -> {'FEASIBLE' if ok else 'INFEASIBLE'}")
    return ok


def main():
    rng = np.random.default_rng(12345)
    n, m, he_off, he_nodes, wt, inc = load(PATH)
    k = int(inc.max()) + 1
    base = conn(he_off, he_nodes, inc, m)
    print(f"instance: n={n} m={m} k={k} pins={len(he_nodes)}")
    print(f"incumbent (unweighted cut)        = {base}")
    report_feasible(inc, n, k, "incumbent")

    cap = int(np.floor(K_BAL * n / k))
    print(f"\ncap enforced = floor(1.03 * {n}/{k}) = {cap}")

    snap, maps = build_hierarchy(n, he_off, he_nodes, m, rng, 4)
    print(f"hierarchy: {len(maps)} level(s), coarsest n={snap[-1][0]}")
    if not maps:
        print("RESULT: no usable level -> inconclusive")
        return

    # feasible initial at the coarsest level
    cn, c_off, c_nodes, cm = snap[-1]
    ccap = int(np.floor(K_BAL * cn / k))
    cur, _ = balanced_initial(cn, cm, k, rng, ccap)
    print(f"coarsest initial (balanced, raw)  = {conn(c_off, c_nodes, cur, cm)} on n={cn}")

    # uncoarsen, refining at every level, CAP ENFORCED at every level
    for lvl in range(len(maps) - 1, -1, -1):
        mate = maps[lvl]
        cur = cur[mate]
        ln, l_off, l_nodes, lm = snap[lvl]
        lcap = int(np.floor(K_BAL * ln / k))
        cur, _ = balanced_refine(l_off, l_nodes, cur, ln, lm, k, 3, rng, cap=lcap)
        print(f"  level {lvl} (n={ln}): conn={conn(l_off, l_nodes, cur, lm)}")

    final = conn(he_off, he_nodes, cur, m)
    print()
    print(f"v3 PROPER+BALANCED multilevel     = {final}")
    ok = report_feasible(cur, n, k, "v3 final")
    print(f"incumbent                         = {base}")
    if final < base and ok:
        print("RESULT: proper multilevel reaches a BETTER basin AND is FEASIBLE -> family alive")
    elif ok:
        print("RESULT: feasible but not better -> family disfavoured on this instance")
    else:
        print("RESULT: INFEASIBLE again -> probe still invalid")


main()
