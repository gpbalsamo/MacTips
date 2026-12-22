#!/usr/bin/env bash
# build_wrf_wsl.sh — build WRF (ARW, real-data, MPI) and WPS in user space on
# Ubuntu/WSL2, using the CMake build, so neither csh nor sudo is needed.
# Measured on RTXG (2026-12-14): WRF 4.8.1 builds in ~4 min on 10 cores.
#
# Usage:
#   ./scripts/build_wrf_wsl.sh PREFIX            e.g. ~/wrf
#
# Needs (apt, see docs/11 §3 and scripts/bootstrap_wsl.sh): gfortran, gcc,
# cmake >= 3.20, openmpi-bin, libopenmpi-dev, libnetcdf-dev, libnetcdff-dev,
# libpng-dev, zlib1g-dev, m4, perl, curl.
#
# Result:
#   PREFIX/src/WRFV<ver>/_build/_install/run/{real.exe,wrf.exe,...}
#   PREFIX/src/WPS-<ver>/_build/_install/bin/{geogrid.exe,ungrib.exe,metgrid.exe}
#
# Not downloaded here (large; fetch when needed, see docs/12 §10):
#   static geography  https://www2.mmm.ucar.edu/wrf/src/wps_files/geog_high_res_mandatory.tar.gz (2.8 GB → 29 GB)
#   GFS 0.25° forcing  https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.YYYYMMDD/HH/atmos/gfs.tHHz.pgrb2.0p25.fFFF
set -eu

PREFIX=${1:?usage: $0 PREFIX}
WRF_VER=${WRF_VER:-4.8.1}
WPS_VER=${WPS_VER:-4.7.0}
NP=${NP:-$(nproc)}

mkdir -p "$PREFIX/src" "$PREFIX/downloads"
PREFIX=$(cd "$PREFIX" && pwd)
cd "$PREFIX"

# Resumable download that cannot hang: aborts below 10 kB/s for 60 s, then retries.
fetch() {
    local url=$1 out=$2 i
    [ -s "$out" ] && return 0
    for i in $(seq 1 20); do
        if curl -sS -L -C - --connect-timeout 30 --speed-limit 10000 --speed-time 60 -o "$out.part" "$url"; then
            mv "$out.part" "$out"; return 0
        fi
        echo "retry $i: $url" >&2; sleep $((i < 6 ? 5 * i : 30))
    done
    echo "download failed: $url" >&2; return 1
}

fetch "https://github.com/wrf-model/WRF/releases/download/v$WRF_VER/v$WRF_VER.tar.gz" "downloads/WRF-v$WRF_VER.tar.gz"
fetch "https://github.com/wrf-model/WPS/archive/refs/tags/v$WPS_VER.tar.gz" "downloads/WPS-v$WPS_VER.tar.gz"

export NETCDF=${NETCDF:-/usr}
export HWLOC_COMPONENTS=-gl     # avoids the mpirun hang under WSLg (docs/11 §5)

# --- WRF --------------------------------------------------------------------
WRF_DIR="$PREFIX/src/WRFV$WRF_VER"
[ -d "$WRF_DIR" ] || tar -C src -xzf "downloads/WRF-v$WRF_VER.tar.gz"
cd "$WRF_DIR"
if [ ! -x _build/_install/run/wrf.exe ]; then
    ./configure_new -x -p "GNU (gfortran/gcc)" -d _build -i _install -- \
        -DWRF_CORE=ARW -DWRF_NESTING=BASIC -DWRF_CASE=EM_REAL \
        -DUSE_MPI=ON -DUSE_OPENMP=OFF -DCMAKE_BUILD_TYPE=Release
    cmake --build _build -j "$NP"
    cmake --install _build
fi
WRF_ROOT="$WRF_DIR/_build/_install"
test -x "$WRF_ROOT/run/wrf.exe" && test -x "$WRF_ROOT/run/real.exe"
echo "WRF ok: $WRF_ROOT/run"

# --- WPS --------------------------------------------------------------------
cd "$PREFIX"
WPS_DIR="$PREFIX/src/WPS-$WPS_VER"
[ -d "$WPS_DIR" ] || tar -C src -xzf "downloads/WPS-v$WPS_VER.tar.gz"
cd "$WPS_DIR"
if [ ! -x _build/_install/bin/metgrid.exe ]; then
    # WPS's CMake accepts only JasPer 1.900.x, so build its bundled copy
    # (BUILD_EXTERNALS). The bundled JasPer's include path is not passed to the
    # GRIB2 decoder, hence the explicit -I.
    G="$WPS_DIR/_build/_install/grib2"
    ./configure_new -x -p "gfortran" -d _build -i _install -- \
        -DBUILD_EXTERNALS=ON -DUSE_MPI=OFF -DCMAKE_BUILD_TYPE=Release \
        -DWRF_ROOT="$WRF_ROOT" -DCMAKE_C_FLAGS="-I$G/include"
    cmake --build _build -j "$NP"
    cmake --install _build
fi
for e in geogrid ungrib metgrid; do test -x "_build/_install/bin/$e.exe"; done
echo "WPS ok: $WPS_DIR/_build/_install/bin"
