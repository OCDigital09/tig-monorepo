> **NOT THE PATH FOR `cypher_freud_2`.** This is the *Advance Rewards* evidence template
> (an optional path for a discrete-method novelty claim). `cypher_freud_2` is a STANDARD
> submission and is not governed by this document. Kept only as a reference to the
> Advance mechanism.

# The Advance Rewards path (objective 2) — what it actually requires

Found in the corpus: `Advanced Submission Template - UNIQUE ALGORITHM IDENTIFIER.docx`
(5 copies; read from `TIG Docs Misc/`). **This is not a README template** - it is the
evidence template for **Advance Rewards eligibility**, i.e. the mechanism behind the
"novel licensable component" objective.

## What it establishes

- **TIG token holders vote** on whether an **algorithmic method** is eligible for advance
  rewards. The vote is not a leaderboard ranking.
- **"Novelty and inventiveness are important attributes because they are prerequisites of
  patentability"** - patents are the stated value, providing "a cause of action against
  freeriders".
- **The unit of assessment is a METHOD**, defined as "a finite, abstract, and well-defined
  sequence of steps or operations, formulated to solve a specific problem or compute a
  result, **independent of any programming language or execution environment**". Two
  implementations in different languages embodying the same method are the same method.
- **You select ONE discrete method** for assessment, even if the implementation embodies
  several, and Section 1 asks you to describe the others for information.

## The six required steps

1. **Technical effect** of executing the method
2. **Field** in which inventiveness is assessed
3. **Prior art** - search and identify what may impact novelty and inventiveness
4. **Novelty** - establish it against that prior art
5. **Benchmark** on test datasets
6. **Inventiveness** - not obvious over the prior art

## The UAI field (the original question)

The template's UAI line reads `> UAI PLACEHOLDER - ASSIGNED BY TIG PROTOCOL`. **The UAI is
assigned by TIG, not chosen by the submitter.** `null` in a README is therefore not
malformed - it means "not yet assigned". The accepted on-chain submission `mica_clintonite`
also carries `null`.

## Why this matters here

The candidate artifact is **the local-optimality certificate verifier**
(`tools/verify_partition.py`): it takes a hypergraph, a partition and a neighborhood, and
either certifies that no improving move exists or returns the witness. It is:

- **a discrete method** - the definition above fits exactly (the neighborhood-pruned search
  and the accept/reject rule are language-independent)
- **novel against the prior art already gathered** - the 53-submission survey and the
  16-paper reference list contain no local-optimality certificate for hypergraph
  partitioning
- **benchmarkable** - it was run against the solver's own output: 292,419 relocations,
  19,668 swaps and 1,858,620 3-cycles, none improving, plus a positive control
  (round-robin rejected with a witness)

**The open prior-art question** is the one already recorded in the landscape reference:
gHyPart (2025) and arXiv 2605.20497 (2026) are GPU multilevel partitioners with bounded
partition size. They constrain "distinct inbound hyperedges per partition"; TIG bounds part
size. **Whether a certificate method is covered by them is UNVERIFIED** and is the thing
Section 5 would need answered.
