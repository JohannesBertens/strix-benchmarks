// Use the v2.3.0-35b headers and the exact libllama shipped in the PaoAI image.
#include "llama.h"
#include <fstream>
#include <iostream>
#include <string>

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 99;
    mp.load_mode = LLAMA_LOAD_MODE_DIRECT_IO;
    mp.lazy_mode = LLAMA_LAZY_MODE_DIRECT;
    const char *files[] = {argv[1], argv[2]};
    auto *model = llama_model_load_from_splits(files, 2, mp);
    if (!model) return 3;
    int vocab = llama_vocab_n_tokens(llama_model_get_vocab(model));
    if (vocab != 248320) {
        std::cerr << "Unexpected vocabulary " << vocab << '\n';
        return 4;
    }
    auto cp = llama_context_default_params();
    cp.n_ctx = cp.n_batch = cp.n_ubatch = 8192;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    cp.type_k = cp.type_v = GGML_TYPE_F16;
    auto *ctx = llama_init_from_model(model, cp);
    if (!ctx) return 5;
    auto batch = llama_batch_init(8192, 0, 1);
    int window, count;
    while (std::cin >> window >> count) {
        if (count < 1 || count > 8192) return 7;
        llama_memory_clear(llama_get_memory(ctx), true);
        batch.n_tokens = count;
        for (int i = 0; i < count; ++i) {
            if (!(std::cin >> batch.token[i]) || batch.token[i]<0 || batch.token[i]>=vocab) return 8;
            batch.pos[i] = i;
            batch.n_seq_id[i] = 1;
            batch.seq_id[i][0] = 0;
            batch.logits[i] = 1;
        }
        if (llama_decode(ctx, batch) != 0) return 9;
        std::ofstream out("/work/window-" + std::to_string(window) + ".bin", std::ios::binary);
        for (int i = 0; i < count; ++i) {
            const float *row = llama_get_logits_ith(ctx, i);
            if (!row || !out.write(reinterpret_cast<const char *>(row), vocab * sizeof(float))) return 10;
        }
        out.close();
        if (!out) return 11;
    }
    llama_batch_free(batch);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return std::cin.eof() ? 0 : 12;
}
