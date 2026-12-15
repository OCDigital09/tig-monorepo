#!/usr/bin/env bash
# Rebuild the tig-runtime harness binary (lost in the prune/copy) so the
# behaviour-neutrality bench can run.
cd /ws || exit 1
echo "=== cargo build --release (harness) ==="
cargo build --release 2>&1 | tail -6
echo "rc=$?"
if [ -f target/release/tig-runtime ]; then
  echo "RUNTIME OK $(stat -c %s target/release/tig-runtime) bytes"
else
  echo "RUNTIME STILL MISSING"
  find target -maxdepth 3 -name "tig-runtime*" 2>/dev/null | head -3
  echo INNER_DONE; exit 1
fi
echo INNER_DONE
