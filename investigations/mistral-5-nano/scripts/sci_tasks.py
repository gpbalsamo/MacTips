#!/usr/bin/env python3
"""Scientific coding tasks with deterministic validators, for any local
OpenAI-compatible server (llama-server, NInfer ninfer-serve).

Seven single-turn tasks, all self-contained (synthetic code written for this
benchmark; no ECMWF or other proprietary code):

  fortran_thomas        write a Fortran tridiagonal (Thomas) solver
  fortran_conservation  fix a water-conservation bug in a Fortran diffusion step
  fortran_index_bug     name the line with an out-of-bounds index
  python_bucket_leak    fix a leaking land-column bucket model
  python_upwind         write a conservative periodic upwind advection step
  reason_latent_heat    evaporation -> latent heat flux (one-decimal answer)
  reason_cfl            explicit-advection CFL time-step limit (one decimal)

Validators compile/run the returned code in a temporary directory and
compare with a reference implementation. Tolerances are part of each task
definition (double-precision round-off scale), not a scientific acceptance
criterion.

Usage:
  sci_tasks.py --url http://127.0.0.1:8082/v1 --model nano --label ninfer-mtp2 \
      --repeats 3 --max-tokens 6144 --out results/sci_....jsonl [--task NAME ...]
"""
import argparse
import json
import re
import subprocess
import tempfile
import textwrap
import time
import urllib.request
from pathlib import Path

import numpy as np

FORTRAN_RULES = ("Return the complete Fortran source in a single ```fortran code block. "
                 "Use free-form Fortran 90 or later, `implicit none`, and real(8).")
PY_RULES = ("Return the complete Python code in a single ```python code block. "
            "Use only numpy.")

# ---------------------------------------------------------------- tasks

THOMAS_PROMPT = f"""Write a Fortran module named `tridiag` containing

    subroutine thomas(n, a, b, c, d, x)

that solves the tridiagonal linear system
    a(i)*x(i-1) + b(i)*x(i) + c(i)*x(i+1) = d(i),  i = 1..n
with the Thomas algorithm (a(1) and c(n) are not used). All arrays are
real(8), dimension(n), intent(in) except x which is intent(out). Do not
modify a, b, c or d (copy them if you need work space). {FORTRAN_RULES}"""

THOMAS_DRIVER = """
program t
  use tridiag
  implicit none
  integer, parameter :: n = 200
  real(8) :: a(n), b(n), c(n), d(n), x(n), a0(n), b0(n), c0(n), d0(n), r(n)
  integer :: i
  do i = 1, n
     a(i) = -1.0d0 - 0.3d0*sin(0.1d0*i); c(i) = -1.0d0 + 0.2d0*cos(0.07d0*i)
     b(i) = 2.5d0 + 0.5d0*sin(0.05d0*i)**2; d(i) = cos(0.13d0*i) + 0.01d0*i
  end do
  a0 = a; b0 = b; c0 = c; d0 = d
  call thomas(n, a, b, c, d, x)
  do i = 1, n
     r(i) = b0(i)*x(i) - d0(i)
     if (i > 1) r(i) = r(i) + a0(i)*x(i-1)
     if (i < n) r(i) = r(i) + c0(i)*x(i+1)
  end do
  print '(ES24.16)', maxval(abs(r)) / maxval(abs(d0))
  if (any(a /= a0) .or. any(b /= b0) .or. any(c /= c0) .or. any(d /= d0)) then
     print '(A)', 'INPUT_MODIFIED'
  end if
end program t
"""

CONS_SOURCE = """module soilwater
  implicit none
contains
  ! One explicit step of vertical water diffusion in a soil column with
  ! nl layers of thickness dz(k) [m], volumetric water content theta(k)
  ! [m3/m3] and interface diffusivity dif(k) [m2/s] between layers k and k+1
  ! (dif has nl-1 values). The top and bottom of the column are closed
  ! (zero flux). The column's total water sum(theta*dz) must be conserved.
  subroutine diffuse(nl, dz, dif, dt, theta)
    integer, intent(in) :: nl
    real(8), intent(in) :: dz(nl), dif(nl-1), dt
    real(8), intent(inout) :: theta(nl)
    real(8) :: flux(0:nl), dzm
    integer :: k
    flux(0) = 0.0d0
    flux(nl) = 0.0d0
    do k = 1, nl-1
       dzm = 0.5d0*(dz(k) + dz(k+1))
       flux(k) = -dif(k) * (theta(k+1) - theta(k)) / dzm   ! downward positive
    end do
    do k = 1, nl
       theta(k) = theta(k) + dt * (flux(k-1) - flux(k)) / dz(1)
    end do
  end subroutine diffuse
end module soilwater
"""

