# 13 — RTX node: GPU test results, network faults and autostart

Findings from the RTX node (Profile C, [11](11-rtx-linux-node.md)) on
2026-12-16: the first PMAP-IFS GPU test run, why package downloads kept
timing out, and why WSL did not come back after a Windows reboot. Each
section ends with how to recover.

> **Status:** everything here was measured or changed on one machine
> (Windows 11, WSL 3.0.5, distro `RTXG-Linux`, RTX 5060 Ti 16 GB, 56 GB RAM
> for WSL). The autostart task was test-run while WSL was already up; it has
> **not yet been proven across a real reboot**.

## 1. PMAP-IFS GPU tests, stage 1

Command (run 2026-12-15 22:39 → 2026-12-16 02:09, log
`~/pmap-runs/test-device-stage1.log`, memory trace `…stage1.mem` sampled
every 15 s as `time  host-RAM-MB  VRAM-MiB`):

```bash
source ~/pmap-runs/gpu_env.sh      # CUDA 13.4 from NVIDIA HPC SDK 26.11, GT4PY_PARALLEL_JOBS=2
cd ~/pmap-ifs && .venv/bin/python -m pytest -q -rs -m device tests --durations=15
```

| | Result |
|---|---|
| Outcome | **95 passed, 4 failed, 90 skipped** (14 329 deselected); exit 1 |
| Wall time | 3 h 29 min (pytest: 11 330 s) |
| Peak host RAM | **56 068 MB of 56 241 MB** at 23:24 — the limit |
| Peak VRAM | **1 047 MiB of 16 311 MiB** |
| ecTrans | 1.8.0 (`e0432f0`) |

**All 4 failures are compilation, not numerics.** Each died with
`gcc: fatal error: Killed signal terminated program cc1plus` while `nvcc`
built the GT4Py `gtgpu` extension for CloudSC (cy50r1) — the kernel's
out-of-memory killer:

| Failed test | Time before kill |
|---|---|
| `test_cloudsc_backend_parity::test_gpu_cloudsc_within_vendor_envelope[float64]` | 2 797 s |
| `test_physics_host_inputs_device_fields::test_the_mixed_cascade_on_a_device_runner` | 2 628 s |
| `test_cloudsc_backend_parity::test_gpu_cloudsc_within_vendor_envelope[float32]` | 2 567 s |
| `test_cloudsc_start_temperature_device_parity::test_device_inv_cloudsc_matches_host_inv_for_both_mirror_settings` | 2 552 s |

**Compile vs GPU time.** The durations include GT4Py JIT compilation; the
log does not separate compilation from kernel execution, so no pure GPU
execution time can be quoted. The passing GPU-vs-CPU parity tests took
575 s (convection) and 181 s (VDF + gravity-wave drag), compilation
included; the device-field tests (remap, state packing, field store) ran in
0.2–5 s each.

**Numerical correctness.** Every test that compiled passed, including the
bit-for-bit host/device parity tests (conservative remap, lagged guess,
block-pool loading) and the convection and VDF/GWD GPU-vs-CPU parity tests.
CloudSC GPU parity is **unverified**: its four tests never got past
compilation. VRAM was never a constraint.

**Skips (90)** are expected for this build: `pmap_ifs_sl_kernels` built
without the Kokkos device backend (`-DSLK_KOKKOS=ON`), optional modules not
installed (`ecland_porting`, `stencil_validation`, `ecrad_versions`,
`multio`, `pyfdb`, `healpy`), no `IFS_INPUTS`/`FESOM_INPUTS`, and — at the
time — no git checkout at `~/pmap-ifs`.

**Next run.** `~/pmap-ifs` is now a git checkout of the updated `main`
(strict-FP fix set, CI action pins, merged 2026-12-16). Its rebuild failed on
network timeouts (section 2), so there are no results for it yet. Before
re-running, cut compiler memory: `GT4PY_PARALLEL_JOBS=1` (2 was already down
from 10, which also hit the out-of-memory killer), and run the CloudSC tests on
their own (`-k cloudsc`) with nothing else heavy running.

## 2. DNS and IPv6 failures

**Symptom.** `make build` of the new `main` failed twice (15:01–15:13 and
15:20–15:22): `uv` could not download `eckitlib` ("network timeout") and could
not fetch `https://pypi.org/simple/pytest/` ("connection error … timed out").

