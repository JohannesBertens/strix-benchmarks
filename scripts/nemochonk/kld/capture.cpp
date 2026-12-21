// Same input stream and output rows for both runtimes. Position p predicts
// ids[p].
#include <algorithm>
#include <fstream>
#include <iostream>
#include <vector>
#ifdef FAF
#include "runtime/mistral5.hpp"
#else
#include "llama.h"
#endif

int main(int argc, char **argv) {
  if (argc != 5)
    return 2;
  constexpr int vocab = 262144;
  int chunk = std::stoi(argv[3]), copies = std::stoi(argv[4]);
  if (chunk <= 0 || chunk > 2048 || copies < 1 || copies > 2)
    return 2;
#ifdef FAF
  if (copies != 1)
    return 2;
  faf::Mistral5Model model(argv[1], faf::kernels::Act::BF16);
  faf::Mistral5Session sess(model, 2048, chunk, 1, false, 0, true);
#else
  llama_backend_init();
  auto mp = llama_model_default_params();
  mp.n_gpu_layers = 99;
  auto *model = llama_model_load_from_file(argv[1], mp);
  if (!model || llama_vocab_n_tokens(llama_model_get_vocab(model)) != vocab)
    return 3;
  auto cp = llama_context_default_params();
  cp.n_seq_max = copies;
  cp.n_ctx = cp.n_batch = cp.n_ubatch = 2048 * copies;
  cp.type_k = cp.type_v = GGML_TYPE_F32;
  cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED;
  auto *ctx = llama_init_from_model(model, cp);
  if (!ctx)
    return 5;
  auto *batch = llama_batch_ext_init(ctx);
  if (!batch)
    return 6;
#endif
  int w, len, k;
  while (std::cin >> w >> len >> k) {
    if (len < 2 || len > 2048 || k < 1 || k > 512)
      return 7;
    std::vector<int32_t> ids(len), pos(k);
    for (auto &id : ids)
      if (!(std::cin >> id) || id < 0 || id >= vocab)
        return 7;
    for (auto &p : pos)
      if (!(std::cin >> p) || p < 1 || p >= len)
        return 7;
    std::ofstream out(std::string(argv[2]) + "/" + std::to_string(w) + ".bin",
                      std::ios::binary);
#ifdef FAF
    sess.reset_all();
#else
    llama_memory_clear(llama_get_memory(ctx), true);
#endif
    int row = 0;
    for (int start = 0; start < pos.back(); start += chunk) {
      int end = std::min(start + chunk, pos.back());
#ifdef FAF
      auto logits = sess.forward({ids.begin() + start, ids.begin() + end},
                                 end - start, 0);
      if (logits.size() != size_t(end - start) * vocab)
        return 8;
#else
      llama_batch_ext_clear(batch);
      for (int s = 0; s < copies; ++s) {
        for (int i = start; i < end; ++i) {
          int idx = llama_batch_ext_add_token(batch, s, ids[i]);
          if (idx != s * (end - start) + i - start ||
              !llama_batch_ext_set_pos(batch, idx, &i) ||
              !llama_batch_ext_set_output_logits(
                  batch, idx,
                  std::binary_search(pos.begin(), pos.end(), i + 1)))
            return 8;
        }
      }
      if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch) != 0)
        return 9;
#endif
      while (row < k && pos[row] <= end) {
        int i = pos[row++] - 1 - start;
#ifdef FAF
        const float *x = logits.data() + size_t(i) * vocab;
#else
        const float *x = llama_get_logits_ith(ctx, i);
#endif
        if (!x || !out.write(reinterpret_cast<const char *>(x),
                             vocab * sizeof(float)))
          return 10;
      }
    }
    out.close();
    if (!out || row != k)
      return 11;
    std::cerr << "window " << w << " complete\n";
  }
#ifndef FAF
  llama_batch_ext_free(batch);
  llama_free(ctx);
  llama_model_free(model);
  llama_backend_free();
#endif
}
