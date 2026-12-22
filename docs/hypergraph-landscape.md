# Hypergraph Challenge — landscape & novelty reference

Purpose: what approaches exist in the TIG competition and in the literature, so a
"novel" claim can be checked rather than guessed. Written after finding that earlier
novelty reasoning was based on **one codebase plus a leaderboard**.

## 1. The problem (from the official challenge text)

- **Objective:** 64-way partition of a hypergraph, minimising the **connectivity metric**
  = sum over hyperedges of (number of parts the edge spans − 1).
- **Constraints:** each node in exactly one part; every part non-empty; **part size ≤
  1.03× average**.
- **Instance shape:** uniform node/edge weights; nodes ≈ 92% of edges; node degrees and
  edge sizes both **power-law**.
- **Scoring:** `better_than_baseline = 1 − connectivity / baseline_connectivity`, baseline
  from a **greedy bipartition**; stored as an integer where 1 unit = 0.1%.
- **Fuel:** 5e11 (500 billion) for all TIG challenges.

## 2. The TIG competitive landscape

**THE REAL POPULATION (enumerated 2026-12-21).** `git ls-remote --heads
https://github.com/tig-foundation/tig-monorepo` lists every submission as a branch:
**860 branches total, 54 of them `hypergraph/*`.** The 7-algorithm document below is a
*sample* of that population, not the population — an earlier version of this file wrongly
generalised from it. Read the live list before making any field-wide claim:

```bash
git ls-remote --heads https://github.com/tig-foundation/tig-monorepo | grep hypergraph/
```

**Families among the 54:**

| family | count | members |
| --- | --- | --- |
| **`sigma_freud_*`** | **17** | `sigma_freud`, `_high`, `_opt`, `v2`-`v15` — **the lineage `cypher_freud` forks (`sigma_freud_v13`)** |
| **`mica_*`** | **7** | `bityite`, `celadonite`, **`clintonite` (leader)**, `ephesite`, `inf`, `muscovite`, `xanthophyllite` |
| **`hyper_opt_extrem_*`** | **6** | `v1, v2, v3, v6, v10, v11` |
| **`zofogin_*`** | **5** | `v1`-`v5` |
| `hyper_*` | 8 | `adaptive`, `advanced(_v2)`, `cluster`, `cluster_memfix`, `improved`, `opt`, `sigma_v2` |
| singletons | 7 | `freud_opt(_v2)`, `hyperflow64_v3`, `hypeman`, `kessel_run`, `sith_lord` |
| engines / misc | 4 | `engine_block_reheat`, `exact_round_engine`, `submission003_engine`, `multitrack_bok`, `gordian_v1`, `prom_opencode_jade_f` |

**Implication:** the `sigma_freud` lineage is the **largest single family** in the
challenge, and `cypher_freud` sits inside it. Sixteen sibling variants have been tried
against the same base. Any novelty claim must therefore be **relative to that lineage**,
not merely "not in the 7-algorithm sample".

**THE LEADER IS ALSO A MULTILEVEL/FM DESIGN (verified 2026-12-21).** File lists read
through the GitHub contents API:

| algorithm | files |
| --- | --- |
| **`mica_clintonite`** (leader) | **`coarsen.rs`**, **`fm.rs`**, **`ml.rs`**, **`ml2.rs`**, `lp.rs`, `refine.rs`, `gain.rs`, `grouped.rs`, `jet.rs`, `infer.rs`, `params.rs`, `track.rs` |
| **`sigma_freud_v13`** (the base `cypher_freud` forks) | `hmulti.rs`, `hrefine.rs`, `hjet.rs`, `hflow.rs`, `kernels_*.cu`, `track_*.rs` |

`mica_clintonite` ships **coarsening, Fiduccia-Mattheyses refinement, and two multilevel
implementations** — the KaHyPar lineage done explicitly. **So multilevel is NOT novel to
this challenge: the leader does it.** `cypher_freud` nonetheless beats it on all five
tracks, so the edge is in the *implementation* (refinement operator, tuning, per-track
handling), not the paradigm.

**The sample (still useful as worked examples of two designs):**

| family | algorithms | method |
| --- | --- | --- |
| **annealing** | `hypeman` (leader 12-22-25) | 200 rounds simulated annealing; 3 candidate targets per node; temperature 5.0 → 0 with a final greedy phase; balance as a penalty (1000 if full, 2 if nearly full) |
| **cluster / refine** | `hyper_advanced_v2`, `hyper_cluster`, `hyper_cluster_memfix`, `hyper_improved`, `kessel_run`, `sith_lord` | **identical six kernels**: `hyperedge_clustering` → `compute_node_preferences` → `execute_node_assignments` → `compute_refinement_moves(_batched)` → `execute_refinement_moves` → `balance_final`. Variants differ only in round count (50-110) and batching. |

