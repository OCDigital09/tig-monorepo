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
    if "N2" in neighborhoods:
        checked = 0
        nodes_by_part = [[] for _ in range(k)]
        for v in range(n):
            nodes_by_part[part[v]].append(v)
        for a in range(k):
            for b in range(a + 1, k):
                for u in nodes_by_part[a]:
                    for w in nodes_by_part[b]:
                        checked += 1
                        affected = set(map(id, inc[u])) | set(map(id, inc[w]))
                        before = edge_contrib([e for e in inc[u] + inc[w]], part)
                        pu, pw = part[u], part[w]
                        part[u], part[w] = pw, pu
                        after = edge_contrib([e for e in inc[u] + inc[w]], part)
                        part[u], part[w] = pu, pw
                        if after < before:
                            print(f"WITNESS N2: swap {u}({pu}) <-> {w}({pw})  "
                                  f"conn {base} -> {base - before + after}")
                            return 1
        print(f"N2 certified: {checked} swaps checked, none improving")

    print("CERTIFIED locally optimal in the stated neighborhood(s)")
    return 0


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    inst = json.load(open(sys.argv[1]))
    pdata = json.load(open(sys.argv[2]))
    nb = sys.argv[3] if len(sys.argv) > 3 else "N1N2"
    if nb == "N1N2":
        nb = ["N1", "N2"]
    elif nb == "N1":
        nb = ["N1"]
    elif nb == "N2":
        nb = ["N2"]
    else:
        print(f"unknown neighborhood spec: {nb}")
        return 2
    return certify(inst, pdata, nb)


if __name__ == "__main__":
    sys.exit(main())
