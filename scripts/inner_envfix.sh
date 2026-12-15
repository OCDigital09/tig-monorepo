#!/usr/bin/env bash
# TIG forbids std::env::var in submitted algorithms (sandbox/determinism).
# Source fix applied: 4 occurrences in hrefine.rs replaced with their literal defaults.
# This rebuilds and PROVES behaviour-neutrality: the env vars were never set, so the
# unwrap_or(...) fallbacks were always the effective values.
cd /ws || exit 1
export CHALLENGE=hypergraph
CF=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
CFP=tig-algorithms/lib/hypergraph/ptx/cypher_freud.ptx
BEFORE=$(stat -c %Y "$CF" 2>/dev/null || echo 0)
echo "=== rebuild (env imports removed) ==="
build_algorithm cypher_freud > /tmp/envfix_build.log 2>&1
BRC=$?
tail -3 /tmp/envfix_build.log
AFTER=$(stat -c %Y "$CF" 2>/dev/null || echo 0)
echo "rc=$BRC pre=$BEFORE post=$AFTER"
if [ "$BRC" != "0" ] || [ "$BEFORE" = "$AFTER" ]; then
  echo "BUILD_FAILED_OR_STALE"
  grep -aE "^error|^ *-->" /tmp/envfix_build.log | head -12
  echo INNER_DONE; exit 1
fi
echo "=== residual env scan in the built source ==="
grep -rn "env::var\|std::env" tig-algorithms/src/hypergraph/cypher_freud/ 2>/dev/null | head -3
echo "residual count: $(grep -rn 'env::var\|std::env' tig-algorithms/src/hypergraph/cypher_freud/ 2>/dev/null | wc -l)"
echo "=== prove behaviour-neutral (10k, randhash 1) ==="
SETTINGS='{"algorithm_id":"probe","challenge_id":"c005","track_id":"n_h_edges=10000","block_id":"","player_id":""}'
D=/ws/.bench/envfix; mkdir -p $D; echo '{}' > $D/hp.json
timeout 3600 /ws/target/release/tig-runtime "$SETTINGS" randhash 1 $CF --fuel 5000000000000 \
   --hyperparameters $D/hp.json --ptx $CFP --output $D > $D/run.log 2>&1
echo -n "quality: "
tig-verifier "$SETTINGS" randhash 1 $D/1.json --ptx $CFP 2>&1 | tail -1
echo "expect:  quality: 277307"
echo INNER_DONE