**Cause: DNS forwarding, not IPv6.** Tailscale in WSL has MagicDNS on
(`CorpDNS: true`), so `/etc/resolv.conf` points at `100.100.100.100`, and
`tailscaled` forwards everything else to WSL's DNS proxy `10.255.255.254`
(mirrored networking → Windows). That hop timed out repeatedly:
`journalctl -u tailscaled` logged **122 forwarding timeouts at 14:00–15:00
and 91 at 15:00–16:00**, against at most 22 in any other hour since
2026-12-14 (usually 0–6), plus
`health(warnable=dns-forward-failing)`. The build failures fall exactly in
that window. Afterwards every resolver answered in ≤ 0.1 s.

**IPv6.** The node has no global IPv6 address or default IPv6 route (only
Tailscale ULAs), but servers such as `pypi.org` and `api.anthropic.com` return
AAAA records. Today an IPv6 connect fails at once (`ENETUNREACH`) and clients
fall back to IPv4, so IPv6 is not what broke the build. (`curl -6` still took
12 s to give up, which is why it looked suspicious earlier.) IPv6 was **not**
disabled.

**Recovery, in order of preference:**

1. Re-run the failed step: the fault is intermittent.
   `export UV_HTTP_TIMEOUT=120` helps `uv` ride out slow lookups.
2. Check the forwarder: `journalctl -u tailscaled --since -1h | grep -c "deadline exceeded"`.
3. Lasting fix (not applied, it changes Tailscale's settings — needs
   approval): `sudo tailscale set --accept-dns=false` in WSL. WSL then uses its
   own DNS proxy directly, and tailnet names still resolve through Windows'
   Tailscale. Undo with `--accept-dns=true`.

## 3. IPv4 preference for Claude Code

Claude Code 2.1.347 is a native build on Bun 1.5.0, not Node. It had been
started with `NODE_OPTIONS=--dns-result-order=ipv4first`, typed in one
terminal only, so it was lost on every new shell. Its live connections were
all IPv4, but with no IPv6 route that is the result either way, so **whether
Bun honours this option could not be confirmed**. It is harmless, so it is now
persistent for Claude Code only, through a function in `~/.bashrc` (backup:
`~/.bashrc.bak-20261216`):

```bash
claude() { NODE_OPTIONS="${NODE_OPTIONS:+$NODE_OPTIONS }--dns-result-order=ipv4first" command claude "$@"; }
```

Commands that Claude runs inherit it too. Remove the function to undo.

## 4. WSL autostart after a Windows reboot

**Why it failed.** The scheduled task "Start RTXG WSL Server" had not run
since 2026-11-06 because it:

- started distro `Ubuntu-24.04`, but the distro is called `RTXG-Linux`;
- ran as an Azure AD account, not the local account that owns the distro;
- had a boot trigger but "run only when the user is logged on", and
  automatic logon is off, so at boot there was no session for it.

**Fix (applied).** [`config/windows/fix-rtxg-wsl-autostart.ps1`](../config/windows/fix-rtxg-wsl-autostart.ps1)
re-registers the task: `wsl.exe -d RTXG-Linux -u pad --exec /bin/true`, as
the local user with logon type S4U (runs without anyone logged on, no stored
password), triggered **at startup (+45 s) and at logon (+20 s)**, 5 retries
one minute apart. A manual run returned 0. Inside WSL, `systemd` starts
`tailscaled`, `ssh.socket` (port 2222) and `ollama`, and `.wslconfig`'s
`instanceIdleTimeout=-1` keeps the distro up after `wsl.exe` exits.

**Both Tailscale identities survive.** WSL's node (`rtxg`) keeps its state
in the distro (`/var/lib/tailscale`); Windows' node (`rtxg-1`) is a Windows
service set to Automatic with unattended mode on (`ForceDaemon: true`). Nothing
here logs either out. Never `tailscale logout`, `wsl --unregister` or
re-import the distro, or that node gets a new identity.

**Verify after the next reboot (before logging in, from another device):**
`ssh -p 2222 pad@rtxg` over Tailscale. If it fails until someone logs in,
S4U did not start WSL. The logon trigger still covers that case, or turn on
automatic logon.

**Recovery checklist** when the node is unreachable:

1. Phone → Tailscale app: is `rtxg` online? If only `rtxg-1` is, Windows is
   up but WSL is not.
2. Remote-desktop to `rtxg-1` (or log in locally) and run
   `wsl -d RTXG-Linux --exec /bin/true`, or `Start-ScheduledTask "Start RTXG WSL Server"`.
3. In WSL: `systemctl status tailscaled ssh.socket`; `tailscale status`.
4. Connect SSH clients to the `rtxg` node, port 2222, not to `rtxg-1`.
