# c005 Innovation Candidates — fork ranking (Ring 245, brightness 242.5, PoQ 95.1%)

Saved for reference. Ranked by chronosynaptic collapse on 2026-12-16.

| # | design | brightness | status |
|---|---|---|---|
| **1** | **Multi-resolution Louvain starts** — attack the CONSTRUCTION | **242.5** | building |
| **2** | **Protein folding — multi-scale fragment assembly** | **235.8** | building (folded into #1) |
| 3= | Slime mould / Physarum — reinforce flow-carrying paths, decay the rest | 230.0 | candidate |
| 3= | Immune system — clonal selection on the *construction operator* | 230.0 | candidate |
| 5 | Annealing metallurgy — the start's thermal history, not the search's | 225.0 | candidate |
| 6 | Resolve the measurement contradiction first | 224.2 | **DONE** (see below) |
| 7 | Accept the incumbent and stop | 217.5 | fallback |

## The highest-leverage decision point

Measured evidence that the **construction** is where leverage lives:
- construction determines **~82%** of quality (235,481 of 287,594) — **BUT see the contradiction below**
- the descent adds 18.1% and is **saturated** (5M rounds nets zero at 2.5x fuel)
- the output is a **true single-node local optimum** (`feasible_improving = 0`)
- the balance cap is **binding but structurally unrelaxable** (`pairable_parts = 0`)
- **every mechanism aimed at the descent returned exactly zero** (3 built, 3 reverted)

Independent support for the construction being decisive: two different starts left a
**1,461-point gap** that the same refiner could not close.

## Cross-discipline transfers (what the fork surfaced)

- **Protein folding (best transfer):** structure prediction broke open by assembling from a
  **library of local fragments** instead of optimising from scratch. Analogue: communities
  have recurring local shapes — build a library of good local cluster shapes (from other
  nonces, or this instance at other resolutions) and ASSEMBLE a start from it.
- **Physarum:** reinforce structure that carries flow, let the rest decay — a global
  self-organising relaxation. Naturally targets the measured concentration (top 5% of
  boundary nodes carry 40.8% of cut incidences).
- **Clonal selection:** select on the CONSTRUCTION OPERATOR, not the solution; mutation rate
  shrinks as quality improves.
- **Annealing:** apply the thermal history to the START, not the temper — hot and coarse
  first, cold and precise last. Reuses existing machinery in the opposite order.

## POST-GREP STATUS (protocol 0.13 — grep before scoring)

| # | design | brightness | **ALREADY IN THE CODE?** |
|---|---|---|---|
| **1** | Multi-resolution Louvain starts | 242.5 | **YES — `for &c_count in &menu` (line 1873), screened, raced, best kept** |
| **2** | Fragment / elite library | 235.8 | **YES — `elite_scores` + `elite_flat_host` (line 3502)** |
| 3 | Physarum — reinforce flow, decay the rest | 230.0 | **NO — the only genuinely novel mechanism left** |
| 4 | Clonal selection on the construction operator | 230.0 | PARTIAL — `perturb_guided_device` exists; operator-level selection does not |
| 5 | Annealing — thermal history of the START | 225.0 | PARTIAL — the phases exist; thermal ordering of the start does not |

**The solver already implements:** Louvain construction, multi-resolution menu + screening,
cluster-start racing, Fiduccia-Mattheyses polish, an ejection phase, a swap phase, guided
perturbation, an exact/budgeted phase, an elite pool, and host-side refinement.

**Conclusion: this is a comprehensively built solver.** The fork proposed mechanisms for a
solver it had never read, and the top two were already implemented (artefacts #11/#12).
The fork's real output was the cross-discipline CATEGORIES, not the specific candidates —
and only #3 survives a grep.

**Standing recommendation:** the evidence says the solver is comprehensive and at a measured
local optimum (true single-node optimum; cap binding but structurally unrelaxable). Further
cycles are speculative; #3 is the only untested mechanism with a genuinely different dynamics.

## THE CONTRADICTION (Ring 246 — RESOLVED)

Two measurements disagreed by ~100x about the same thing:

| measurement | value |
|---|---|
| nonce-3 diagnostic: construction -> final connectivity | 13,035 -> 13,025 = **-10** |
| refinement test: refinement=50 -> 2,000,000 | 235,481 -> 287,594 = **+18.1%** |

**RESOLUTION:** the nonce-3 diagnostic recorded `best_connectivity` — the solver's INTERNAL
connectivity metric. The scored quantity is TIG quality. Working the arithmetic:
`quality = (baseline_conn - conn)/baseline_conn * PRECISION`. A conn of 13,035 against an
18,399 baseline gives quality ~291,374 — which is HIGHER than the measured final 287,594.
That is impossible for a construction that the descent then improved.

**Conclusion: `best_connectivity` is NOT the TIG `conn`.** The nonce-3 diagnostic measured the
wrong quantity (artefact #10, same class as the 6.17% that did not transfer).

**Consequences:**
1. The **82% construction claim is UNSUPPORTED** — it rested on that instrument.
2. The **18.1% descent figure IS trustworthy** — it measured the scored quality.
3. The **construction-vs-descent split is currently UNKNOWN.**
4. Candidate #1 is still justified, but by **start-dominance (the 1,461-point gap)**, not by
   the 82% figure.
