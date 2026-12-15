#!/usr/bin/env bash
# NEXT BUILD (conjecture Ring 216): is the shipped 2M refinement default right at EVERY track?
# Control = 2,000,000 (the shipped default, commit 0a8a6ebb). Treatment = 5,000,000.
# Same track, same nonce, same 5e12 cap; quality from tig-verifier; fuel beside quality.
# Tracks ordered cheapest-first so a timeout still yields usable data.
cd /ws || exit 1
RT=/ws/target/release/tig-runtime
[ -x "$RT" ] || RT=/usr/local/bin/tig-runtime
echo "runtime: $RT"
[ -x "$RT" ] || { echo "NO RUNTIME AVAILABLE"; echo INNER_DONE; exit 1; }
CF=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
CFP=tig-algorithms/lib/hypergraph/ptx/cypher_freud.ptx
[ -f "$CF" ] && [ -f "$CFP" ] || { echo "MISSING BUILD"; echo INNER_DONE; exit 1; }
echo "track,refinement,quality,fuel"
for TR in 10000 20000 100000 200000; do
  SETTINGS="{\"algorithm_id\":\"probe\",\"challenge_id\":\"c005\",\"track_id\":\"n_h_edges=$TR\",\"block_id\":\"\",\"player_id\":\"\"}"
  for R in 2000000 5000000; do
    D=/ws/.bench/tr_${TR}_${R}; mkdir -p $D; printf '{"refinement": %s}' "$R" > $D/hp.json
    timeout 7200 "$RT" "$SETTINGS" randhash 1 $CF --fuel 5000000000000 \
       --hyperparameters $D/hp.json --ptx $CFP --output $D > $D/run.log 2>&1
    Q=$(tig-verifier "$SETTINGS" randhash 1 $D/1.json --ptx $CFP 2>&1 | tail -1 | grep -oE '[0-9]+' | tail -1)
    FL=$(grep -ao '"fuel_consumed":[0-9]*' $D/1.json 2>/dev/null | head -1 | grep -oE '[0-9]+')
    echo "$TR,$R,$Q,$FL"
  done
done
echo INNER_DONE
