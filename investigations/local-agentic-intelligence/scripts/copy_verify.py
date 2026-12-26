#!/usr/bin/env python3
"""Copy a large file with SHA-256 on the fly, dropping page cache on both sides
(keeps WSL from growing into Windows memory), then re-read the copy and compare.
Usage: copy_verify.py <src> <dst> [expected_sha256]. Never removes the source."""
import hashlib, os, sys
src, dst = sys.argv[1], sys.argv[2]; exp = sys.argv[3] if len(sys.argv) > 3 else None
CH = 64 << 20
def drop(fd, off=0, n=0): os.posix_fadvise(fd, off, n, os.POSIX_FADV_DONTNEED)
h = hashlib.sha256(); fi = os.open(src, os.O_RDONLY); fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
off = 0
while True:
    b = os.read(fi, CH)
    if not b: break
    os.write(fo, b); h.update(b); off += len(b)
    # whole-file drops: range drops left 34 GB of the source cached (2026-12-26)
    if off % (1 << 30) < CH: drop(fi); os.fsync(fo); drop(fo)
    if off % (2 << 30) < CH: print(f"copied {off/1e9:.1f} GB", flush=True)
os.fsync(fo); drop(fo); os.close(fo); os.close(fi)
s1 = h.hexdigest(); print("source sha256", s1, flush=True)
if exp and s1 != exp: sys.exit(f"source does not match expected {exp}")
h2 = hashlib.sha256(); fd = os.open(dst, os.O_RDONLY); off = 0
while True:
    b = os.read(fd, CH)
    if not b: break
    h2.update(b); off += len(b)
    if off % (1 << 30) < CH: drop(fd)
os.close(fd); s2 = h2.hexdigest(); print("copy   sha256", s2)
sys.exit(0 if s1 == s2 else "MISMATCH")
