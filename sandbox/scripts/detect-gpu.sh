#!/usr/bin/env bash
# Run on the host. Finds the GPUs and writes .env for compose.
# renderD128 is only "the first render node", so go by PCI vendor, not by number.
set -euo pipefail
cd "$(dirname "$0")/.."
SYS="${SYS_DRM:-/sys/class/drm}" # overridable for testing
intel="" nvidia=""
echo "Render nodes:"
for n in "$SYS"/renderD*; do
  [ -e "$n/device/vendor" ] || continue
  dev="/dev/dri/$(basename "$n")"
  pci="$(basename "$(readlink -f "$n/device")")"
  drv="$(basename "$(readlink -f "$n/device/driver" || echo unknown)")"
  case "$(cat "$n/device/vendor")" in
    0x8086)
      # Integrated graphics sit at 00:02.0. Prefer any other Intel GPU, i.e. the Arc card.
      if [ "$pci" = 0000:00:02.0 ]; then
        kind="Intel (integrated)" intel="${intel:-$dev}"
      else
        kind="Intel" intel="$dev"
      fi
      ;;
    0x10de) kind="NVIDIA" nvidia=1 ;;
    *) kind="other" ;;
  esac
  echo "  $dev  $pci  $kind  driver=$drv"
done
[ -n "$intel$nvidia" ] || echo "  no Intel or NVIDIA node found"

gid=""
if [ -n "$intel" ] && [ -e "$intel" ]; then gid="$(stat -c %g "$intel")"; fi

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "NVIDIA: $(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | paste -sd';')  (Blender 5.3 needs driver 580+)"
  if command -v nvidia-ctk >/dev/null 2>&1 && nvidia-ctk cdi list 2>/dev/null | grep -q nvidia.com/gpu; then
    echo "NVIDIA CDI: ready"
  else
    echo "NVIDIA CDI: no devices listed. Install the NVIDIA Container Toolkit 1.18+ (see README.md)"
  fi
fi

{
  # Keep any other settings already in .env.
  if [ -f .env ]; then grep -vE '^(INTEL_RENDER_NODE|RENDER_GID)=' .env || true; fi
  if [ -n "$intel" ]; then echo "INTEL_RENDER_NODE=$intel"; fi
  if [ -n "$gid" ]; then echo "RENDER_GID=$gid"; fi
} >.env.tmp
mv .env.tmp .env
echo
echo "Wrote .env:"
sed 's/^/  /' .env