**No algorithm in the sample performs multilevel coarsening. This is a statement about the
sample only** — whether the wider 54 do is **UNVERIFIED** and is the next thing to check.

**Note:** the leader in that document (12-22-25) is `hypeman`; the current leader is
`mica_clintonite`. The leaderboard has moved — re-check before relying on this.

## 3. The literature

**The canon** (reference list in the challenge document):

- Karypis et al. 1999 — *Multilevel hypergraph partitioning: applications in VLSI domain*
  → **hMetis**, the origin of the multilevel paradigm.
- Devine et al. 2006 — *Parallel hypergraph partitioning for scientific computing*
  → **Zoltan**.
- Schlag et al. 2023 — *High-Quality Hypergraph Partitioning* → **KaHyPar**, the
  state of the art (also Mt-KaHyPar, parallel).
- Aykanat et al. 2008 — multilevel direct k-way partitioning, multiple constraints.
- Trifunović & Knottenbelt 2008 — parallel multilevel algorithms.
- Gottesbüren & Hamann 2022 — deterministic parallel hypergraph partitioning.
- Catalyürek et al. 2022 — *More Recent Advances in (Hyper)Graph Partitioning* (survey).
- Papa & Markov 2007 — hypergraph partitioning and clustering.

**Recent GPU work — the field has moved here, and this is what I did not know:**

- **gHyPart: GPU-friendly End-to-End Hypergraph Partitioner** (ACM, Jan 2025) —
  *"the first end-to-end solution to unleash the potentials of hypergraph partitioning
  on GPUs"*; reports **2-26% better connectivity than a sequential multilevel
  partitioner**.
- **Hypergraph Partitioning on GPU with Distinct Incident Hyperedges per Partition**
  (arXiv 2605.20497, May 2026) — *"a novel GPU-based multi-level deterministic hypergraph
  partitioner that handles constraints on partition size and distinct inbound hyperedges
  per partition."*
- **Incidence Constraints in Hypergraph Partitioning on GPU** (IPDPSW 2026).
- *Deep Multilevel Graph Partitioning*; *Large Scale Graph Algorithms on the GPU*;
  *Accelerating CUDA Graph Algorithms at Maximum Warp* (in the local corpus).
- Pupyrev et al. — *Social Hash Partitioner* (VLDB) — distributed k-way, minimises fanout.

## 4. Novelty assessment (the point of this document)

`cypher_freud` is a **multilevel + FM + refinement** design in the hMetis/KaHyPar
lineage, plus a host-side refinement module.

| claim | verdict | basis |
| --- | --- | --- |
| novel to the TIG competition | **FALSE** | the leader `mica_clintonite` ships `coarsen.rs` + `fm.rs` + `ml.rs`/`ml2.rs` — multilevel/FM explicitly |
| novel to the field | **FALSE** | it is the canonical method; KaHyPar is state of the art |
| novel to the GPU setting | **FALSE** | gHyPart (2025), arXiv 2605.20497 (2026) |
| novel in the *constraint set* | **UNVERIFIED** | those papers constrain "distinct inbound hyperedges per partition"; TIG bounds part size. If that difference is real the published work may not cover the TIG formulation — **unverified.** |

**So the paradigm is closed as a novelty source: multilevel/FM is used by the leader, by
the literature, and by the `sigma_freud` lineage `cypher_freud` belongs to.** A defensible
component must be **inside** the design — a refinement operator, a scheduling or budget
policy, a per-track adaptation — not the design itself. That is also where the measured
wins came from (`nfull`, `ils_iterations`, `href`).

**Consequence for the "novel licensable component" objective:** a component that is only
novel *to this competition* is not licensable on novelty grounds. The defensible target
is something absent from **both** the survey and the literature — and the constraint
mismatch above is the only candidate identified so far. **Check it before claiming it.**

## 6. The leader's implementation, read (2026-12-21)

Files fetched via the GitHub contents API (no clone): `README.md`, `mod.rs`, `params.rs`,
`coarsen.rs`, `fm.rs`, `ml.rs`, `ml2.rs`, `track_10k.rs`.

**`mica_clintonite` and `cypher_freud` share an ancestry.** Their `help()` lists
`ils_iterations`, `ils_quick_refine`, `post_ils_polish`, `post_refinement`, `move_limit`,
`perturb_strength`, `swap_scale`, `tabu_tenure`, `refinement`, `effort`, `clusters` —
**the same parameter vocabulary as ours**, and their `Effort` struct is the same five
fields (`refine, ils, ils_quick, polish, post_balance`). Both descend from the
`sigma_freud` line. **The leader is a cousin, not an alien design.**

