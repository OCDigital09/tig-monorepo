# A certified local-optimality verifier, demonstrated on the TIG leader

`tools/verify_partition.py` — standalone, 417 lines, **no GPU, no TIG harness, no
dependency on this solver.** Given a hypergraph, a partition and a neighborhood, it
either **certifies that no improving move exists** or **returns a witness move**.

This document records the demonstration that makes it an artifact rather than a tool:
running it on **a competitor's output**.

## What it certifies

Objective (TIG km1 / connectivity):

    conn(P) = sum over hyperedges e of (|distinct parts touched by e| - 1)

Constraint: every part size <= `max_part_size`.

Neighborhoods:

| | move | note |
|---|---|---|
| **N1** | relocate one node | |
| **N2** | swap two nodes | only *capacity-unblocking* swaps can help |
| **N3** | 3-cycle | same pruning |
| **N4** | 4-cycle | same pruning |

**N2/N3/N4 prune on blocked desires, which assumes N1 is exhausted.** The verifier
therefore **refuses to run N3 or N4 without N1**:

    REFUSING: N2/N3/N4 prune on blocked desires, which assumes N1 is exhausted.
    Run N1 first (use N1N2N3, N1N2N3N4 or ALL). A run without N1 can report
    'certified' after checking zero moves.

A verifier that can be tricked into certifying nothing is worse than no verifier.
This refusal is the property that makes the certificate meaningful.

## The demonstration

**Subject:** `hypergraph/mica_clintonite` — the then-current leader on TIG c005.
**Instance:** 10k nonce 0, seed `rand_hash` (identical for both algorithms, since the
instance is generated from `(track, nonce, seed)`, not from the algorithm).

How the leader's partition was obtained:

1. clone `hypergraph/mica_clintonite` (read-only)
2. port `KEEP_SOLUTIONS=<dir>` into its harness so each nonce's solution survives
3. build it (`.so` 16,819,016 bytes) **and its PTX** (3,139,555 bytes — the runtime
   panics `PTX file is required for GPU challenges` at `tig-runtime/src/main.rs:330`
   without it; `build_so_lf` emits only the `.so`)
4. run it on 10k nonce 0 — `fuel_consumed` 71,513,181,730
5. decode its solution: `sol["solution"]` is a JSON string -> base64 -> gzip ->
   **raw `u32` little-endian array whose first `u32` is the node count**, so the
   partition is the **last n** values (not the first)

### Result

    conn = 13154   parts=64  cap=142  sizes 120..142   over_cap=0 (feasible)

    N1 certified:  483,321 relocations checked,              none improving
    N2 certified:      736 capacity-unblocking swaps checked, none improving
    N3 certified:   10,158 capacity-unblocking 3-cycles,     none improving
    N4 certified:   61,248 capacity-unblocking 4-cycles,     none improving

    CERTIFIED locally optimal in N1+N2+N3+N4        (exit 0)

### Same instance, both algorithms

| | connectivity |
|---|---|
| **leader `mica_clintonite`** | **13,154** |
| **`cypher_freud` (ours)** | **13,023** |
| **delta** | **-131 in our favour** |

Both figures independently recomputed by the verifier's own objective function, not
taken from either solver's self-report.

## Caveats, stated

- The leader was run with `null` hyperparameters, i.e. its defaults. **13,154 may be
  weaker than its submitted configuration**, so the -131 delta is a fact about *this
  configuration*, not necessarily about its best.
- The **certificate** is a property of the partition itself and does not depend on
  that: any partition can be certified or refuted on its own merits.
- N1-N4 is the certified neighborhood. **It is not a global optimality proof** — a
  partition can be locally optimal in all four and still be improvable by a move
  outside them. The open-path (non-cyclic) class was tested separately and found
  to contain no improving move on our own incumbent.

## Using it on any output

    python tools/verify_partition.py <instance.json> <partition.json> [N1N2N3N4]

    instance.json   {"num_parts": 64, "max_part_size": 142, "edges": [[n,...], ...]}
    partition.json  {"part": [p0, p1, ...]}      # one part index per node

    exit 0 = certified locally optimal
    exit 1 = witness found (not locally optimal)
    exit 2 = error
