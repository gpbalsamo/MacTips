#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#define N (1L<<28)
int main(){double *a=malloc(N*8),*b=malloc(N*8),*c=malloc(N*8);
#pragma omp parallel for
for(long i=0;i<N;i++){a[i]=1;b[i]=2;c[i]=0;}
double best_c=0,best_t=0,best_r=0;
for(int k=0;k<6;k++){double t=omp_get_wtime();
#pragma omp parallel for
for(long i=0;i<N;i++)c[i]=a[i];
t=omp_get_wtime()-t; double g=2.0*N*8/t/1e9; if(g>best_c)best_c=g;
t=omp_get_wtime();
#pragma omp parallel for
for(long i=0;i<N;i++)a[i]=b[i]+3.0*c[i];
t=omp_get_wtime()-t; g=3.0*N*8/t/1e9; if(g>best_t)best_t=g;
double s=0; t=omp_get_wtime();
#pragma omp parallel for reduction(+:s)
for(long i=0;i<N;i++)s+=a[i];
t=omp_get_wtime()-t; g=1.0*N*8/t/1e9; if(g>best_r)best_r=g; if(s<0)puts("");}
printf("threads %d  copy %.1f  triad %.1f  read %.1f GB/s (6 GiB arrays)\n",omp_get_max_threads(),best_c,best_t,best_r);}
