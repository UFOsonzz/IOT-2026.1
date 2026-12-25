#!/bin/bash
# Host unit tests: the real firmware sources compiled against mocks, no board required.
set -euo pipefail
cd "$(dirname "$0")/../.."

CXX="${CXX:-c++}"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
PIDS=()
NAMES=()

# Usage: run_test <name> [extra sources/flags...]
run_test() {
    local name="$1"; shift
    NAMES+=("$name")
    ( "$CXX" -std=c++17 -Wall -Wextra -fsanitize=address,undefined \
          -Itest/host/mocks -Iinclude "test/host/$name.cpp" "$@" -o "$OUT/$name" \
      && "$OUT/$name" ) > "$OUT/$name.log" 2>&1 &
    PIDS+=($!)
}

run_test test_logic
run_test test_press
run_test test_sensor_health
run_test test_hardware src/peripheral_manager.cpp
run_test test_csv
run_test test_offline src/offline_buffer.cpp
run_test test_sequence src/sequence_store.cpp
run_test test_uplink src/telemetry_uplink.cpp src/offline_buffer.cpp

# Signing is tested against real mbedTLS 3.x (Debian/Ubuntu: libmbedtls-dev, macOS: mbedtls@3).
if pkg-config --exists 'mbedcrypto >= 3 mbedcrypto < 4' 2>/dev/null; then
    # shellcheck disable=SC2046
    run_test test_crypto src/crypto_signer.cpp $(pkg-config --cflags --libs mbedcrypto)
else
    echo "SKIP test_crypto (mbedTLS 3.x not found via pkg-config)"
fi

FAILED=0
for i in "${!PIDS[@]}"; do
    wait "${PIDS[$i]}" || { FAILED=1; echo "FAIL ${NAMES[$i]}"; }
    cat "$OUT/${NAMES[$i]}.log"
done
exit "$FAILED"
