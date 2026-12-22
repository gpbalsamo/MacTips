import torch
n=4096; dev="cuda"
def swz(sc):
    r,c=sc.shape; rb,cb=-(-r//128),-(-c//4); p=torch.zeros(rb*128,cb*4,dtype=sc.dtype,device=dev); p[:r,:c]=sc
    return p.view(rb,128,cb,4).permute(0,2,1,3).reshape(-1,4,32,4).transpose(1,2).reshape(-1,32,16).flatten()
A=torch.randint(0,256,(n,n//2),device=dev,dtype=torch.uint8).view(torch.float4_e2m1fn_x2)
B=torch.randint(0,256,(n,n//2),device=dev,dtype=torch.uint8).view(torch.float4_e2m1fn_x2).t()
s=swz(torch.ones(n,n//16,device=dev).to(torch.float8_e4m3fn))
torch._scaled_mm(A,B,s,s,out_dtype=torch.bfloat16); torch.cuda.synchronize()
