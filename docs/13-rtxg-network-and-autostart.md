# 13 — RTX node: GPU test results, network faults and autostart

Findings from the RTX node (Profile C, [11](11-rtx-linux-node.md)) on
2026-12-16: the first PMAP-IFS GPU test run, why package downloads kept
timing out, and why WSL did not come back after a Windows reboot. Each
section ends with how to recover.

> **Status:** everything here was measured or changed on one machine
> (Windows 11, WSL 3.0.5, distro `RTXG-Linux`, RTX 5060 Ti 16 GB, 56 GB RAM
> for WSL until 20:10, 60 GB after; section 5). The autostart task was test-run while WSL was already up; it has
> since been proven across a real reboot (2026-12-18, section 7).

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

## 5. Evening changes and stability check (2026-12-16, 20:10–20:35 UTC)

Changes made after section 2 was written, each with its rollback:

| Change | Why | Rollback |
|---|---|---|
| `/etc/gai.conf`: added `precedence ::ffff:0:0/96  100` (by the user, with sudo) | make getaddrinfo return IPv4 addresses first. With hindsight (section 2) the build failures were DNS forwarding timeouts, so this is a precaution, not the fix. IPv6 is still enabled | `sudo sed -i '/^precedence ::ffff:0:0\/96  100$/d' /etc/gai.conf` |
| `.wslconfig` `memory=56GB` → `memory=60GB` (by the user, then `wsl --shutdown`) | more room for the GT4Py/nvcc CloudSC compile, which hit 56 GB (section 1) | edit `%USERPROFILE%\.wslconfig` back to `memory=56GB`, then `wsl --shutdown` with nothing running |
| New SSH key `~/.ssh/id_ed25519_github` and a `Host github.com` block in `~/.ssh/config`; public key added on GitHub as **RTXG-Gp**, SSO-authorised for ecmwf | `git clone`/`pull` of `ecmwf/pmap-ifs` without the pending fine-grained token | delete RTXG-Gp at github.com/settings/keys; `rm ~/.ssh/id_ed25519_github*`; remove the block from `~/.ssh/config` |
| `~/pmap-ifs` replaced by a git clone of `main` (`b7d2e2a`); the ZIP copy kept as `~/pmap-ifs-zip-20261215` | catch up with merged PRs (strict-FP fix set) | `mv ~/pmap-ifs ~/pmap-ifs-git && mv ~/pmap-ifs-zip-20261215 ~/pmap-ifs` |
| `~/pmap-runs/gt4py_jobs/sitecustomize.py` on `PYTHONPATH` via `~/pmap-runs/gpu_env.sh`, setting GT4Py `parallel_jobs` from `GT4PY_PARALLEL_JOBS` (default 2) | GT4Py compiles with one job per core (10), which exhausted memory | remove the last line of `gpu_env.sh`; delete the directory. pmap-ifs code is unchanged |

The rebuilt `main` finished at 20:25: `build OK`, `sl_kernels OK`.

**Connectivity, measured after the WSL restart at 20:11:**

- DNS forwarding (`tailscaled` → `10.255.255.254`) timed out **123 times
  between 20:17 and 20:24**, while Tailscale and WSL both rewrote
  `/etc/resolv.conf` (`resolve.conf was trampled` at 20:20, a link change
  at 20:24), and **not once after 20:24**. Lookups fail for the first
  ~15 minutes after a WSL start, then settle. Allow for that before
  starting downloads, or apply the `--accept-dns=false` fix in section 2.
- 5-minute test, 20:25–20:31, every 15 s, to `api.anthropic.com`,
  `github.com`, `pypi.org` and `files.pythonhosted.org`:
  - DNS: **80/80 lookups** OK, with both `getent` and Python.
  - HTTPS: **79/80** OK; mean 0.14–0.34 s, PyPI 0.88 s.
  - The one failure was a single PyPI request at 20:30:41 that stalled for
    15 s after DNS had answered.
  - A repeat of 12 PyPI requests at 20:31–20:32: 12/12 OK, 0.13–0.53 s,
    all IPv4.
- IPv6: every `curl -6` failed at once, as expected with no IPv6 route.

**SSH.** `ssh` is enabled and active, listening on port 2222; the phone
reached it over Tailscale during the session.

**Autostart.** `Get-ScheduledTask` run from WSL (not elevated) does not show
"Start RTXG WSL Server", so the task from section 4 could not be confirmed
from here. Today's WSL start at 20:11 was the manual one after
`wsl --shutdown`, not a reboot, so autostart was still unproven then (proven 2026-12-18, section 7). The two
`FIAB CA-BRIS` tasks (daily run, prefetch) are **Disabled**.

