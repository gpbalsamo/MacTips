import os,mmap,random,time,sys
from concurrent.futures import ThreadPoolExecutor
f=sys.argv[1]; fd=os.open(f,os.O_RDONLY|os.O_DIRECT); size=os.fstat(fd).st_size
for bs in (1<<20,4<<20,16<<20):
  for q in (1,8):
    bufs=[mmap.mmap(-1,bs) for _ in range(q)]
    n=max(64,int(3e9//bs)); offs=[random.randrange(0,(size-bs)//4096)*4096 for _ in range(n)]
    def rd(i): return os.preadv(fd,[bufs[i%q]],offs[i])
    t=time.monotonic()
    with ThreadPoolExecutor(q) as ex: tot=sum(ex.map(rd,range(n)))
    dt=time.monotonic()-t; print(f"random {bs>>20:>2} MiB blocks, {q} in flight: {tot/dt/1e9:.2f} GB/s, {dt/n*1e3*q:.2f} ms per read")
