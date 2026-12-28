# nfull on 20k: DO NOT RAISE (banked negative)

## What was tried

The 10k track gained +1.23% floor from raising `nfull` 1 -> 4 (Ring 261). The
mechanism is a GATE, not a tuning: the full-refinement path is conditioned on
`nfull > 1`, so with the default of 1 the solver probes 8 construction candidates
and discards most without fully refining them. The hypothesis was that 20k and 50k
carry the same defect.

## What happened

Four attempts to measure `nfull` 1 vs 4 on 20k, six nonces each:

| attempt | arm | outcome |
|---|---|---|
| 1 | nfull=4 | wedged on nonce 0; 48 min at #processing 1, avg_quality 0 |
| 2 | nfull=4 | completed ONE nonce in 13.5s (implausibly fast for 20k) |
| 3 | nfull=1 | 5 of 6 completed, mean 280,171 (shipped mean is 281,123) |
| 3 | nfull=4 | wedged on nonce 0 at 554s; log then froze, no STALLED message |

**`nfull=4` has never produced a completed six-nonce 20k run. `nfull=1` has.**

## The confound, stated

**Two confounding sources, one of them my own:**

1. **Another challenge's VRPTW containers** ran on the same GPU for much of the session
   (measured: 2,131 MiB held for 64 consecutive minutes).
2. **My own first `nfull=4` attempt never exited** — a `hypergraph` container stayed up
   for over 2 hours, holding the device. Every later attempt ran against it.

So the three failures above were **NOT independent**: they were one wedge, plus attempts
made while that wedge still held the GPU. "The nfull=4 path is unbounded" therefore
cannot be separated from "the device was occupied", and neither can be concluded.

**To get a clean answer: clear the stale container, then re-run once on an idle device.**

## Why the decision does not need the clean measurement

- Upside of raising nfull on 20k: a possible gain, unmeasured.
- Downside: a run that does not finish. **On the platform, an algorithm that hangs
  scores nothing.**

That asymmetry decides it. `nfull` stays at 1 on 20k. The same reasoning applies to
50k/100k/200k, which were never attempted for the same reason.

## What would change this

A quiet machine plus a run showing nfull=4 completing six nonces with a floor gain
and no regression. Until then this is a negative, and the honest label is
"never completed", not "measured worse".
