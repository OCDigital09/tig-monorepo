"""Capacity-cost probe (Ring 256).

Question: how much does the BALANCE CAP actually cost?

The cap is the only constraint MEASURED to block moves (blocked_improving=2217).
Lagrangian relaxation of it is the leading untested candidate. Before building that
in Rust, measure the headroom: solve the SAME local search with and without the cap.

  capped   -> must reproduce a near-incumbent cut (POSITIVE CONTROL: proves the
              search itself works and that the incumbent is a capped local optimum)
  uncapped -> the balance-free optimum; (capped - uncapped) is the cap's true cost

If the cost is ~0, Lagrangian has no headroom and the lead is closed. If it is
material, the cap is worth attacking.
"""
import numpy as np

PATH = r"C:\Users\Brent\tig\hypergraph\.bench\instance_dump.STALE.bin"


def load(path):
    a = np.fromfile(path, dtype="<u4")
    n = int(a[0]); m = int(a[1]); p = 2
    he_off = a[p:p + m + 1].astype(np.int64); p += m + 1
    npins = int(he_off[m])
    he_nodes = a[p:p + npins].astype(np.int64); p += npins
    wt = a[p:p + n].astype(np.int64); p += n
    part = a[p:p + n].astype(np.int64); p += n
    return n, m, he_off, he_nodes, wt, part


def cut_count(he_off, he_nodes, part, m):
    owner = part[he_nodes]
    c = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        if t > s and owner[s:t].min() != owner[s:t].max():
            c += 1
    return c


def build_node_edges(n, m, he_off, he_nodes):
    """node -> list of incident edge ids"""
    cnt = np.zeros(n, dtype=np.int64)
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        cnt[he_nodes[s:t]] += 1
    off = np.zeros(n + 1, dtype=np.int64)
    np.cumsum(cnt, out=off[1:])
    edges = np.zeros(int(off[-1]), dtype=np.int64)
    fill = off[:-1].copy()
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        for v in he_nodes[s:t]:
            edges[fill[v]] = e
            fill[v] += 1
    return off, edges


def local_search(n, m, k, he_off, he_nodes, part, cap, nd_off, nd_edges, max_passes=40):
    """Greedy single-node descent, vectorised over target parts. cap=None -> uncapped."""
    pc = np.zeros((m, k), dtype=np.int32)
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        np.add.at(pc[e], part[he_nodes[s:t]], 1)
    sizes = np.bincount(part, minlength=k).astype(np.int64)
    cut = cut_count(he_off, he_nodes, part, m)
    part = part.copy()
    for _ in range(max_passes):
        moved = 0
        for v in range(n):
            a = part[v]
            if sizes[a] <= 1:
                continue
            lo, hi = nd_off[v], nd_off[v + 1]
            if hi <= lo:
                continue
            inc = nd_edges[lo:hi]
            leave = int(np.count_nonzero(pc[inc, a] == 1))
            enter = np.count_nonzero(pc[inc, :] == 0, axis=0)      # vector over all parts
            gain = leave - enter
            gain[a] = 0
            if cap is not None:
                gain[(sizes + 1) > cap] = 0
            b = int(gain.argmax())
            if gain[b] > 0:
                np.add.at(pc, (inc, a), -1)
                np.add.at(pc, (inc, b), 1)
                part[v] = b
                sizes[a] -= 1; sizes[b] += 1
                cut -= int(gain[b])
                moved += 1
        if moved == 0:
            break
    return cut, part, sizes


def main():
    n, m, he_off, he_nodes, wt, part = load(PATH)
    k = int(part.max()) + 1
    cap = int(np.ceil(1.03 * n / k))
    start = cut_count(he_off, he_nodes, part, m)
    print(f"instance: n={n} m={m} k={k} cap={cap}")
    print(f"dump incumbent cut = {start}")

    nd_off, nd_edges = build_node_edges(n, m, he_off, he_nodes)

    c_cut, c_part, c_sizes = local_search(n, m, k, he_off, he_nodes, part, cap, nd_off, nd_edges)
    feas = bool((c_sizes >= 1).all() and (c_sizes <= cap).all())
    print(f"CAPPED   descent -> cut {c_cut}  feasible={feas}  min={c_sizes.min()} max={c_sizes.max()}")

    u_cut, u_part, u_sizes = local_search(n, m, k, he_off, he_nodes, part, None, nd_off, nd_edges)
    print(f"UNCAPPED descent -> cut {u_cut}  min={u_sizes.min()} max={u_sizes.max()}")

    print()
    print(f"CAP COST = {c_cut - u_cut}  ({(c_cut - u_cut) / c_cut * 100:.2f}% of the capped cut)")
    print("interpretation: 0 -> cap costs nothing, Lagrangian has no headroom")
    print("                large -> cap is worth attacking")


main()
