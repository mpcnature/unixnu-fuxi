#!/usr/bin/env bash
# Collect the facts the fuxi port needs from the phone, read-only.
#
# Nothing here writes to the device: it is `getprop`, `cat` and `getvar`. Run it from any OS with adb
# and fastboot installed, with the phone booted into Android for the adb part and into the bootloader
# for the fastboot part.
#
#   scripts/collect-device-facts.sh                 # adb part -> device-facts.txt
#   scripts/collect-device-facts.sh --fastboot      # bootloader part -> device-facts-fastboot.txt
#
# The output is what P1 and G2 need: whether PAC is advertised, whether the bootloader is unlocked, and
# the memory map (which needs root; without it the stock device tree is the fallback).
set -uo pipefail

mode=${1:-adb}

if [ "$mode" = "--fastboot" ]; then
  out=device-facts-fastboot.txt
  {
    echo "# fuxi bootloader facts $(date -u +%FT%TZ)"
    echo "## devices"
    fastboot devices
    for var in product variant unlocked current-slot slot-count secure bootloader-version; do
      printf '## %s: ' "$var"
      fastboot getvar "$var" 2>&1 | head -n 1
    done
  } | tee "$out"
  echo "wrote $out"
  exit 0
fi

out=device-facts.txt
{
  echo "# fuxi device facts $(date -u +%FT%TZ)"
  echo "## adb devices"
  adb devices
  echo "## identity"
  for prop in ro.product.device ro.product.model ro.product.name ro.build.version.release \
              ro.build.version.incremental ro.build.fingerprint ro.boot.hardware ro.boot.hardware.sku; do
    printf '%s = ' "$prop"
    adb shell getprop "$prop" 2>&1 | tr -d '\r'
  done
  echo "## boot state"
  for prop in ro.boot.verifiedbootstate ro.boot.flash.locked ro.boot.veritymode ro.secureboot.lockstate; do
    printf '%s = ' "$prop"
    adb shell getprop "$prop" 2>&1 | tr -d '\r'
  done
  echo "## cpu"
  adb shell 'grep -m1 -i "^Features" /proc/cpuinfo' 2>&1 | tr -d '\r'
  echo "## pac flags (paca/pacg advertise ARMv8.3 pointer authentication)"
  if adb shell 'grep -m1 -i "^Features" /proc/cpuinfo' 2>/dev/null | grep -q 'paca'; then
    echo "paca present"
  else
    echo "paca absent or unreadable (not conclusive: the kernel may not report it)"
  fi
  echo "## memory map (needs root)"
  adb shell 'cat /proc/iomem' 2>&1 | tr -d '\r' | head -n 80
  echo "## block devices (needs root)"
  adb shell 'ls -l /dev/block/by-name' 2>&1 | tr -d '\r' | head -n 40
  echo "## kernel"
  adb shell 'uname -a' 2>&1 | tr -d '\r'
} | tee "$out"
echo "wrote $out"
