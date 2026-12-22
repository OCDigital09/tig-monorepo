# cypher_freud 10k hyperparameter audit

Purpose: record which of the 10k track's ~30 hyperparameters were **tested and how they
behave**, so nobody re-walks them. Every row below was measured on the hard nonce
(nonce 5 at n_h_edges=10000), where the shipped default scores **295,426**.

Method note: the audit found its one real defect by **reading the code**, not by
benchmarking a hypothesis. The `nfull` default had been left at a value that made sense
before the refinement budget grew from 500k to 2M. Look for that shape first:
**a scalar that decides how much work a phase does, sized before the budget grew.**

## Verdicts

| knob | default | tested | verdict |
| --- | --- | --- | --- |
| **`nfull`** | **1 → 4** | 1,2,3,4,6,8 | **MIS-SET — the one real defect.** 4 is an interior optimum: 6 identical, 8 worse (-103) |
| `probe_rounds` | 400 | 400,2k,10k,50k | **sufficient** — 25x longer picks identical candidates; 50k regresses (-207) |
| `cscreen` | 500 | 500,2k,5k | raising it regresses on 6 nonces (mean -258, floor -1,809) |
| `ils_quick_refine` | 70 | 70,700 | raising it regresses (-207) |
| `post_ils_polish` | 300 | 300,3000 | inert |
| `move_limit` | 200,000 | 200k,1M | inert |
| `post_refinement` | 0 | 0,32,64,128 | **inert at every value** — effort=5 disabling it costs nothing |
| `refinement` | 2,000,000 | 50 → 20M | already raised from 500k (measured +18.1% vs 50 rounds); saturated at 2M |
| `ils_iterations` | 6 → **50** | 0,2,6,12,24,50,100,200,500 | **MIS-SET — the second real defect.** Monotone to 50 (295,426 → 295,737), then exactly flat to 500. 6 nonces: mean +248, floor +274, 6/6 improved |
| `ninit` | 8 | — | caps `nfull`; 8 candidates is the supply |

**Untested** (no signal either way): `cinit`, `init_restart_id`, `effort`, `mlanes`,
`mblocks`, `rmulti`, `swap_scale`, `hostflags`, `tiebreak`, `tabu_exec`, `tabu_tenure`,
`gfloor`, `gfilter`, `reheat`, `reheat_temp`, `sched_exp`, `pen_mul`, `rfuse`, `gsort`,
`exact_loop`, `exact_batch_rounds`.

## The surrogate finding (documented so it is not re-tried)

`SUM(lambda-1)` is a **better guide than the true objective** at every site tested. Five
independent changes that gave the surrogate more or different information all made
quality worse:

| change | result |
| --- | --- |
| search objective -> true `SUM[lambda>1]` | **-2.0%** |
| surrogate form -> `SUM(lambda-1)^2` | **-1.14%** |
| candidate selection -> true cut | **-810** on nonce 0 |
| `nfull` 4 -> 8 | **-103** |
| `probe_rounds` 400 -> 50k | **-207** |

Mechanism: penalising multi-part edges also drives lambda down (3->2->1), which benefits
whatever runs next even when it scores slightly worse at that instant. **Do not re-try
these five changes.**

## Landscape observation

Two unrelated knobs (`ils_quick_refine=700` and `probe_rounds=50000`) both land on
**295,219** — an alternative basin that is reachable but **worse** than shipped. Evidence
that the landscape has structure, not that it has headroom.

## `href` on the larger tracks (measured, NOT shipped)

`href` was also measured on 100k and 200k, which default it to 0 like 50k did. It is
**positive on every nonce but roughly a tenth the size** of the 50k effect:

| track | nonces | delta | shipped |
| --- | --- | --- | --- |
| 50k | 6/6 | mean +289 (+0.101%), floor +186 (+0.067%) | **yes** |
| 100k | 4/4 | +55, +82, +54, +11 (mean +50.5, +0.017%) | **no** |
| 200k | 1/1 | +52 (+0.018%) | **no** |

**Not shipped, for two reasons.** The gain is small enough to sit near the commit gate,
and the wall-clock evidence is untrustworthy: the 200k `href=0` arm took **5662s (94 min)**
where every other arm took 255-602s. It is not known whether enabling `href` on the
larger tracks risks that slow path, and a 0.017% gain does not justify shipping against
an unexplained 94-minute outlier. The effect shrinks with instance size because the
tracks' own multi-level and FM refinement scales with them, leaving the host pass
proportionally less to resolve.

## Fuel budget

