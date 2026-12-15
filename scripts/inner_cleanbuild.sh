#!/usr/bin/env bash
# Clean rebuild after reverting the forbidden dump hook, so the .so matches the clean source.
cd /ws || exit 1
export CHALLENGE=hypergraph
SO=tig-algorithms/lib/hypergraph/amd64/cypher_freud.so
BEFORE=$(stat -c %Y "$SO" 2>/dev/null || echo 0)
echo "=== clean rebuild (no dump hook) ==="
build_algorithm cypher_freud > /tmp/clean_build.log 2>&1
BRC=$?
tail -2 /tmp/clean_build.log
AFTER=$(stat -c %Y "$SO" 2>/dev/null || echo 0)
echo "rc=$BRC pre=$BEFORE post=$AFTER"
if [ "$BRC" != "0" ] || [ "$BEFORE" = "$AFTER" ]; then
  echo "BUILD_FAILED_OR_STALE"
  grep -aE "^error|^ *-->" /tmp/clean_build.log | head -8
  echo INNER_DONE; exit 1
fi
echo "clean .so: $(stat -c %s $SO) bytes"
echo "=== re-confirm no env/fs in the built source ==="
echo "forbidden count: $(grep -rn 'std::env\|env::var\|std::fs' tig-algorithms/src/hypergraph/cypher_freud/ 2>/dev/null | wc -l)"
echo INNER_DONE