**Their `effort=5` defaults vs ours:**

| field | leader | cypher_freud | ratio |
| --- | --- | --- | --- |
| **`refine`** | **18,000** | **2,000,000** | **111x** |
| `ils` | **15** | **50** | 3.3x |
| `ils_quick` | 180 | 70 | 0.4x |
| `polish` | 220 | 300 | 1.4x |
| `post_balance` | 0 | 0 | — |

**Their `refinement` is clamped to 400,000 maximum** (`hp.int("refinement", 50, 400_000, …)`),
so they **cannot reach 2M even by override** — a hard structural difference, not a default.
Our `move_limit` (200,000) is 4x *smaller* than theirs (800,000). They also derive the
refinement budget from **remaining fuel** (`affordable = (usable - fuel_fixed) /
fuel_per_round`, with `fuel_fixed` 25e9 and `fuel_per_round` 4e6) — a fuel-adaptive
scheduler, where ours is a fixed constant.

**Their mechanisms, from the source:**
- `coarsen.rs` — **within-block matching** (pair a node with one neighbour in the *same*
  block), contract, run FM on the shrunken graph, project back. **A speed-up wrapper around
  FM, NOT classic multilevel coarsening.** Guarded: returns `None` unless strictly better
  AND feasible.
- `fm.rs` — heap-based lazy FM (u128 keys packing gain/degree/node/block, stale-key
  re-push), rollback to best prefix, **an adaptive stop rule** (stop when
  `steps >= (variance/mean^2) * stop_factor`, warm-up `beta = ln(n)`), and a
  **>64-pin edge skip** in the touched-set update.
- `mod.rs` — saves a **round-robin partition before any search** (balanced by
  construction), then only replaces it with a feasible better one. Dispatch on
  `num_hyperedges` with per-track parameter sets.

**Actionable conclusions:**
1. **Refinement depth is our largest edge** (111x) and the axis with our biggest measured
   gain. **The leader is structurally capped at 400k.**
2. **Our `ils_iterations` 50 beats their 15** — measured directly.
3. **Two of their choices are worth trying on our side:** a **larger `move_limit`**
   (ours is inert at 200k; theirs is 800k) and a **fuel-adaptive refinement budget**.
4. **Their FM has an adaptive stopping rule ours lacks** — the strongest candidate for an
   *implementable* component, since it is literature-grounded and absent from our code.

## 7. Where the resources are

| resource | path / url |
| --- | --- |
| competitor codebases (13) | `~/OneDrive/Desktop/Codebases/Hypergraph Codebases/` |
| consolidated survey (7 algos, full source) | same dir, `Hypergraph codebases consolidated.docx` |
| the base my solver forks | same dir, `sigma_freud.docx`, `sigma_freud_v3.docx` |
| TIG corpus (~24k files) | `~/OneDrive/Desktop/OCDigital/The Innovation Game/` |
| papers | `.../Algorithm Training Consolidated/Hypergraph/Hypergraph Training Material/` |
| bounties | `.../Funding-Grants/` (incl. `HyperFlow64 v3+++ - Bounty.docx`) |
| challenge spec + refs | inside `Hypergraph codebases consolidated.docx` (lines 1-105) |
| leaderboard | `mainnet-api.tig.foundation` |

**D:\The Innovation Game\ does NOT exist** — D: is not mounted. Any note pointing there is stale.

## 8. The three follow-ups from the leader's code — all closed (2026-12-21)

| follow-up | verdict | why |
| --- | --- | --- |
| **their `move_limit` 800k** | **closed — already measured** | our audit swept `move_limit` 200k -> 1M and found it **inert**; 800k sits inside that range |
| **their fuel-adaptive refinement scheduler** | **closed — premise checked** | our `refinement_rounds` feeds the main loop directly with no fuel term, so 2M is genuinely achieved; and 2M is the **saturation point** (5M was worse). More depth is the wrong direction, and fuel is 94% unspent anyway |
| **their FM adaptive stop rule** | **closed — pays off at their budget, not ours** | the rule stops when `steps >= (variance/mean^2) * factor`, which matters when rounds are **scarce**. Theirs is 18,000; ours is 2,000,000 (111x), long past convergence. For us it would save fuel, not quality |

**Net:** the leader's remaining advantages are a `move_limit` we measured inert, a fuel
adaptivity we do not need, and an adaptive stop that pays off at their budget rather than
ours. **None is a route to beating them further.** Our lead comes from the two things we
measured on our own side: **refinement depth** (2M vs their 18k, and theirs is structurally
capped at 400k) and **ILS iterations** (50 vs their 15).