The platform fuel limit is **5e11 (500 billion) for all TIG challenges**. Measured usage
at 10k: `nfull=1` completes below 1e10, `nfull=4` between 1e10 and 3e10 — **under 6% of
the limit**. The 50k/100k/200k tracks self-impose `hfuel_budget` of 8e9/1e10/1.2e10
(roughly 2% of the limit); that is a deliberate self-limit, not a platform constraint.

**Consequence: fuel is not a binding constraint here.** ~94% of the budget is unspent, so
the limit on further work is whether it *helps*, not whether it is affordable. Every knob
tested so far says more work does not help.

## Scope

**10k only.** The 20k track shares the `nfull` gate and measured a slight regression at
4.6x run time, so its default was left unchanged. The 50k/100k/200k tracks use different
selection code (their own menus, `truncate(4)`, parabolic interpolation) and were **not
audited** — that is the remaining gap.

## The balance-constrained move set (#2) — premise weakened, not closed

The idea: parts sit at cap=142 against an average of ~137 (only ~3.6% slack) while others sit
at 98, and an earlier diagnostic counted `blocked_improving=2217` against
`feasible_improving=0` — so improving moves are refused by the balance gate, and a
feasibility-preserving move family (swap chains, 3-cycles) might unlock them.

**Two variants were already closed by measurement before this:**
- `group_relocate` (move a group from the thinnest part to the thickest) — benchmarked
  **byte-identical: inert**
- `pairable_parts=0` — **no 2-part swap helps**

**A counter was added to the host move executor** (`exec_moves_mirror!`, the
`nodes_in_part_host[target] < max_part_size` gate), counting balance-blocked moves and how
much room exists elsewhere. Results on nonce 5:

| measure | result |
| --- | --- |
| quality parity | **295,737 — unchanged**, so the `room_ok`/`src_ok` refactor is logic-preserving |
| balance-blocked moves seen by the host executor | **fewer than 500** (the counter printed only every 500th, so 0 and 499 are indistinguishable) |

**The discrepancy matters:** the earlier diagnostic counted **2,217** blocked improving
moves; this counter, in a *different* move path, fires **fewer than 500 times**. So the
2,217 came from elsewhere in the pipeline, and the premise "the host refinement is blocked
by balance" is **weaker than stated**.

**Instrument error to avoid repeating:** a progressive printer (`if b % 500 == 0`) cannot
distinguish "zero" from "just under the modulus". **When the question is "how many", print
the FINAL value, not a running one.**

**Next step if revisited:** one build that prints the exact final count and attributes it to
a site — not a move-set implementation on an unpinned number.

## The forced-candidate port to 20k (measured, NOT shipped)

The 10k forced-candidate change was ported to 20k. **It does not transfer.**

| config | nonce 0 | nonce 3 (floor) |
| --- | --- | --- |
| OLD baseline `nfull=1` | 273,053 | 286,762 |
| NEW forced `nfull=1` | **271,138 (-1,915)** | **286,326 (-436)** |
| NEW forced `nfull=5` | 273,215 (+162) | 286,871 (+109) |

**On 20k the forced candidate HURTS on its own (-1,915 / -436)** - the opposite of 10k,
where the same change helped. With more refinements it edges ahead of the old baseline
(+162 mean / +109 floor) but that is inside the noise band on two nonces, and 20k's
spread is much wider than 10k's. It also costs **3.6x** (368s vs 102s).

**Not shipped.** Reasons: 2 nonces is not a validation (10k shipped on 6, and every
single-nonce lead this session either shrank or reversed at 6); +162 is marginal; the cost
is 3.6x; and the mechanism differs from the one being ported, so the 10k result does not
justify it. This is also consistent with the earlier finding that `nfull=4` regressed on
20k - it does not contradict it.

## Forced-candidate diversity on 100k/200k (cost measured, NOT attempted)

The 10k forced-candidate change was considered for 100k and 200k. Two findings closed it
before any patch:

1. **Cost.** A 100k nonce at the shipped default takes **725s (12.1 min)**. A six-nonce
   validation is therefore **~2.4 hours per arm**, and a two-arm comparison ~5 hours. 200k
   is larger (its run did not complete in the same job).
2. **The code is not the same.** 100k has a menu but **no `clusters` and no `nfull`**
   hyperparameter, so the change cannot be tested by override. Its selection is
   `optimistic`-filtered, sorted, then `truncate(4)`, with `best_c = alive.first()` - the
   top of a screen, not a prefix race. Forcing `menu[0]` in would be a different edit with
   a different justification, and the filter exists precisely to keep candidates that could
   still win.

Against that: the 20k result showed the forced candidate **hurts on its own** (-1,915 /
-436) and only recovers a marginal +162 at 3.6x cost. 100k/200k are *further* from 10k, not
closer, and 10k is the smallest instance - where the change worked.

**Not attempted.** Recorded so the cost and the code difference are not rediscovered.
