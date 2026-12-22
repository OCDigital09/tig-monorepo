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

Source: `~/OneDrive/Desktop/Codebases/Hypergraph Codebases/` — 13 files, including
`Hypergraph codebases consolidated.docx` (7 algorithms with full source) and separate
files for `sigma_freud`, `sigma_freud_v3`, `freud_opt`, `HyperFlow64 v3`.

**7 algorithms, collapsing into TWO designs:**

| family | algorithms | method |
| --- | --- | --- |
| **annealing** | `hypeman` (leader 12-22-25) | 200 rounds simulated annealing; 3 candidate targets per node; temperature 5.0 → 0 with a final greedy phase; balance as a penalty (1000 if full, 2 if nearly full) |
| **cluster / refine** | `hyper_advanced_v2`, `hyper_cluster`, `hyper_cluster_memfix`, `hyper_improved`, `kessel_run`, `sith_lord` | **identical six kernels**: `hyperedge_clustering` → `compute_node_preferences` → `execute_node_assignments` → `compute_refinement_moves(_batched)` → `execute_refinement_moves` → `balance_final`. Variants differ only in round count (50-110) and batching. |

**CORRECTION (unsupported claim, 2026-12-21):** the claim below — "no algorithm does
multilevel coarsening" — was inferred from **a 7-algorithm document**, NOT from the
platform. The live algorithm list at `play.tig.foundation/challenges?challenge_id=c005`
is **larger**, and the user reports **several entries use the same multilevel approach as
`cypher_freud`**. That page could not be fetched (Vercel bot checkpoint; no Wayback
snapshot; API paths unknown). **Treat the novelty assessment in section 4 as UNVERIFIED
until the platform list is enumerated.** The 7-algorithm survey below is a *sample*, not
the population.

**No algorithm in the sample performs multilevel coarsening.** Neither family in the
document is the literature's standard method. **This is a statement about the sample only.**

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
| novel to the TIG competition | **UNVERIFIED** | the 7-algorithm sample shows no coarsening, but the platform list is larger and the user reports several entries use multilevel. **Not established either way.** |
| novel to the field | **false** | it is the canonical method; KaHyPar is state of the art |
| novel to the GPU setting | **false** | gHyPart (2025), arXiv 2605.20497 (2026) |
| novel in the *constraint set* | **UNVERIFIED** | those papers constrain "distinct inbound hyperedges per partition"; TIG bounds part size. If that difference is real the published work may not cover the TIG formulation — **unverified.** |

**Consequence for the "novel licensable component" objective:** a component that is only
novel *to this competition* is not licensable on novelty grounds. The defensible target
is something absent from **both** the survey and the literature — and the constraint
mismatch above is the only candidate identified so far. **Check it before claiming it.**

## 5. Where the resources are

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
