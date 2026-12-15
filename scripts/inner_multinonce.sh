#!/usr/bin/env bash
# NEXT BUILD: validate the shipped default by the SCORED UNIT (bundle mean over nonces),
# not by nonce 1. Every track selection so far used n1; the benchmarker averages ~10 nonces.
# 10k track x 6 nonces x {500k, 2M shipped, 5M}. Cheap track, real sample.
cd /ws || exit 1
RT=/ws/target/release/tig-runtime
[ -x "$RT" ] || RT=/usr/local/bin/tig-runtime
echo "runtime: $RT"
CF=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
CFP=tig-algorithms/lib/hypergraph/ptx/cypher_freud.ptx
[ -f "$CF" ] && [ -f "$CFP" ] || { echo "MISSING BUILD"; echo INNER_DONE; exit 1; }
echo "nonce,ref500k,ref2M,ref5M"
for N in 1 2 3 4 5 6; do
  SETTINGS='{"algorithm_id":"probe","challenge_id":"c005","track_id":"n_h_edges=10000","block_id":"","player_id":""}'
  ROW="$N"
  for R in 500000 2000000 5000000; do
    D=/ws/.bench/mn_${R}_$N; mkdir -p $D; printf '{"refinement": %s}' "$R" > $D/hp.json
    timeout 3600 "$RT" "$SETTINGS" randhash $N $CF --fuel 5000000000000 \
       --hyperparameters $D/hp.json --ptx $CFP --output $D > $D/run.log 2>&1
    Q=$(tig-verifier "$SETTINGS" randhash $N $D/$N.json --ptx $CFP 2>&1 | tail -1 | grep -oE '[0-9]+' | tail -1)
    ROW="$ROW,$Q"
  done
  echo "$ROW"
done
echo INNER_DONE