CONS_PROMPT = f"""The following Fortran routine should conserve the column's total
water sum(theta*dz) exactly (up to round-off), but it does not. Find the bug
and return the corrected module, keeping the module name, the subroutine
name, its interface and the flux sign convention unchanged.

```fortran
{CONS_SOURCE}```
{FORTRAN_RULES}"""

CONS_DRIVER = """
program t
  use soilwater
  implicit none
  integer, parameter :: nl = 12
  real(8) :: dz(nl), dif(nl-1), theta(nl), w0, w1
  integer :: k, s
  do k = 1, nl
     dz(k) = 0.05d0 * 1.25d0**(k-1)
     theta(k) = 0.15d0 + 0.2d0*exp(-0.3d0*k)
  end do
  do k = 1, nl-1
     dif(k) = 2.0d-7 * (1.0d0 + 0.5d0*sin(real(k,8)))
  end do
  w0 = sum(theta*dz)
  do s = 1, 2000
     call diffuse(nl, dz, dif, 600.0d0, theta)
  end do
  w1 = sum(theta*dz)
  print '(ES24.16)', abs(w1 - w0) / w0
  do k = 1, nl
     print '(ES24.16)', theta(k)
  end do
end program t
"""

INDEX_SOURCE = """\
subroutine smooth(n, x, y)
  implicit none
  integer, intent(in) :: n
  real(8), intent(in) :: x(n)
  real(8), intent(out) :: y(n)
  integer :: i
  y(1) = x(1)
  y(n) = x(n)
  do i = 2, n
     y(i) = 0.25d0*x(i-1) + 0.5d0*x(i) + 0.25d0*x(i+1)
  end do
end subroutine smooth
"""

INDEX_PROMPT = ("The Fortran routine below reads outside the bounds of an array for "
                "valid inputs (n >= 3). Line numbers are shown on the left.\n\n```\n"
                + "".join(f"{i+1:2d}  {l}\n" for i, l in enumerate(INDEX_SOURCE.splitlines()))
                + "```\n\nWhich line number contains the out-of-bounds access? End your "
                "reply with a final line of the form `ANSWER: <line number>`.")

BUCKET_SOURCE = '''import numpy as np

def run_bucket(precip, pet, smax, k_drain):
    """Single-bucket land column, daily step, all fluxes in mm/day.
    precip, pet: arrays of daily precipitation and potential evaporation.
    smax: bucket capacity [mm]; k_drain: linear drainage coefficient [1/day].
    Returns arrays (storage, evap, runoff, drainage), one value per day, with
    storage at the end of each day. Starts from storage = 0.5*smax.
    The water budget must close every day:
        storage[t] - storage[t-1] = precip[t] - evap[t] - runoff[t] - drainage[t]
    """
    n = len(precip)
    s = 0.5 * smax
    storage, evap, runoff, drain = (np.zeros(n) for _ in range(4))
    for t in range(n):
        s = s + precip[t]
        e = min(pet[t] * s / smax, s)
        s = s - e
        d = k_drain * s
        s = s - d
        r = 0.0
        if s > smax:
            s = smax
        storage[t], evap[t], runoff[t], drain[t] = s, e, r, d
    return storage, evap, runoff, drain
'''

BUCKET_PROMPT = f"""This Python land-column model loses water: its daily budget
does not close. Find and fix the bug so that the budget closes to round-off
every day, keeping the function name, arguments, return values, the order of
the processes (precipitation, evaporation, drainage, then saturation excess)
and the physics otherwise unchanged.

```python
{BUCKET_SOURCE}```
{PY_RULES}"""

