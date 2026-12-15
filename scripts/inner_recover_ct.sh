#!/usr/bin/env bash
# RECOVERED tree -> rebuild both algorithms -> LIVE 5-track comparison.
# Current TIG leader (c005_a039 / mica_clintonite) vs our best build
# (cypher_freud @ 2M default, commit 0a8a6ebb).
# Same nonce (randhash 1), same fuel (5e12), same verifier, both at default settings.
cd /ws || exit 1
export CHALLENGE=hypergraph
CF=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
CFP=tig-algorithms/lib/hypergraph/ptx/cypher_freud.ptx
LD=tig-algorithms/lib/hypergraph/amd64/mica_clintonite.so
LDP=tig-algorithms/lib/hypergraph/ptx/mica_clintonite.ptx
echo "=== rebuild cypher_freud (2M default) ==="
build_algorithm cypher_freud > /tmp/rec_cf.log 2>&1; echo "rc=$?"; tail -2 /tmp/rec_cf.log
echo "=== rebuild mica_clintonite (leader) ==="
build_algorithm mica_clintonite > /tmp/rec_mc.log 2>&1; echo "rc=$?"; tail -2 /tmp/rec_mc.log
echo "=== artifacts ==="
for f in "$CF" "$CFP" "$LD" "$LDP"; do
  if [ -f "$f" ]; then echo "OK $(stat -c %s "$f") $f"; else echo "MISSING $f"; fi
done
echo "=== 5-track: leader vs ours(2M) ==="
echo "track,leader,ours_2M,delta,fuel_leader,fuel_ours"
for TR in 10000 20000 50000 100000 200000; do
  SETTINGS="{\"algorithm_id\":\"probe\",\"challenge_id\":\"c005\",\"track_id\":\"n_h_edges=$TR\",\"block_id\":\"\",\"player_id\":\"\"}"
  L=""; LF=""
  for who in leader ours; do
    if [ "$who" = "leader" ]; then S=$LD; P=$LDP; else S=$CF; P=$CFP; fi
    D=/ws/.bench/rc_${who}_$TR; mkdir -p $D; echo '{}' > $D/hp.json
    timeout 10800 /ws/target/release/tig-runtime "$SETTINGS" randhash 1 $S --fuel 5000000000000 \
       --hyperparameters $D/hp.json --ptx $P --output $D > $D/run.log 2>&1
    Q=$(tig-verifier "$SETTINGS" randhash 1 $D/1.json --ptx $P 2>&1 | tail -1 | grep -oE '[0-9]+' | tail -1)
    FL=$(grep -ao '"fuel_consumed":[0-9]*' $D/1.json 2>/dev/null | head -1 | grep -oE '[0-9]+')
    if [ "$who" = "leader" ]; then L=$Q; LF=$FL; else echo "$TR,$L,$Q,$((Q-L)),$LF,$FL"; fi
  done
done
echo INNER_DONE
