# nfull on 20k: DO NOT RAISE — measured, with a mechanism

## The hypothesis (and why it was plausible)

The 10k track gained **+1.23% floor** from raising `nfull` 1 -> 4 (Ring 261). The mechanism
is a GATE, not a tuning: the full-refinement path is conditioned on `nfull > 1`, so with the
default of 1 the solver probes 8 construction candidates and discards most without fully
refining them. The hypothesis was that 20k carries the same defect.

## The measurement (clean device, one nonce each, fuel read from the solution json)

| | nfull=1 | nfull=4 | factor |
|---|---|---|---|
| **quality (nonce 0)** | **275,131** | **275,266** | +135 |
| **fuel consumed** | **148,740,306,573** | **457,813,195,270** | **3.08x** |
| **fuel as % of the 500e9 cap** | **29.7%** | **91.6%** | |
| **wall time** | **215s** | **3,305s** | **15.4x** |

And on the four nonces the six-nonce paired run completed before it stalled:

```
nfull=1:  275,131  283,373  267,135  286,926
nfull=4:  275,266  284,117  270,783  287,389
delta:      +135     +744   +3,648     +463      <- 4/4 improve; the FLOOR gains +1.37%
```

**So the gain is real.** The change is nevertheless rejected.

## Why it is rejected

1. **91.6% of the fuel cap.** The 500e9 cap is GLOBAL across all TIG challenges, and the
   benchmarker's own accounting adds overhead this local run does not capture. A run at
   91.6% locally can exceed the cap on the platform, and the failure mode is an INVALID
   solution - not a slow one. There is no safety margin.
2. **3,305s = 55 minutes for ONE nonce**, against 215s. The benchmarker runs many nonces.
3. **The gain (+3,648 on the floor, 4/4) does not justify either risk.**

## The mechanism, which is the transferable part

Raising `nfull` activates the gated full-refine path. That is WHY it gains, and that path is
what costs 3x the fuel and 15x the wall time. **The gate exists for a reason at this size.**

- **10k:** the shipped config uses ~6.4% of the cap (31.8e9 measured), so there is room for
  the gate to be opened. The +1.23% was bought out of that headroom.
- **20k:** the shipped config already uses 29.7% (148.7e9). There is no room.

**Rule: raise `nfull` only where fuel headroom is thin in the other direction - i.e. measure
the shipped fuel on a track BEFORE assuming the 10k result transfers.**

## What the earlier failures were

The first three attempts were attributed to "the path wedges". That was wrong in a specific
way worth recording: **the arm was not hanging, it was doing 15x the work.** A stall guard
fired at 600s and a job sat at 900s because **one nonce needs 3,305s.** The guard was
correct; the threshold was wrong for this configuration.

(The first attempt was also compounded by a leftover container of mine holding the GPU for
3 hours, which is a separate lesson: clear stale containers before benchmarking.)
