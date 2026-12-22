# Adaptive-policy study (10k) — measured, NOT viable at this sample

Question: is there a per-instance best value for a solver parameter, and can an observable
instance feature predict it? If both are true, a policy beats any fixed default.

## Step 1 — does the optimum vary? YES.

`clusters` swept with `cscreen=0` (so the menu does not override it), one nonce per run:

| nonce | clusters=4 | clusters=16 | clusters=64 | winner | margin |
| --- | --- | --- | --- | --- | --- |
| 0 | **296,975** | 295,516 | 296,542 | **4** | +433 |
| 1 | 280,186 | 283,772 | **284,200** | **64** | +4,014 |
| 2 | **286,124** | 284,872 | 284,455 | **4** | +1,669 |
| 3 | **277,336** | 277,227 | 275,802 | **4** | +1,534 |
| 4 | **295,774** | 295,613 | 294,648 | **4** | +1,126 |
| 5 | 294,597 | 295,167 | **295,737** | **64** | +1,140 |

The winner flips 4-2 (four nonces to `clusters=4`, two to `64`); `clusters=16` never wins.
**The optimum genuinely varies per instance and the swings are large (up to 4,014).**

## The ceiling, for context

| fixed default | mean | floor |
| --- | --- | --- |
| `clusters=4` | 288,499 | 277,336 |
| `clusters=16` | 286,995 | 277,227 |
| `clusters=64` | 288,564 | 275,802 |
| **oracle (always picks the winner)** | **289,512** | **277,336** |

A perfect policy beats the best fixed default by **~950 on the mean and 0 on the floor**
(nonce 3 goes to `clusters=4` either way). Real, but modest.

## Step 2 — can a feature predict the winner? NO, at n=6.

Instance features, computed from the challenge's device-resident distributions
(`d_hyperedge_offsets`, `d_node_offsets`) plus `total_connections`:

```
nonce  winner   emean    emax    ecv      big10    big20    dmean   dmax    dcv      tc
0      c4       5.0576   1402    4.43649  0.06890  0.02160  5.7689  660     3.42136  50576
1      c64      5.1764   1338    4.07904  0.06810  0.02270  5.8729  1163    3.75561  51764
2      c4       4.9934    941    3.23879  0.06920  0.02710  5.7801  848     3.36991  49934
3      c4       5.0909    863    3.41058  0.06650  0.02440  5.9999  1777    4.83909  50909
4      c4       4.9738    637    2.49567  0.07100  0.02500  5.7170  1261    4.05305  49738
5      c64      4.9661   1164    3.23248  0.06760  0.02540  5.6866  1274    3.97580  49661
```

**Every feature overlaps between the two groups.** Closest is `emax`: both `c64` nonces are
above 1,100 and three of four `c4` nonces below — **5/6, which against a ~60% base rate on
six points is noise, not a rule.**

## Verdict

- **The variation is real** (step 1 is solid).
- **It is not recoverable from these features at this sample.** Either the signature is more
  indirect than the generator's `level_weights` (they shape generation, not just the final
  statistics), or six instances cannot separate a rule from a coincidence.
- **So no policy can be built on this evidence.** A 20-30 nonce map would test a separator
  properly, but costs 2-3 hours per parameter against a ~950 mean / 0 floor ceiling.

**Do not re-run this as-is. If revisited, the cheaper route is more nonces, not more
features.** Recommended next: the balance-constrained move set, which attacks a constraint
measured as binding rather than a correlation that could not be established.
