// 2:4 structured-sparse GEMM benchmark through the cuSPARSELt C API.
// Supports NVFP4 (E2M1 values, UE4M3 scale per 32 elements, VEC32_UE4M3)
// and FP8 E4M3 (scalar scales). Host-only C++: build with g++ against the
// CUDA/cuSPARSELt headers shipped in the PyTorch wheels (no nvcc required).
//
// usage: sparse_lt_bench <fp4|fp8> <M> <N> <K> <iters> [--check]
// prints one JSON line per run.
#include <cuda_runtime_api.h>
#include <cusparseLt.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
#include <random>
#include <cmath>
#include <algorithm>
#include <chrono>
#include <string>

#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { fprintf(stderr, "CUDA %s at %s:%d\n", cudaGetErrorString(e), __FILE__, __LINE__); exit(2);} } while (0)
#define CL(x) do { cusparseStatus_t s = (x); if (s != CUSPARSE_STATUS_SUCCESS) { fprintf(stderr, "cuSPARSELt %s (%s) at %s:%d\n", cusparseLtGetErrorName(s), cusparseLtGetErrorString(s), __FILE__, __LINE__); exit(3);} } while (0)

static float e2m1(uint8_t c) { static const float m[8] = {0, .5f, 1, 1.5f, 2, 3, 4, 6}; return (c & 8 ? -1.f : 1.f) * m[c & 7]; }
static float e4m3(uint8_t c) {  // finite values only
    int s = c >> 7, e = (c >> 3) & 15, m = c & 7;
    float v = e ? std::ldexp(1.f + m / 8.f, e - 7) : std::ldexp(m / 8.f, -6);
    return s ? -v : v;
}
static float bf16f(uint16_t h) { uint32_t u = uint32_t(h) << 16; float f; memcpy(&f, &u, 4); return f; }

