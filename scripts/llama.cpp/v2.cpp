// Capture every causal logit row with the same libllama as the speed server.
#include "llama.h"
#include <fstream>
#include <iostream>
#include <string>
#ifndef EXPECTED_VOCAB
#define EXPECTED_VOCAB 248320
#endif

int main(int argc, char **argv) {
    const bool selected = argc == 4 && std::string(argv[3]) == "--positions";
    if (!selected && argc != 3) return 2;
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 99;
    auto *model = llama_model_load_from_file(argv[1], mp);
    if (!model) return 3;
    int vocab = llama_vocab_n_tokens(llama_model_get_vocab(model));
    if (vocab != EXPECTED_VOCAB) {
        std::cerr << "Unexpected vocabulary " << vocab << '\n';
        return 4;
    }
    auto cp = llama_context_default_params();
    cp.n_ctx = cp.n_batch = cp.n_ubatch = 4096;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    auto *ctx = llama_init_from_model(model, cp);
    if (!ctx) return 5;
    auto *batch = llama_batch_ext_init(ctx);
    if (!batch) return 6;
    int window, count;
    while (std::cin >> window >> count) {
        if (count < 1 || count > 4096) return 7;
        llama_memory_clear(llama_get_memory(ctx), true);
        llama_batch_ext_clear(batch);
        for (int i = 0; i < count; ++i) {
            llama_token token;
            const llama_pos pos = i;
            if (!(std::cin >> token) || token < 0 || token >= vocab ||
                llama_batch_ext_add_token(batch, 0, token) != i ||
                !llama_batch_ext_set_pos(batch, i, &pos) ||
                !llama_batch_ext_set_output_logits(batch, i, true)) return 8;
        }
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch) != 0) return 9;
        std::ofstream out(std::string(argv[2]) + "/window-" + std::to_string(window) + ".bin",
                          std::ios::binary);
        int rows = count;
        if (selected && (!(std::cin >> rows) || rows < 1 || rows > count)) return 8;
        for (int j = 0; j < rows; ++j) {
            int pos = j + 1;
            if (selected && (!(std::cin >> pos) || pos < 1 || pos >= count)) return 8;
            const int i = pos - 1;
            const float *row = llama_get_logits_ith(ctx, i);
            if (!row || !out.write(reinterpret_cast<const char *>(row), vocab * sizeof(float))) return 10;
        }
        out.close();
        if (!out) return 11;
    }
    llama_batch_ext_free(batch);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return std::cin.eof() ? 0 : 12;
}
