// Build against Gufo v0.42.0 src/models/loom/embed. One active row.
#include "loom_text_embed.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifndef VOCAB
#define VOCAB 262144
#endif
#ifndef STRIDE
#define STRIDE VOCAB
#endif
#define CHECK(call)                                                            \
  do {                                                                         \
    if ((call) != 0) {                                                         \
      fprintf(stderr, "%s: %s\n", #call, loom_text_embed_error(e));            \
      return 1;                                                                \
    }                                                                          \
  } while (0)
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  loom_text_embed_t *e = NULL;
  char err[4096] = {0};
  loom_text_embed_options_ex_t opt = {
      .struct_size = sizeof(opt),
      .base = {.model_path = argv[1],
               .preset = argv[2],
               .rows = 1,
               .device_uri = "amdgpu://?completion_spin_ns=4294967295"},
      .logits = 1,
      .row_context = 32768};
  if (loom_text_embed_open_ex(&opt, &e, err, sizeof(err))) {
    fprintf(stderr, "%s\n", err);
    return 1;
  }
  loom_text_embed_logits_info_t info;
  loom_text_embed_logits_info(e, &info);
  fprintf(stderr, "width %u enabled %u slots %u\n", info.width, info.enabled,
          info.max_rows);
  if (!info.enabled || info.width != STRIDE || info.max_rows != 1)
    return 1;
  loom_text_embed_info_t model;
  loom_text_embed_info(e, &model);
  char body[1024];
  snprintf(body, sizeof(body),
           "{\"model\":\"%s\",\"messages\":[{\"role\":\"user\",\"content\":"
           "\"Hi\"}],\"temperature\":0,\"logits\":true}",
           model.model_id);
  loom_text_embed_request_t *r = NULL;
  size_t n;
  int32_t ids[32768];
  CHECK(
      loom_text_embed_chat_prepare(e, body, strlen(body), ids, 32768, &n, &r));
  static float x[STRIDE];
  unsigned idx, len, count;
  while (scanf("%u%u%u", &idx, &len, &count) == 3) {
    if (!len || len > 2048 || count > 512)
      return 2;
    for (unsigned j = 0; j < len; j++)
      if (scanf("%d", ids + j) != 1 || ids[j] < 0 || ids[j] >= VOCAB)
        return 2;
    char path[80];
    snprintf(path, sizeof(path), "/out/%u.bin", idx);
    FILE *f = fopen(path, "wbx");
    if (!f)
      return 1;
    CHECK(loom_text_embed_row_begin(e, 0, r, len + 1, 1));
    unsigned prev = 0;
    for (unsigned i = 0; i < count; ++i) {
      unsigned pos;
      if (scanf("%u", &pos) != 1 || pos <= prev || pos >= len)
        return 2;
      CHECK(loom_text_embed_row_prefill(e, 0, ids + prev, pos - prev));
      CHECK(loom_text_embed_row_logits(e, 0, x, STRIDE, &n));
      if (n != STRIDE)
        return 1;
      int token = loom_text_embed_row_token(e, 0);
      unsigned best = 0;
      for (unsigned j = 0; j < VOCAB; j++) {
        if (!isfinite(x[j]))
          return 1;
        if (x[j] > x[best])
          best = j;
      }
      fprintf(stderr, "%u %u %d %u %d %f\n", idx, pos, token, best, ids[pos],
              x[best]);
      if (token < 0 || token >= VOCAB || x[token] != x[best] || x[best] == 0 ||
          fwrite(x, 4, VOCAB, f) != VOCAB)
        return 1;
      prev = pos;
    }
    if (fclose(f))
      return 1;
    loom_text_embed_row_end(e, 0);
  }
  loom_text_embed_request_free(r);
  loom_text_embed_close(e);
  return 0;
}
