// q4x_kld-compatible single-position capture for independent prefixes.
// Keep weights and scratch space resident, never reuse sequence state.
#include <hip/hip_runtime.h>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "bench_common.h"
extern "C" {
#include "osmos/model/gguf.h"
#include "osmos/q4x/forward.h"
#include "osmos/run/engine.h"
#include "osmos/q4x/weights.h"
#include "osmos/run/gpu.h"
}

int main(int argc, char **argv) {
  const bool full = argc == 6 && std::strcmp(argv[5], "--full") == 0;
  if ((!full && argc != 5) || !gpu_sleep_on_waits()) return 2;
  unsigned window = 0;
  const unsigned capacity = std::strtoul(argv[3], nullptr, 10);
  if (capacity < 2 || capacity > 32768) return 2;
  char err[OSMOS_ERR] = {};
  auto fail = [&](const char *op) {
    std::fprintf(stderr, "%s failed: %s\n", op, err);
    return 1;
  };
  auto *table = gguf_create(argv[2], err);
  if (!table) return fail("Engram");
  auto *model = gguf_create(argv[1], err);
  if (!model) model = gguf_header(argv[1], err);
  if (!model) return fail("model");
  auto *weights = q4x_weights_create_with(model, table, nullptr, err);
  if (!weights) return fail("weights");
  const uint32_t vocab = weights->geo.n_vocab;
  const Q4xOptions options = {capacity, capacity, true, nullptr, 0, nullptr,
                              FIT_BUDGET_NOW, nullptr, nullptr, OSMOS_NPU_SHARE_QWEN};
  auto *fw = q4x_forward_create_with(weights, nullptr, &options, err);
  if (!fw) return fail("forward");
  q4x_forward_reading(fw, true);
  std::vector<float> logits(vocab);
  std::vector<double> lp(vocab);
  uint32_t n;
  while (std::scanf("%u", &n) == 1) {
    if (n < 2 || n > capacity) return 2;
    std::vector<int32_t> ids(n);
    for (auto &id : ids)
      if (std::scanf("%d", &id) != 1 || id < 0 || uint32_t(id) >= vocab) return 2;
    auto *seq = q4x_seq_create(fw, err);
    if (!seq || !q4x_batch(fw, seq, ids.data(), n, 0, err)) return fail("prefill");
    if (full) {
      // Preserve all causal logits. Projection and FP64 normalization run on CPU.
      const std::string path = std::string(argv[4]) + "/window-" + std::to_string(window++) + ".bin";
      FILE *out = std::fopen(path.c_str(), "wbx");
      if (!out) return fail("open dump");
      for (uint32_t pos = 0; pos + 1 < n; ++pos) {
        const float *row = q4x_logits(fw) + size_t(pos) * vocab;
        if (hipMemcpy(logits.data(), row, sizeof(float) * vocab, hipMemcpyDeviceToHost) != hipSuccess ||
            std::fwrite(logits.data(), sizeof(float), vocab, out) != vocab)
          return fail("dump logits");
      }
      if (std::fclose(out)) return fail("close dump");
      q4x_seq_destroy(seq);
      continue;
    }
    // The penultimate row predicts the appended token. Read only that row.
    const float *row = q4x_logits(fw) + size_t(n - 2) * vocab;
    auto rc = hipMemcpy(logits.data(), row, sizeof(float) * vocab, hipMemcpyDeviceToHost);
    if (rc != hipSuccess) {
      std::fprintf(stderr, "logits: %s\n", hipGetErrorString(rc));
      return 1;
    }
    q4x_seq_destroy(seq);
    if (bench_log_softmax(logits.data(), vocab, lp.data()) < 0) return fail("softmax");
    for (uint32_t i = 0; i < vocab; ++i) logits[i] = float(lp[i]);
    BenchRefHead header = {{'o','s','m','o','s','r','e','f'}, vocab, n, n, 1};
    FILE *out = std::fopen(argv[4], "wb");
    if (!out || std::fwrite(&header, sizeof header, 1, out) != 1 ||
        std::fwrite(logits.data(), sizeof(float), vocab, out) != vocab ||
        std::fclose(out)) return fail("write");
    std::printf("row %u\n", n);
    std::fflush(stdout);
  }
  q4x_forward_destroy(fw);
  q4x_weights_destroy(weights);
  gguf_destroy(table);
  gguf_destroy(model);
  return std::feof(stdin) ? 0 : 2;
}
