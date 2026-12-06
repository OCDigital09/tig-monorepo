# TIG Code Submission

## Submission Details

* **Challenge Name:** energy_arbitrage
* **Algorithm Name:** ember_energy
* **Copyright:** 2026 FiveStacks
* **Identity of Submitter:** FiveStacks
* **Identity of Creator of Algorithmic Method:** FiveStacks
* **Unique Algorithm Identifier (UAI):** null

## Method Overview

Battery energy-arbitrage solver that schedules charge/discharge across a fleet of
storage units to maximise profit against a time-varying price signal under power,
capacity, round-trip-efficiency and line-flow constraints.

The solver is a hybrid of two engines selected by instance scale:

* **Bellman DP value table (large tracks).** For each battery, backward induction
  over the full horizon builds a value table `V[b][t][soc]` = expected future profit
  from each state-of-charge level, using expected real-time prices derived from the
  observable day-ahead curve. The policy follows the argmax of current profit plus
  future value. The DP resolution is track-dependent: the 100-battery CAPSTONE track
  uses a coarser grid to stay within the fuel budget, while MULTIDAY/DENSE use a
  finer grid where the fuel budget allows.

* **DA-lookahead with round-trip-efficiency thresholds (small tracks).** A short
  lookahead over the day-ahead curve computes per-battery buy/sell thresholds that
  account for the round-trip efficiency and transaction/degradation costs, so the
  policy only trades when the price spread exceeds the true cost of a round trip.

At every step the candidate actions are allocated **greedily by marginal value,
capped by line-flow feasibility at the margin** — the optimal trades live at the
flow-limit boundary, in contrast to "charge hard then scale down" policies which
annihilate the margin when flows bind. The implementation avoids capturing closures
(the LLVM fuel pass mis-instruments them).

Measured on the TIG c008 tracks (nonces 0-2, fuel 2e9): the policy beats the
`energy_v1` baseline on 13 of 15 cells with zero fuel failures, with the largest
gains on the large tracks (MULTIDAY +1.3M, DENSE +0.94M, CAPSTONE +0.70M mean
quality).

## References and Acknowledgments

### Academic Papers
- D. P. Bertsekas, *"Dynamic Programming and Optimal Control"*, Athena Scientific
  (Bellman value-table construction).
- R. Sioshansi, P. Denholm, T. Jenkin, J. Weiss, *"Estimating the value of
  electricity storage in PJM: Arbitrage and some welfare effects"*, Energy
  Economics, 2009.
- M. R. Bradbury, L. Pratson, D. Patiño-Echeverri, *"Economic viability of energy
  storage systems based on price arbitrage potential in real-time U.S. electricity
  markets"*, Applied Energy, 2014.

### Code References
- TIG baseline (energy_arbitrage) — `energy_v1` threshold policy used as the
  scoring baseline.

## License

The files in this folder are under the following licenses:
* TIG Benchmarker Outbound License
* TIG Commercial License
* TIG Inbound Game License
* TIG Innovator Outbound Game License
* TIG Open Data License
* TIG THV Game License

Copies of the licenses can be obtained at:
https://github.com/tig-foundation/tig-monorepo/tree/main/docs/licenses