UPWIND_PROMPT = f"""Write a Python function

    advect(q, u, dx, dt, nsteps)

for the 1-D periodic domain of len(q) cells of width dx [m]. q holds cell
mean concentrations; u is an array of the same length holding the velocity
[m/s] at the LEFT face of each cell (u[i] is the face between cell i-1 and
cell i, with u[0] the face between the last cell and cell 0); velocities may
be positive or negative. Apply `nsteps` explicit time steps of dt [s] of the
first-order upwind finite-volume scheme in flux form, so that sum(q)*dx is
conserved to round-off. Return the new array (do not modify q in place).
Assume the time step is stable. {PY_RULES}"""

LATENT_PROMPT = ("A grass surface evaporates 3.0 mm of water per day. Taking the latent "
                 "heat of vaporisation as 2.45e6 J/kg and the density of water as 1000 "
                 "kg/m3, what is the mean latent heat flux in W/m2? Give the value to one "
                 "decimal place and end your reply with a final line of the form "
                 "`ANSWER: <value>`.")

CFL_PROMPT = ("A 1-D explicit first-order upwind advection scheme is used on a grid with "
              "1.5 km spacing, and the maximum wind speed is 18 m/s. What is the largest "
              "time step in seconds that satisfies the CFL condition (Courant number "
              "at most 1)? Give the value to one decimal place and end your reply with a "
              "final line of the form `ANSWER: <value>`.")


# ---------------------------------------------------------------- validators

def code_block(text, lang):
    blocks = re.findall(r"```(\w*)\s*\n(.*?)```", text or "", re.S)
    want = [b for l, b in blocks if l.lower() in ((lang, "f90") if lang == "fortran" else (lang, "py"))]
    return (want or [b for _, b in blocks] or [None])[-1]


def answer_value(text):
    m = re.findall(r"ANSWER:\s*`?\s*([-+0-9.eE]+)", text or "")
    return m[-1] if m else None


def run(cmd, cwd, timeout=60):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr[-2000:]


def fortran(src, driver):
    with tempfile.TemporaryDirectory() as d:
        Path(d, "m.f90").write_text(src)
        Path(d, "t.f90").write_text(driver)
        rc, out, err = run(["gfortran", "-O2", "-fcheck=bounds", "-o", "t", "m.f90", "t.f90"], d)
        if rc:
            return None, "compile: " + err
        rc, out, err = run(["./t"], d)
        if rc:
            return None, "run: " + err
        return out, ""


def v_thomas(text):
    src = code_block(text, "fortran")
    if not src:
        return False, "no fortran block"
    out, err = fortran(src, THOMAS_DRIVER)
    if out is None:
        return False, err
    if "INPUT_MODIFIED" in out:
        return False, "inputs modified"
    res = float(out.split()[0])
    return res < 1e-10, f"relative residual {res:.2e}"


def cons_reference():
    nl = 12
    k = np.arange(1, nl + 1)
    dz = 0.05 * 1.25 ** (k - 1)
    th = 0.15 + 0.2 * np.exp(-0.3 * k)
    dif = 2.0e-7 * (1.0 + 0.5 * np.sin(np.arange(1, nl, dtype=float)))
    for _ in range(2000):
        flux = np.zeros(nl + 1)
        flux[1:nl] = -dif * (th[1:] - th[:-1]) / (0.5 * (dz[:-1] + dz[1:]))
        th = th + 600.0 * (flux[:-1] - flux[1:]) / dz
    return th


def v_conservation(text):
    src = code_block(text, "fortran")
    if not src:
        return False, "no fortran block"
    out, err = fortran(src, CONS_DRIVER)
    if out is None:
        return False, err
    vals = [float(x) for x in out.split()]
    drift, th = vals[0], np.array(vals[1:])
    dev = float(np.max(np.abs(th - cons_reference())))
    return drift < 1e-12 and dev < 1e-10, f"water drift {drift:.2e}, max |theta - ref| {dev:.2e}"


def v_index(text):
    a = answer_value(text)
    return a == "10", f"answer {a!r} (expected 10)"


def bucket_reference(precip, pet, smax, k):
    n = len(precip)
    s = 0.5 * smax
    out = np.zeros((4, n))
    for t in range(n):
        s += precip[t]
        e = min(pet[t] * s / smax, s)
        s -= e
        d = k * s
        s -= d
        r = max(s - smax, 0.0)
        s -= r
        out[:, t] = s, e, r, d
    return out


