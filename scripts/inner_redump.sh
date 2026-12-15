#!/usr/bin/env bash
# Re-establish the REAL c005 instance dump (lost with the pruned tree) so a candidate class
# can be tested against the REAL incumbent instead of a weak random-start baseline.
# The source hook is TEMPORARY and is REVERTED immediately after this run.
cd /ws || exit 1
export CHALLENGE=hypergraph
SO=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
PTX=tig-algorithms/lib/hypergraph/ptx/cypher_freud.ptx
BEFORE=$(stat -c %Y "$SO" 2>/dev/null || echo 0)
echo "=== build (temporary dump hook present) ==="
build_algorithm cypher_freud > /tmp/dump2_build.log 2>&1
BRC=$?
tail -3 /tmp/dump2_build.log
AFTER=$(stat -c %Y "$SO" 2>/dev/null || echo 0)
echo "rc=$BRC pre=$BEFORE post=$AFTER"
if [ "$BRC" != "0" ] || [ "$BEFORE" = "$AFTER" ]; then
  echo "BUILD_FAILED_OR_STALE"
  grep -aE "^error|^ *-->" /tmp/dump2_build.log | head -12
  echo INNER_DONE; exit 1
fi
RT=/usr/local/bin/tig-runtime
[ -x /ws/target/release/tig-runtime ] && RT=/ws/target/release/tig-runtime
echo "runtime: $RT"
SETTINGS='{"algorithm_id":"probe","challenge_id":"c005","track_id":"n_h_edges=10000","block_id":"","player_id":""}'
D=/ws/.bench/dump2; mkdir -p $D; echo '{}' > $D/hp.json
EMBER_DUMP_INSTANCE=1 timeout 3600 "$RT" "$SETTINGS" randhash 1 $SO --fuel 5000000000000 \
   --hyperparameters $D/hp.json --ptx $PTX --output $D > $D/run.log 2>&1
echo "run rc=$?"
if [ -f /ws/.bench/instance_dump.bin ]; then
  echo "DUMP OK $(stat -c %s /ws/.bench/instance_dump.bin) bytes"
else
  echo "DUMP_MISSING"
fi
echo -n "quality sanity (expect 278316): "
tig-verifier "$SETTINGS" randhash 1 $D/1.json --ptx $PTX 2>&1 | tail -1
echo INNER_DONE
