#include <fstream>
#include <hip/hip_runtime.h>
#include <iostream>
#include <vector>
extern "C" {
#include "osmos/mg/forward.h"
#include "osmos/model/gguf.h"
}

// Feed the entire window to libosmos. mg_step copies every requested row to
// host memory.
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  char err[OSMOS_ERR] = {};
  auto *g = gguf_create(argv[1], err);
  auto *weights = g ? mg_weights_create(g, err) : nullptr;
  if (!weights || weights->geo.n_vocab != 202048) {
    std::cerr << err;
    return 3;
  }
  MgOptions opt = {};
  opt.max_tokens = opt.max_ctx = opt.logit_rows = 2048;
  opt.kv_type = MG_KV_Q4_1;
  auto *f = mg_forward_create(weights, &opt, err);
  auto *seq = f ? mg_seq_create(f, err) : nullptr;
  if (!seq || !mg_forward_w4a8(f)) {
    std::cerr << err;
    return 4;
  }
  int w, n;
  while (std::cin >> w >> n) {
    if (n <= 0 || n > 2048)
      return 5;
    std::vector<int32_t> ids(n);
    for (auto &id : ids)
      if (!(std::cin >> id) || id < 0 || id >= 202048)
        return 6;
    if (!mg_seq_reset(seq, err) || !mg_step(f, seq, ids.data(), n, n, err)) {
      std::cerr << err;
      return 7;
    }
    std::ofstream out(std::string(argv[2]) + "/window-" + std::to_string(w) +
                          ".bin",
                      std::ios::binary);
    int rows, pos;
    if (!(std::cin >> rows) || rows != 512)
      return 8;
    for (int j = 0; j < rows; j++) {
      if (!(std::cin >> pos) || pos < 1 || pos >= n)
        return 8;
      out.write(reinterpret_cast<const char *>(mg_logits(f) +
                                               size_t(pos - 1) * 202048),
                202048 * sizeof(float));
    }
    out.close();
    if (!out)
      return 8;
    std::cerr << "window " << w << " complete\n";
  }
  mg_seq_destroy(seq);
  mg_forward_destroy(f);
  mg_weights_destroy(weights);
  gguf_destroy(g);
  return std::cin.eof() ? 0 : 9;
}
