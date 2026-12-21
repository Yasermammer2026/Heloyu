#!/usr/bin/env bash
# Prints how many test jobs may run at once on this machine: min(CPUs / 2, available GiB / 2, 6), at least 1.
# Used for `make -j` and Jest --maxWorkers so parallel gates never starve the machine (or the emulator).
# HELOYU_JOBS overrides it, e.g. HELOYU_JOBS=1 to run everything one at a time.
set -euo pipefail
if [[ -n ${HELOYU_JOBS:-} ]]; then echo "$HELOYU_JOBS"; exit 0; fi
cpus=$(nproc 2>/dev/null || echo 2)
avail_kib=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null || echo 4194304)
by_cpu=$((cpus / 2))
by_mem=$((avail_kib / 1024 / 1024 / 2))
jobs=$((by_cpu < by_mem ? by_cpu : by_mem))
((jobs > 6)) && jobs=6
((jobs < 1)) && jobs=1
echo "$jobs"