int main(int argc, char** argv) {
    if (argc < 6) { fprintf(stderr, "usage: %s <fp4|fp8> M N K iters [--check]\n", argv[0]); return 1; }
    std::string prec = argv[1];
    int64_t M = atoll(argv[2]), N = atoll(argv[3]), K = atoll(argv[4]);
    int iters = atoi(argv[5]);
    bool check = argc > 6 && !strcmp(argv[6], "--check");
    bool fp4 = prec == "fp4";
    cudaDataType vt = fp4 ? CUDA_R_4F_E2M1 : CUDA_R_8F_E4M3;
    // bytes for a rows x cols matrix of this element type
    auto bytes = [&](int64_t r, int64_t c) { return fp4 ? (r * c) / 2 : r * c; };

    cusparseLtHandle_t h; CL(cusparseLtInit(&h));
    int ver = 0; cusparseLtGetVersion(&h, &ver);
    cusparseLtMatDescriptor_t mA, mB, mC;
    // A: sparse, row-major MxK ; B: dense, column-major KxN ; C/D: row-major MxN bf16  ("TN" layout)
    CL(cusparseLtStructuredDescriptorInit(&h, &mA, M, K, K, 32, vt, CUSPARSE_ORDER_ROW, CUSPARSELT_SPARSITY_50_PERCENT));
    CL(cusparseLtDenseDescriptorInit(&h, &mB, K, N, K, 32, vt, CUSPARSE_ORDER_COL));
    CL(cusparseLtDenseDescriptorInit(&h, &mC, M, N, N, 16, CUDA_R_16BF, CUSPARSE_ORDER_ROW));
    cusparseLtMatmulDescriptor_t md;
    CL(cusparseLtMatmulDescriptorInit(&h, &md, CUSPARSE_OPERATION_NON_TRANSPOSE, CUSPARSE_OPERATION_NON_TRANSPOSE, &mA, &mB, &mC, &mC, CUSPARSE_COMPUTE_32F));

    // block scales: one UE4M3 per 32 elements along K (generously sized; all = 1.0)
    void *dSA = nullptr, *dSB = nullptr;
    size_t nsA = (size_t)(((M + 127) / 128) * 128) * ((K / 32 + 3) / 4 * 4), nsB = (size_t)(((N + 127) / 128) * 128) * ((K / 32 + 3) / 4 * 4);
    if (fp4) {
        CK(cudaMalloc(&dSA, nsA)); CK(cudaMalloc(&dSB, nsB));
        CK(cudaMemset(dSA, 0x38, nsA)); CK(cudaMemset(dSB, 0x38, nsB));  // 0x38 = 1.0 in E4M3
        cusparseLtMatmulMatrixScale_t sm = CUSPARSELT_MATMUL_MATRIX_SCALE_VEC32_UE4M3;
        CL(cusparseLtMatmulDescSetAttribute(&h, &md, CUSPARSELT_MATMUL_A_SCALE_MODE, &sm, sizeof sm));
        CL(cusparseLtMatmulDescSetAttribute(&h, &md, CUSPARSELT_MATMUL_B_SCALE_MODE, &sm, sizeof sm));
        CL(cusparseLtMatmulDescSetAttribute(&h, &md, CUSPARSELT_MATMUL_A_SCALE_POINTER, &dSA, sizeof dSA));
        CL(cusparseLtMatmulDescSetAttribute(&h, &md, CUSPARSELT_MATMUL_B_SCALE_POINTER, &dSB, sizeof dSB));
    }
    cusparseLtMatmulAlgSelection_t as;
    CL(cusparseLtMatmulAlgSelectionInit(&h, &as, &md, CUSPARSELT_MATMUL_ALG_DEFAULT));
    cusparseLtMatmulPlan_t plan;
    CL(cusparseLtMatmulPlanInit(&h, &plan, &md, &as));

    // random data (random codes; for FP8 avoid NaN code 0x7f/0xff)
    std::mt19937 rng(1234);
    std::vector<uint8_t> hA(bytes(M, K)), hB(bytes(K, N));
    for (auto& x : hA) { x = rng() & 0xff; if (!fp4) x &= 0xbf; }
    for (auto& x : hB) { x = rng() & 0xff; if (!fp4) x &= 0xbf; }
    void *dA, *dB, *dD; CK(cudaMalloc(&dA, hA.size())); CK(cudaMalloc(&dB, hB.size())); CK(cudaMalloc(&dD, (size_t)M * N * 2));
    CK(cudaMemcpy(dA, hA.data(), hA.size(), cudaMemcpyHostToDevice)); CK(cudaMemcpy(dB, hB.data(), hB.size(), cudaMemcpyHostToDevice));
    CL(cusparseLtSpMMAPrune(&h, &md, dA, dA, CUSPARSELT_PRUNE_SPMMA_TILE, 0));
    int* dValid; CK(cudaMalloc((void**)&dValid, 4)); CL(cusparseLtSpMMAPruneCheck(&h, &md, dA, dValid, 0)); int valid = 1; CK(cudaMemcpy(&valid, dValid, 4, cudaMemcpyDeviceToHost));
    size_t cs, cbs; CL(cusparseLtSpMMACompressedSize(&h, &plan, &cs, &cbs));
    void *dAc, *dAcBuf; CK(cudaMalloc(&dAc, cs)); CK(cudaMalloc(&dAcBuf, cbs ? cbs : 1));
    CL(cusparseLtSpMMACompress(&h, &plan, dA, dAc, dAcBuf, 0));
    size_t ws; CL(cusparseLtMatmulGetWorkspace(&h, &plan, &ws)); void* dW = nullptr; if (ws) CK(cudaMalloc(&dW, ws));
    float alpha = 1.f, beta = 0.f;
    // autotune among the library's kernel configs, then rebuild workspace
    CL(cusparseLtMatmulSearch(&h, &plan, &alpha, dAc, dB, &beta, dD, dD, dW, nullptr, 0));
    int cfg = -1, maxcfg = -1;
    cusparseLtMatmulAlgGetAttribute(&h, &as, CUSPARSELT_MATMUL_ALG_CONFIG_ID, &cfg, sizeof cfg);
    cusparseLtMatmulAlgGetAttribute(&h, &as, CUSPARSELT_MATMUL_ALG_CONFIG_MAX_ID, &maxcfg, sizeof maxcfg);
    CL(cusparseLtMatmulGetWorkspace(&h, &plan, &ws)); if (dW) cudaFree(dW); dW = nullptr; if (ws) CK(cudaMalloc(&dW, ws));

    for (int i = 0; i < 10; i++) CL(cusparseLtMatmul(&h, &plan, &alpha, dAc, dB, &beta, dD, dD, dW, nullptr, 0));
    CK(cudaDeviceSynchronize());
    cudaEvent_t e0, e1; CK(cudaEventCreate(&e0)); CK(cudaEventCreate(&e1));
    std::vector<float> ms;
    auto now = [] { return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count(); };
    double wall0 = now();
    for (int r = 0; r < 7; r++) {
        CK(cudaEventRecord(e0));
        for (int i = 0; i < iters; i++) CL(cusparseLtMatmul(&h, &plan, &alpha, dAc, dB, &beta, dD, dD, dW, nullptr, 0));
        CK(cudaEventRecord(e1)); CK(cudaEventSynchronize(e1));
        float t; CK(cudaEventElapsedTime(&t, e0, e1)); ms.push_back(t / iters);
    }
    double wall1 = now();
    float best = ms[0], med; for (float t : ms) best = std::min(best, t);
    std::vector<float> s = ms; std::sort(s.begin(), s.end()); med = s[s.size() / 2];
    double flop = 2.0 * M * N * K;  // dense-equivalent FLOP count
    double err = -1;
    if (check) {  // reference on host from the *pruned* A, all scales 1.0
        std::vector<uint8_t> pA(hA.size()); CK(cudaMemcpy(pA.data(), dA, pA.size(), cudaMemcpyDeviceToHost));
        std::vector<uint16_t> D((size_t)M * N); CK(cudaMemcpy(D.data(), dD, D.size() * 2, cudaMemcpyDeviceToHost));
        auto get = [&](const std::vector<uint8_t>& v, size_t idx) { return fp4 ? e2m1((v[idx / 2] >> ((idx & 1) * 4)) & 15) : e4m3(v[idx]); };
        double num = 0, den = 0;
        for (int64_t i = 0; i < M; i++) for (int64_t j = 0; j < N; j++) {
            double acc = 0; for (int64_t k = 0; k < K; k++) acc += (double)get(pA, i * K + k) * get(hB, j * K + k);
            double d = bf16f(D[i * N + j]) - acc; num += d * d; den += acc * acc;
        }
        err = std::sqrt(num / den);
    }
    printf("{\"lib\":\"cuSPARSELt\",\"version\":%d,\"prec\":\"%s_sparse24\",\"M\":%lld,\"N\":%lld,\"K\":%lld,\"iters\":%d,"
           "\"prune_valid\":%d,\"alg_config\":%d,\"alg_config_max\":%d,\"ms_best\":%.5f,\"ms_median\":%.5f,"
           "\"tflops_effective_best\":%.2f,\"tflops_effective_median\":%.2f,\"rel_err\":%.3g,\"wall_t0\":%.3f,\"wall_t1\":%.3f}\n",
           ver, prec.c_str(), (long long)M, (long long)N, (long long)K, iters, valid == 0, cfg, maxcfg, best, med,
           flop / (best * 1e-3) / 1e12, flop / (med * 1e-3) / 1e12, err, wall0, wall1);
    return 0;
}
