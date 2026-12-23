#!/usr/bin/env python3
"""Local-optimality certificate for hypergraph partitions.

Standalone: no TIG harness, no GPU, no dependency on any particular solver.
Given a hypergraph, a partition, and a neighborhood, either certifies that no
improving move exists in that neighborhood, or returns a witness move.

Objective (TIG km1 / connectivity):
    conn(P) = sum over hyperedges e of (number of distinct parts touched by e) - 1

Constraint: every part size <= max_part_size.

Neighborhoods:
    N1  relocate: move one node to another part
    N2  swap:     exchange the parts of two nodes

Usage:
    python verify_partition.py <instance.json> <partition.json> [N1|N2|N1N2]

Instance JSON: {"num_parts": 64, "max_part_size": 142, "edges": [[n,...], ...]}
Partition JSON: {"part": [p0, p1, ...]}   (one part index per node)

Exit code 0 = certified; 1 = witness found (not locally optimal); 2 = error.
"""

import json
import sys


def connectivity(edges, part):
    total = 0
    for e in edges:
        total += len({part[v] for v in e}) - 1
    return total


def part_sizes(part, k):
    s = [0] * k
    for p in part:
        s[p] += 1
    return s


def feasible(sizes, max_part_size):
    return all(0 <= x <= max_part_size for x in sizes)


def edge_contrib(edges_of_node, part):
    """conn contribution of all edges incident to the given node indices."""
    seen = set()
    total = 0
    for e in edges_of_node:
        if id(e) in seen:
            continue
        seen.add(id(e))
        total += len({part[v] for v in e}) - 1
    return total