def py_subprocess(src, test):
    """Run model code plus a test in a fresh interpreter, isolated (-I), in a temp dir."""
    with tempfile.TemporaryDirectory() as d:
        Path(d, "model_code.py").write_text(src)
        Path(d, "test.py").write_text(test)
        rc, out, err = run(["python3", "-I", "test.py"], d, timeout=120)
        return (out if rc == 0 else None), err


BUCKET_TEST = textwrap.dedent('''
    import json, sys, numpy as np
    sys.path.insert(0, ".")
    from model_code import run_bucket
    rng = np.random.default_rng(7)
    p = rng.gamma(0.6, 8.0, 730); e = 2.0 + 1.5*np.sin(np.arange(730)*2*np.pi/365)
    out = [np.asarray(x, float).tolist() for x in run_bucket(p, e, 120.0, 0.02)]
    print(json.dumps(dict(p=p.tolist(), e=e.tolist(), out=out)))
''')


def v_bucket(text):
    src = code_block(text, "python")
    if not src:
        return False, "no python block"
    out, err = py_subprocess(src, BUCKET_TEST)
    if out is None:
        return False, "run: " + err
    d = json.loads(out)
    p, e = np.array(d["p"]), np.array(d["e"])
    s, ev, r, dr = (np.array(x) for x in d["out"])
    prev = np.concatenate([[60.0], s[:-1]])
    resid = float(np.max(np.abs((s - prev) - (p - ev - r - dr))))
    dev = float(np.max(np.abs(np.vstack([s, ev, r, dr]) - bucket_reference(p, e, 120.0, 0.02))))
    return resid < 1e-10 and dev < 1e-10, f"budget residual {resid:.2e} mm, max |out - ref| {dev:.2e}"


UPWIND_TEST = textwrap.dedent('''
    import json, sys, numpy as np
    sys.path.insert(0, ".")
    from model_code import advect
    n = 64; x = np.arange(n)
    q = np.exp(-((x - 20) / 5.0) ** 2) + 0.1
    u = 3.0 * np.sin(2 * np.pi * x / n) + 0.5
    q0 = q.copy()
    out = np.asarray(advect(q, u, 1000.0, 100.0, 150), float)
    print(json.dumps(dict(out=out.tolist(), unchanged=bool(np.array_equal(q, q0)))))
''')


def upwind_reference(q, u, dx, dt, nsteps):
    q = q.copy()
    for _ in range(nsteps):
        qm = np.roll(q, 1)                       # cell i-1
        flux = np.where(u > 0, u * qm, u * q)    # flux through left face of cell i
        q = q - dt / dx * (np.roll(flux, -1) - flux)
    return q


def v_upwind(text):
    src = code_block(text, "python")
    if not src:
        return False, "no python block"
    out, err = py_subprocess(src, UPWIND_TEST)
    if out is None:
        return False, "run: " + err
    d = json.loads(out)
    n = 64
    x = np.arange(n)
    q = np.exp(-((x - 20) / 5.0) ** 2) + 0.1
    u = 3.0 * np.sin(2 * np.pi * x / n) + 0.5
    ref = upwind_reference(q, u, 1000.0, 100.0, 150)
    got = np.array(d["out"])
    mass = abs(got.sum() - q.sum()) / q.sum()
    dev = float(np.max(np.abs(got - ref)))
    ok = mass < 1e-12 and dev < 1e-10 and d["unchanged"]
    return ok, f"mass drift {mass:.2e}, max |q - ref| {dev:.2e}, input unchanged {d['unchanged']}"


def v_value(expected):
    def check(text):
        a = answer_value(text)
        try:
            ok = a is not None and round(float(a), 1) == expected
        except ValueError:
            ok = False
        return ok, f"answer {a!r} (expected {expected})"
    return check


TASKS = {
    "fortran_thomas": (THOMAS_PROMPT, v_thomas),
    "fortran_conservation": (CONS_PROMPT, v_conservation),
    "fortran_index_bug": (INDEX_PROMPT, v_index),
    "python_bucket_leak": (BUCKET_PROMPT, v_bucket),
    "python_upwind": (UPWIND_PROMPT, v_upwind),
    "reason_latent_heat": (LATENT_PROMPT, v_value(85.1)),   # 3e-3*1000*2.45e6/86400 = 85.07
    "reason_cfl": (CFL_PROMPT, v_value(83.3)),               # 1500/18 = 83.33
}


