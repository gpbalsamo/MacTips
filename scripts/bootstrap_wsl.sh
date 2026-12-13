#!/usr/bin/env bash
# bootstrap_wsl.sh — check (and optionally install) the Ubuntu-on-WSL2
# scientific toolchain described in docs/11-rtx-linux-node.md.
#
# Usage:
#   ./scripts/bootstrap_wsl.sh --check     read-only report (the default)
#   ./scripts/bootstrap_wsl.sh --install   print the plan, ask, then install
#   ./scripts/bootstrap_wsl.sh --help
#
# Safety:
#   * Nothing is installed unless you pass --install AND type "yes" when asked.
#   * The exact command is printed before you are asked.
#   * --install uses sudo for apt-get only, and refuses to run outside
#     Ubuntu/Debian. It never edits .wslconfig, /etc/wsl.conf, shell start-up
#     files, the NVIDIA driver or Ollama: those are reported with the fix.
#
# Exit status (--check): 0 if every required item passes, 1 otherwise.
set -u

# docs/11 §3 (keep the two lists in step)
PACKAGES="build-essential gfortran cmake ninja-build pkg-config openmpi-bin libopenmpi-dev libnetcdf-dev libnetcdff-dev netcdf-bin libeccodes-dev libeccodes-tools libaec-dev cdo python3-venv zstd"
NVSMI=/usr/lib/wsl/lib/nvidia-smi
FAIL=0

usage() {
    sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
}

report() {
    printf '%-9s %-18s %s\n' "$1" "$2" "$3"
}

fail() {
    report "$1" "$2" "$3"
    FAIL=1
}

MODE=check
case "${1:-}" in
    ""|--check) MODE=check ;;
    --install)  MODE=install ;;
    -h|--help)  usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
esac

echo "== Platform =="
report info system "$(uname -sm)"
if [ -r /etc/os-release ]; then
    . /etc/os-release
    report info distribution "${PRETTY_NAME:-unknown}"
fi
report info cpus "$(nproc)"
report info memory_GiB "$(awk '/MemTotal/ {printf "%.0f", $2/1048576}' /proc/meminfo) (the WSL limit, set in the Windows .wslconfig)"
if grep -qi microsoft /proc/version 2>/dev/null; then
    report PASS wsl "running under WSL"
else
    report WARN wsl "not WSL; this script targets Ubuntu on WSL2 (docs/11)"
fi
echo

echo "== WSL settings =="
if grep -Eq '^[[:space:]]*systemd[[:space:]]*=[[:space:]]*true' /etc/wsl.conf 2>/dev/null; then
    report PASS systemd "enabled in /etc/wsl.conf"
else
    fail MISSING systemd "add [boot] systemd=true to /etc/wsl.conf, then 'wsl --shutdown' (docs/11 §2)"
fi
if command -v wslinfo >/dev/null 2>&1; then
    nm=$(wslinfo --networking-mode 2>/dev/null)
    if [ "$nm" = mirrored ]; then
        report PASS networking "mirrored"
    else
        report WARN networking "${nm:-unknown}; docs/11 §2 uses networkingMode=mirrored"
    fi
fi
if [ "${HWLOC_COMPONENTS:-}" = "-gl" ]; then
    report PASS HWLOC_COMPONENTS "-gl (prevents the mpirun hang under WSLg)"
else
    fail MISSING HWLOC_COMPONENTS "add 'export HWLOC_COMPONENTS=-gl' to ~/.profile (docs/11 §5)"
fi
echo

echo "== GPU =="
if [ -x "$NVSMI" ]; then
    gpu=$("$NVSMI" --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null | head -n 1)
    if [ -n "$gpu" ]; then
        report PASS nvidia-smi "$gpu"
        link=$("$NVSMI" --query-gpu=pcie.link.gen.current,pcie.link.width.current --format=csv,noheader 2>/dev/null | head -n 1)
        report info pcie-link "gen,width = $link (idle may show a lower gen; check under load, docs/11 §7)"
        width=$(printf '%s' "$link" | awk -F', *' '{print $2}')
        if [ "$width" = 1 ]; then
            report WARN pcie-link "x1: see docs/11 §7 before trusting GPU benchmarks"
        fi
    else
        fail FAIL nvidia-smi "present but no GPU reported; check the Windows NVIDIA driver"
    fi
else
    report OPTIONAL nvidia-smi "not found at $NVSMI (no NVIDIA GPU or driver on Windows)"
fi
echo

echo "== apt packages (docs/11 §3) =="
MISSING_LIST=""
if command -v dpkg-query >/dev/null 2>&1; then
    for p in $PACKAGES; do
        if dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'install ok installed'; then
            report PASS "$p" "installed"
        else
            fail MISSING "$p" "not installed"
            MISSING_LIST="$MISSING_LIST $p"
        fi
    done
else
    fail MISSING dpkg "not a Debian/Ubuntu system; install the equivalents by hand"
fi
echo

echo "== Ollama (optional, docs/11 §4) =="
if command -v ollama >/dev/null 2>&1; then
    report PASS ollama "$(ollama --version 2>/dev/null | tail -n 1)"
    listen=$(ss -ltn 2>/dev/null | awk '$4 ~ /:11434$/ {print $4}' | head -n 1)
    case "$listen" in
        127.0.0.1:11434|"[::1]:11434") report PASS ollama-bind "$listen (loopback only)" ;;
        "") report WARN ollama-bind "not listening; 'systemctl status ollama'" ;;
        *)  report WARN ollama-bind "$listen is reachable from the network; bind to 127.0.0.1 (docs/09)" ;;
    esac
else
    report OPTIONAL ollama "not installed (docs/11 §4 has the installer and checks)"
fi
echo

if [ "$MODE" = check ]; then
    if [ -n "$MISSING_LIST" ]; then
        echo "Missing packages can be installed with: $0 --install"
    fi
    exit "$FAIL"
fi

# --install
if ! command -v apt-get >/dev/null 2>&1; then
    echo "--install needs apt-get (Ubuntu/Debian). Nothing was changed." >&2
    exit 1
fi
if [ -z "$MISSING_LIST" ]; then
    echo "All apt packages are already installed. Nothing to do."
    echo "Items marked MISSING above (if any) are settings to fix by hand."
    exit 0
fi
echo "== Install plan =="
echo "sudo apt-get update"
echo "sudo apt-get install -y$MISSING_LIST"
echo
printf 'Type "yes" to run these commands: '
read -r answer
if [ "$answer" != yes ]; then
    echo "Not confirmed. Nothing was changed."
    exit 1
fi
sudo apt-get update && sudo apt-get install -y $MISSING_LIST
status=$?
echo
echo "apt-get finished with status $status. Re-run '$0 --check' to confirm."
exit "$status"