**Memory headroom for Windows.** Windows sees 63.7 GB. With
`memory=60GB`, about **3.7 GB is left for Windows when WSL is full**, which
is tight. At 20:30 WSL used 4.1 GB and Windows had 48.8 GB free. The
CloudSC compile at one job at a time is expected to need well under
40 GB, so 60 GB should not be reached. If Windows becomes sluggish
during heavy WSL work, go back to 56–58 GB.

**CUDA.**
- `nvidia-smi`: RTX 5060 Ti, driver 616.56, 16,311 MiB, **PCIe Gen 4 ×8,
  0 replays, 0 rollovers**, which is the healthy baseline after the
  December repair.
- PyTorch 2.10 (cu130) in the Varda venv: device found (compute capability
  12.0); an 8192² FP32 matmul ran at 16.0 TFLOP/s (17.7 in the longer
  December baseline), with relative error 2.5e-6 against FP64.

## 6. WSL clock running slow (2026-12-18)

**Symptom.** MPAS's timers read 6 to 9 % less than the wall clock. Over one
minute, WSL's `CLOCK_MONOTONIC`, which most programs use for timing, ran at
0.912 of the Windows rate; `CLOCK_MONOTONIC_RAW` was correct. The log has
about 2,200 to 2,400 `Clock change detected` entries on most days since
2026-12-14.

**Cause.** Two time syncs were fighting: Ubuntu's `systemd-timesyncd` (NTP)
stepped the time by about 3 s every 32 s, and WSL's own sync to the Windows
clock pulled it back by changing the clock rate (kernel `tick` 9498 instead
of 10000).

**Test.** With `systemd-timesyncd` stopped, the rate returned to 1.0000 of
Windows within about 20 s, with a 1 ms offset and `tick` 9999.

| Action | Command |
|---|---|
| Stop until the next WSL start | `sudo systemctl stop systemd-timesyncd` |
| Make it permanent (**applied by the user 2026-12-18**) | `sudo systemctl disable --now systemd-timesyncd` |
| Rollback | `sudo systemctl enable --now systemd-timesyncd` |

WSL then follows the Windows clock, so Windows must be synchronised itself.
It was not: on 2026-12-18 the Windows Time service was stopped and Windows
was 2.37 s behind `time.windows.com`, which is why the two syncs disagreed.
Fix, in an administrator PowerShell (**applied by the user 2026-12-18**):

```powershell
Set-Service w32time -StartupType Automatic
Start-Service w32time
w32tm /resync
```

`w32tm /resync` first answered "no time data was available"; the service
synchronised by itself shortly after. Check with `w32tm /query /status`.
Rollback (the original start type was Manual):
`Stop-Service w32time; Set-Service w32time -StartupType Manual`.

**After both changes:** Windows within 3 ms of `time.windows.com`, WSL clock
rate 1.0000, and no clock corrections during a 7-minute MPAS run. Also
correct after a reboot (section 7). PyTorch, 8192² FP32 matmul, timed with
`CLOCK_MONOTONIC_RAW`: 17.1 to 17.3 TFLOP/s.

**Earlier timings** on RTXG that used this clock may be too short by up to
about 9 %, and speeds too high by as much. Elapsed times from
`/usr/bin/time` and log timestamps follow the corrected time of day.

## 7. Reboot test (2026-12-18)

Windows was restarted at 23:51:16. WSL started at 23:52:09, 53 s later,
which fits the task's start-up trigger (+45 s). The user connected over SSH
from an iPad at 23:52:21, 65 s after Windows started.
At 23:54 nobody had logged in to Windows yet (sign-in screen only), so WSL
starts without a Windows login.

| Check after the reboot | Result |
|---|---|
| `ssh.socket`, `tailscaled`, `ollama` | active, no failed units |
| `systemd-timesyncd` | stays off |
| Windows Time, Windows Tailscale | running, automatic |
| WSL clock | rate 1.0000, no corrections since boot |
| Windows clock | 0.61 s from `time.windows.com` three minutes after boot; check that it converges |
| GPU | PCIe Gen 4 ×8, 0 replays |
| HTTPS to Anthropic, GitHub, PyPI | all answered within 0.2 s |
| DNS | 13 Tailscale lookup errors in the first two minutes; lookups worked when checked at 23:54 |