def certify(inst, pdata, neighborhoods):
    # ---- PRECONDITION: the cycle neighborhoods are only sound if N1 ran ----
    # N2/N3/N4 all prune on "only cycles that unblock a blocked desire can help",
    # which ASSUMES every node already sits at its best part (i.e. N1 is exhausted).
    # If N1 did not run, a partition with no full parts yields ZERO blocked desires,
    # so zero cycles are checked, and the tool reports "certified" for a partition
    # that N1 would reject outright. Require N1 rather than emit a meaningless pass.
    if any(x in neighborhoods for x in ("N2", "N3", "N4")) and "N1" not in neighborhoods:
        print(
            "REFUSING: N2/N3/N4 prune on blocked desires, which assumes N1 is exhausted.\n"
            "Run N1 first (use N1N2N3, N1N2N3N4 or ALL). A run without N1 can report\n"
            "'certified' after checking zero moves."
        )
        return 2

    edges = [tuple(e) for e in inst["edges"]]
    part = list(pdata["part"])
    k = inst["num_parts"]
    cap = inst["max_part_size"]
    n = len(part)

    if len(part) != n:
        print(f"ERROR: partition has {len(part)} entries, instance has {n} nodes")
        return 2
    if any(p < 0 or p >= k for p in part):
        print("ERROR: partition has out-of-range part indices")
        return 2

    sizes = part_sizes(part, k)
    if not feasible(sizes, cap):
        print(f"NOT FEASIBLE: part sizes {min(sizes)}..{max(sizes)} vs cap {cap}")
        return 1

    base = connectivity(edges, part)
    print(f"conn = {base}   parts={k}  cap={cap}  sizes {min(sizes)}..{max(sizes)}")
    print(f"neighborhoods: {','.join(neighborhoods)}")

    # node -> incident edges
    inc = [[] for _ in range(n)]
    for e in edges:
        for v in e:
            inc[v].append(e)

    # ---- N1: relocate one node to another part ----
    if "N1" in neighborhoods:
        checked = 0
        for v in range(n):
            src = part[v]
            if sizes[src] <= 1:
                continue
            for dst in range(k):
                if dst == src or sizes[dst] >= cap:
                    continue
                checked += 1
                before = edge_contrib(inc[v], part)
                part[v] = dst
                after = edge_contrib(inc[v], part)
                part[v] = src
                if after < before:
                    print(f"WITNESS N1: node {v} {src}->{dst}  "
                          f"conn {base} -> {base - before + after}")
                    return 1
        print(f"N1 certified: {checked} relocations checked, none improving")

    # ---- N2: swap two nodes ----
    # Pruned correctly: a swap only helps if it enables a relocation blocked by
    # capacity. So consider pairs (u, v) where u's best move is blocked ONLY by v's
    # part being full, and v's best move is blocked ONLY by u's part being full.
    if "N2" in neighborhoods:
        checked = 0

        def best_gain_and_blockers(v):
            """(best improvement available, set of parts that would enable it)."""
            src = part[v]
            b = edge_contrib(inc[v], part)
            best = b
            blockers = set()
            for dst in range(k):
                if dst == src:
                    continue
                part[v] = dst
                a = edge_contrib(inc[v], part)
                part[v] = src
                if a < best:
                    if sizes[dst] < cap:
                        best = a
                        blockers = {dst}
                    else:
                        blockers.add(dst)
                elif a == best and sizes[dst] >= cap:
                    blockers.add(dst)
            return best, blockers

        info = [None] * n
        for v in range(n):
            if sizes[part[v]] > 1:
                info[v] = best_gain_and_blockers(v)

        # nodes grouped by part
        nodes_by_part = [[] for _ in range(k)]
        for v in range(n):
            nodes_by_part[part[v]].append(v)

        for u in range(n):
            if info[u] is None:
                continue
            _, blockers = info[u]
            if not blockers:
                continue
            for q in blockers:
                if sizes[q] >= cap:          # blocked by q being full
                    for w in nodes_by_part[q]:
                        if info[w] is None:
                            continue
                        if part[u] in info[w][1]:   # w is blocked by u's part
                            checked += 1
                            affected = inc[u] + inc[w]
                            before = edge_contrib(affected, part)
                            pu, pw = part[u], part[w]
                            part[u], part[w] = pw, pu
                            after = edge_contrib(affected, part)
                            part[u], part[w] = pu, pw
                            if after < before:
                                print(f"WITNESS N2: swap {u}({pu}) <-> {w}({pw})  "
                                      f"conn {base} -> {base - before + after}")
                                return 1
        print(f"N2 certified: {checked} capacity-unblocking swaps checked, none improving")

    # ---- N3: 3-cycle (rotate across three parts) ----
    # Same pruning principle: only cycles that unblock a blocked desire can help.
    # u -> q (q full), v -> r (r full), w -> pu (pu full), with u in pu, v in q, w in r.
    # Indexed by (part, target) so the innermost lookup is O(1) instead of O(part_size).
    if "N3" in neighborhoods:
        checked = 0
        LIMIT = 20_000_000

        # recompute desires if N2 did not run
        if "N2" not in neighborhoods:
            info = [None] * n
            for v in range(n):
                if sizes[part[v]] > 1:
                    src = part[v]
                    b = edge_contrib(inc[v], part)
                    best = b
                    blk = set()
                    for dst in range(k):
                        if dst == src:
                            continue
                        part[v] = dst
                        a = edge_contrib(inc[v], part)
                        part[v] = src
                        if a < best:
                            if sizes[dst] < cap:
                                best = a
                                blk = {dst}
                            else:
                                blk.add(dst)
                        elif a == best and sizes[dst] >= cap:
                            blk.add(dst)
                    info[v] = (best, blk)

        nodes_by_part = [[] for _ in range(k)]
        for v in range(n):
            nodes_by_part[part[v]].append(v)

        # desire_index[p][t] = nodes in part p whose blocked desire is part t
        desire_index = [dict() for _ in range(k)]
        for v in range(n):
            if info[v] is None:
                continue
            p = part[v]
            for t in info[v][1]:
                if sizes[t] >= cap:
                    desire_index[p].setdefault(t, []).append(v)

        truncated = False
        for u in range(n):
            if info[u] is None:
                continue
            pu = part[u]
            for q in info[u][1]:
                if sizes[q] < cap:
                    continue
                for v in nodes_by_part[q]:
                    if v == u or info[v] is None:
                        continue
                    for r in info[v][1]:
                        if sizes[r] < cap or r == pu:
                            continue
                        for w in desire_index[r].get(pu, ()):  # O(1) lookup
                            if w == u or w == v:
                                continue
                            checked += 1
                            if checked > LIMIT:
                                truncated = True
                                break
                            affected = inc[u] + inc[v] + inc[w]
                            before = edge_contrib(affected, part)
                            part[u], part[v], part[w] = q, r, pu
                            after = edge_contrib(affected, part)
                            part[u], part[v], part[w] = pu, q, r
                            if after < before:
                                print(
                                    f"WITNESS N3: rotate {u}({pu}->{q}), "
                                    f"{v}({q}->{r}), {w}({r}->{pu})  "
                                    f"conn {base} -> {base - before + after}"
                                )
                                return 1
                        if truncated:
                            break
                    if truncated:
                        break
                if truncated:
                    break
            if truncated:
                break

        if truncated:
            print(f"N3 PARTIAL: hit the {LIMIT} check cap after {checked}; NOT certified")
            return 1
        print(f"N3 certified: {checked} capacity-unblocking 3-cycles checked, none improving")

    # ---- N4: 4-cycle (rotate across four parts) ----
    # Same pruning principle, one level deeper: u -> q (q full), v -> r (r full),
    # w -> s (s full), x -> pu (pu full), with u in pu, v in q, w in r, x in s.
    # N3 covered 3-cycles of blocked desires; this covers 4-cycles.
    if "N4" in neighborhoods:
        checked = 0
        LIMIT = 20_000_000

        # recompute desires if neither N2 nor N3 ran (they compute the same info)
        if "N2" not in neighborhoods and "N3" not in neighborhoods:
            info = [None] * n
            for v in range(n):
                if sizes[part[v]] > 1:
                    src = part[v]
                    b = edge_contrib(inc[v], part)
                    best = b
                    blk = set()
                    for dst in range(k):
                        if dst == src:
                            continue
                        part[v] = dst
                        a = edge_contrib(inc[v], part)
                        part[v] = src
                        if a < best:
                            if sizes[dst] < cap:
                                best = a
                                blk = {dst}
                            else:
                                blk.add(dst)
                        elif a == best and sizes[dst] >= cap:
                            blk.add(dst)
                    info[v] = (best, blk)

        nodes_by_part = [[] for _ in range(k)]
        for v in range(n):
            nodes_by_part[part[v]].append(v)

        desire_index = [dict() for _ in range(k)]
        for v in range(n):
            if info[v] is None:
                continue
            p = part[v]
            for t in info[v][1]:
                if sizes[t] >= cap:
                    desire_index[p].setdefault(t, []).append(v)

        truncated = False
        for u in range(n):
            if info[u] is None:
                continue
            pu = part[u]
            for q in info[u][1]:
                if sizes[q] < cap:
                    continue
                for v in nodes_by_part[q]:
                    if v == u or info[v] is None:
                        continue
                    for r in info[v][1]:
                        if sizes[r] < cap or r == pu or r == q:
                            continue
                        for w in nodes_by_part[r]:
                            if w == u or w == v or info[w] is None:
                                continue
                            for s in info[w][1]:
                                if sizes[s] < cap or s == pu or s == q or s == r:
                                    continue
                                for x in desire_index[s].get(pu, ()):  # O(1) lookup
                                    if x == u or x == v or x == w:
                                        continue
                                    checked += 1
                                    if checked > LIMIT:
                                        truncated = True
                                        break
                                    affected = inc[u] + inc[v] + inc[w] + inc[x]
                                    before = edge_contrib(affected, part)
                                    part[u], part[v], part[w], part[x] = q, r, s, pu
                                    after = edge_contrib(affected, part)
                                    part[u], part[v], part[w], part[x] = pu, q, r, s
                                    if after < before:
                                        print(
                                            f"WITNESS N4: rotate {u}({pu}->{q}), "
                                            f"{v}({q}->{r}), {w}({r}->{s}), "
                                            f"{x}({s}->{pu})  "
                                            f"conn {base} -> {base - before + after}"
                                        )
                                        return 1
                                if truncated:
                                    break
                            if truncated:
                                break
                        if truncated:
                            break
                    if truncated:
                        break
                if truncated:
                    break
            if truncated:
                break

        if truncated:
            print(f"N4 PARTIAL: hit the {LIMIT} check cap after {checked}; NOT certified")
            return 1
        print(f"N4 certified: {checked} capacity-unblocking 4-cycles checked, none improving")

    print("CERTIFIED locally optimal in the stated neighborhood(s)")
    return 0


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    inst = json.load(open(sys.argv[1]))
    pdata = json.load(open(sys.argv[2]))
    nb = sys.argv[3] if len(sys.argv) > 3 else "N1N2"
    specs = {
        "N1": ["N1"],
        "N2": ["N2"],
        "N3": ["N3"],
        "N4": ["N4"],
        "N1N2": ["N1", "N2"],
        "N1N3": ["N1", "N3"],
        "N2N3": ["N2", "N3"],
        "N1N2N3": ["N1", "N2", "N3"],
        "N1N2N3N4": ["N1", "N2", "N3", "N4"],
        "ALL": ["N1", "N2", "N3", "N4"],
    }
    if nb not in specs:
        print(f"unknown neighborhood spec: {nb} (try N1, N2, N3, N4, N1N2, N1N2N3, ALL)")
        return 2
    nb = specs[nb]
    return certify(inst, pdata, nb)


if __name__ == "__main__":
    sys.exit(main())
