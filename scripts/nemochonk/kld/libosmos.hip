#include <hip/hip_runtime.h>
#include "windows.hpp"
extern "C" {
#include "osmos/m5/forward.h"
#include "osmos/model/gguf.h"
}
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  char err[OSMOS_ERR] = {};
  std::string base = std::string(argv[1]) + "/m5-nano-";
  auto *g = gguf_create((base + "00001-of-00004.gguf").c_str(), err);
  auto *q = gguf_create((base + "dense-q8.gguf").c_str(), err);
  auto *w = g && q ? m5_weights_create_with(g, q, err) : nullptr;
  if (!w || w->geo.n_vocab != vocab) {
    std::cerr << err;
    return 3;
  }
  M5Options options = {};
  options.max_ctx = options.max_tokens = options.logit_rows = 2048;
  options.no_mtp = true;
  options.budget = UINT64_MAX;
  auto *f = m5_forward_create_with(w, &options, err);
  auto *seq = f ? m5_seq_create(f, err) : nullptr;
  if (!seq) {
    std::cerr << err;
    return 4;
  }
  auto status =
      capture_windows(argv[2], [&](auto &ids, auto &positions, auto &out) {
        uint32_t n = ids.size();
        bool keep[2048] = {};
        for (int p : positions)
          keep[p - 1] = true;
        if (!m5_seq_reset_to(seq, err) ||
            !m5_step(f, &seq, &n, 1, ids.data(), keep, err)) {
          std::cerr << err;
          return false;
        }
        for (int p : positions) {
          auto *row = m5_logits(f, p - 1);
          if (!row)
            return false;
          out.write(reinterpret_cast<const char *>(row), vocab * sizeof(float));
        }
        return true;
      });
  m5_seq_destroy(seq);
  m5_forward_destroy(f);
  m5_weights_destroy(w);
  gguf_destroy(q);
  gguf_destroy(g);
  return status;
}
