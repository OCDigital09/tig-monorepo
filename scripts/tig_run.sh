#!/usr/bin/env bash
# tig_run.sh - build, VERIFY THE ARTIFACT, bench, and report. One command.
#
# WHY THIS EXISTS
#   Two parity runs returned the exact old baseline today because the build had
#   not actually happened: once the bench ran in the runtime image with no build
#   at all, once the build died mid-PTX yet exited 0. A build that reports
#   success is not a build that happened. This script refuses to bench an
#   artifact it cannot prove is fresh.
#
# USAGE
#   ./scripts/tig_run.sh <ALGO> <n_h_edges> <nonces> <start> [hyperparameters_json]
#
#   ./scripts/tig_run.sh cypher_freud 10000 6 0
#   ./scripts/tig_run.sh cypher_freud 20000 1 0 '{"refinement":5000000}'
#
# WHAT IT DOES
#   1. records the .so mtime+size BEFORE the build
#   2. builds in the DEV image, capturing the real exit code
#   3. records the .so mtime+size AFTER  -> refuses to continue if unchanged
#   4. benches in the RUNTIME image at the real 500B fuel cap
#   5. writes everything to .bench/tig_run_<algo>_<n>_<nonce>.txt
#
# SAFETY
#   Never edits source. Never pushes. Only builds and benches. Exits non-zero
#   rather than benching an artifact it cannot prove is fresh.

set -u
set -o pipefail   # a pipeline must not mask a failure: `cmd | tail` returns tail's
                  # status, which is how a failed build reached a bench today.
cd "$(dirname "$0")/.." || exit 1

ALGO="${1:?usage: tig_run.sh <ALGO> <n_h_edges> <nonces> <start> [hps]}"
NH="${2:?need n_h_edges}"
NONCES="${3:-1}"
START="${4:-0}"
HPS="${5:-{}}"

DEV="ghcr.io/tig-foundation/tig-monorepo/hypergraph/dev:0.0.8"
RT="ghcr.io/tig-foundation/tig-monorepo/hypergraph/runtime:0.0.8"
SO="tig-algorithms/lib/hypergraph/amd64/${ALGO}.so"
OUT=".bench/tig_run_${ALGO}_${NH}_${START}.txt"

mkdir -p .bench
: > "$OUT"

so_stat() { ls -la "$SO" 2>/dev/null | awk '{print $5"_"$6$7$8}'; }

BEFORE="$(so_stat)"
echo "=== artifact BEFORE build ===" | tee -a "$OUT"
echo "  ${SO}: ${BEFORE:-MISSING}" | tee -a "$OUT"

echo "=== build (dev image) ===" | tee -a "$OUT"
docker run --gpus all --rm -v "$(pwd)":/app -w /app -e CHALLENGE=hypergraph "$DEV" bash -lc "
  cd /app
  ./scripts/build_so_lf ${ALGO} > /app/.bench/_build.log 2>&1
  echo \"SO_RC=\$?\"
  if grep -q '^error' /app/.bench/_build.log; then
    echo BUILD_FAILED
    grep -A8 '^error' /app/.bench/_build.log | head -25
  else
    echo BUILD_OK
  fi
" 2>&1 | tee -a "$OUT" | tail -4

RC="$(grep -o 'SO_RC=[0-9]*' "$OUT" | tail -1 | cut -d= -f2)"
if [ "${RC:-1}" != "0" ] || ! grep -q BUILD_OK "$OUT"; then
  echo "STOP: build failed (SO_RC=${RC:-?}). Not benching." | tee -a "$OUT"
  exit 1
fi

AFTER="$(so_stat)"
echo "=== artifact AFTER build ===" | tee -a "$OUT"
echo "  ${SO}: ${AFTER:-MISSING}" | tee -a "$OUT"

# THE GUARD: an unchanged artifact means the build did not produce a new .so.
# This is what failed silently twice. Refuse rather than bench stale code.
if [ "$BEFORE" = "$AFTER" ]; then
  echo "STOP: artifact UNCHANGED by the build (mtime+size identical)." | tee -a "$OUT"
  echo "      The bench would measure the PREVIOUS build. Not benching." | tee -a "$OUT"
  exit 1
fi
echo "  artifact is FRESH - safe to bench" | tee -a "$OUT"

echo "=== bench (runtime image, 500B real cap) ===" | tee -a "$OUT"
# TIMEOUT IS NOT OPTIONAL: the runtime can wedge on a nonce (#processing: 1 forever)
# and still let the container exit 0, so the job "completes" with avg_quality: 0.
# That reads as a clean run producing nothing. Cap it and say so.
BENCH_TIMEOUT="${BENCH_TIMEOUT:-1200}"
timeout "$BENCH_TIMEOUT" docker run --gpus all --rm -v "$(pwd)":/app -w /app "$RT" bash -lc "
  cd /app
  python3 scripts/test_algorithm ${ALGO} 'n_h_edges=${NH}' '${HPS}' \
    --nonces ${NONCES} --start ${START} --fuel 500000000000 --verbose
" > .bench/_run.log 2>&1
TRC=$?
if [ "$TRC" = "124" ]; then
  echo "STOP: bench TIMED OUT after ${BENCH_TIMEOUT}s (runtime wedged)." | tee -a "$OUT"
  echo "      Last progress line:" | tee -a "$OUT"
  tr '\r' '\n' < .bench/_run.log | grep -E '#processing' | tail -1 | tee -a "$OUT"
  echo "      Treat as an ENVIRONMENT failure, not a solver result." | tee -a "$OUT"
  exit 3
fi

tr '\r' '\n' < .bench/_run.log | grep -oE "nonce [0-9]+\] quality: [0-9]+" | sort -u | tee -a "$OUT"
grep -o "avg_quality: [0-9,]*" .bench/_run.log | tail -1 | tee -a "$OUT"
grep -o "#invalid: [0-9]*" .bench/_run.log | tail -1 | tee -a "$OUT"

# A finished count of zero with a non-zero avg_quality is contradictory; catch it.
FIN="$(tr '\r' '\n' < .bench/_run.log | grep -oE '#finished: [0-9]+' | tail -1 | cut -d' ' -f2)"
if [ "${FIN:-0}" = "0" ]; then
  echo "WARN: no nonce finished (#finished: 0). This is NOT a valid bench result." | tee -a "$OUT"
fi
echo DONE | tee -a "$OUT"