# ---------------------------------------------------------------- client

def chat(args, text, seed=1):
    body = dict(model=args.model, stream=True, max_tokens=args.max_tokens,
                temperature=args.temperature, seed=seed, stream_options={"include_usage": True},
                messages=[{"role": "user", "content": text}])
    if args.reasoning_effort:
        body["reasoning_effort"] = args.reasoning_effort
        body["chat_template_kwargs"] = {"reasoning_effort": args.reasoning_effort}
    req = urllib.request.Request(args.url.rstrip("/") + "/chat/completions",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic()
    first = answer_t = last = None
    content, reasoning, usage, finish = [], [], {}, None
    for raw in urllib.request.urlopen(req, timeout=args.timeout):
        line = raw.decode().strip()
        if not line.startswith("data:") or line.endswith("[DONE]"):
            continue
        d = json.loads(line[5:])
        if d.get("usage"):
            usage.update(d["usage"])
        if d.get("timings"):
            usage["timings"] = d["timings"]
        ch = (d.get("choices") or [{}])[0]
        finish = ch.get("finish_reason") or finish
        delta = ch.get("delta", {})
        th = delta.get("reasoning_content") or delta.get("reasoning")
        c = delta.get("content")
        now = time.monotonic() - t0
        if th:
            reasoning.append(th)
        if c:
            content.append(c)
            answer_t = answer_t or now
        if th or c:
            first = first if first is not None else now
            last = now
    return dict(wall_s=round(time.monotonic() - t0, 2), ttft_s=first and round(first, 2),
                first_answer_s=answer_t and round(answer_t, 2), last_s=last,
                content="".join(content), reasoning="".join(reasoning), usage=usage,
                finish_reason=finish)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", default="local")
    ap.add_argument("--label", required=True)
    ap.add_argument("--task", action="append", choices=sorted(TASKS))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--max-tokens", type=int, default=6144)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--vary-seed", action="store_true",
                    help="seed = repeat number (1, 2, 3) instead of 1 for every repeat; for sampled runs")
    ap.add_argument("--reasoning-effort", default="high")
    ap.add_argument("--timeout", type=float, default=1200)
    ap.add_argument("--stats-url")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = open(args.out, "a")
    for name in args.task or list(TASKS):
        prompt, check = TASKS[name]
        for r in range(1, args.repeats + 1):
            s0 = get(args.stats_url)
            res = chat(args, prompt, seed=r if args.vary_seed else 1)
            s1 = get(args.stats_url)
            try:
                ok, detail = check(res["content"])
            except Exception as e:  # a crash in model code is a FAIL
                ok, detail = False, f"validator error: {type(e).__name__}: {e}"[:300]
            n = res["usage"].get("completion_tokens")
            rate = None
            if n and n > 1 and res["last_s"] and res["ttft_s"] is not None and res["last_s"] > res["ttft_s"]:
                rate = round((n - 1) / (res["last_s"] - res["ttft_s"]), 2)
            rec = dict(label=args.label, task=name, repeat=r, passed=ok, detail=detail,
                       wall_s=res["wall_s"], ttft_s=res["ttft_s"], first_answer_s=res["first_answer_s"],
                       gen_tok_s_client=rate, finish_reason=res["finish_reason"], usage=res["usage"],
                       reasoning_chars=len(res["reasoning"]), content=res["content"],
                       reasoning=res["reasoning"], stats_before=s0, stats_after=s1,
                       settings=dict(max_tokens=args.max_tokens, temperature=args.temperature, seed=(r if args.vary_seed else 1),
                                     reasoning_effort=args.reasoning_effort),
                       date=time.strftime("%Y-%m-%d %H:%M:%S"))
            # numpy scalars (e.g. np.bool_ from a validator comparison) are not JSON-serialisable:
            # first seen with Qwen4 on python_upwind, 2026-12-26
            out.write(json.dumps(rec, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")
            out.flush()
            print(f"{'PASS' if ok else 'FAIL'}  {args.label:24s} {name:22s} r{r} {res['wall_s']:7.1f}s "
                  f"tok={n} {rate} tok/s finish={res['finish_reason']}  {detail}", flush=True)


def get(url):
    if not url:
        return None
    try:
        return json.load(urllib.request.urlopen(url, timeout=10))
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    main()
