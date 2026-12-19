#!/usr/bin/env bash
# Checks the device side of `make test-mobile-e2e` in a few seconds, BEFORE the test stack and Metro start,
# so a dead adb or a missing build fails fast instead of after a minute of setup. Changes nothing on the device:
# no adb root, no reset, no settings.
set -euo pipefail

fail() { echo "preflight: $*" >&2; exit 2; }

MAESTRO=$(command -v maestro || echo "$HOME/.maestro/bin/maestro")
[[ -x $MAESTRO ]] || fail "Maestro is not installed: see docs/testing.md#maestro"

if ! devices=$(timeout 10 adb devices 2>&1); then
  fail "adb did not answer within 10 s. The (Windows) ADB server is probably hung: end adb.exe in Task Manager,
           or in PowerShell run: adb kill-server; adb start-server. Then retry. (Avoid adb root before e2e runs.)"
fi
serials=$(awk 'NR > 1 && $2 == "device" {print $1}' <<<"$devices")
[[ -n $serials ]] || fail "no emulator/device is online (adb devices):
$devices"
(($(wc -l <<<"$serials") == 1)) || fail "more than one device is online; Maestro would pick one at random:
$serials"
timeout 10 adb shell pm path com.heloyu.app >/dev/null 2>&1 ||
  fail "the Heloyu development build is not installed: run make android once"

# Memory: the debug build can miss Android's 5 s input deadline (ANR) when the emulator is short of memory.
avail_kib=$(timeout 10 adb shell "awk '/^MemAvailable:/ {print \$2}' /proc/meminfo" 2>/dev/null | tr -d '\r' || true)
if [[ $avail_kib =~ ^[0-9]+$ ]] && ((avail_kib < 1536 * 1024)); then
  echo "preflight: warning: only $((avail_kib / 1024)) MiB available on the emulator; flows may hit ANRs." >&2
fi

# The emulator runs on the Windows host (WSL setup). When the host is short of memory, the emulator is paged out
# and the debug build hits ANRs or crawls; on 2026-12-19 a run with ~2 GB available ended in an ANR and a Docker
# Desktop restart. Fail fast instead of starting a run that cannot be trusted. Override: E2E_LOW_MEMORY_OK=1.
min_host_mib=${E2E_MIN_HOST_MEMORY_MIB:-3072}
if command -v powershell.exe >/dev/null 2>&1; then
  host_mib=$(timeout 20 powershell.exe -NoProfile -Command \
    "(Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes" 2>/dev/null | tr -d '\r' || true)
  if [[ $host_mib =~ ^[0-9]+$ ]] && ((host_mib < min_host_mib)); then
    msg="only $host_mib MiB of memory available on the Windows host (need $min_host_mib): close other apps or stacks first"
    [[ ${E2E_LOW_MEMORY_OK:-0} == 1 ]] && echo "preflight: warning: $msg" >&2 || fail "$msg (or set E2E_LOW_MEMORY_OK=1)."
  fi
fi
echo "preflight: device $serials ready${host_mib:+ (host: $host_mib MiB available)}"
