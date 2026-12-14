// Build against Gufo v0.42.0 src/models/loom/embed. One active row.
#include "loom_text_embed.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CHECK(call)                                                            \
  do {                                                                         \
    if ((call) != 0) {                                                         \
      fprintf(stderr, "%s: %s\n", #call, loom_text_embed_error(e));            \
      return 1;                                                                \
    }                                                                          \
  } while (0)
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + 1e-9 * t.tv_nsec;
}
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
  if (!info.enabled || info.width != 248320 || info.max_rows != 1)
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
  static float x[248320];
  unsigned idx, len, width = atoi(argv[3]);
  if (width != 248077 && width != 248320)
    return 2;
  while (scanf("%u%u", &idx, &len) == 2) {
    if (!len || len >= 32768)
      return 2;
    for (unsigned j = 0; j < len; j++)
      if (scanf("%d", ids + j) != 1 || ids[j] < 0 || ids[j] >= 248077)
        return 2;
    CHECK(loom_text_embed_row_begin(e, 0, r, len + 1, 1));
    double t = now();
    CHECK(loom_text_embed_row_prefill(e, 0, ids, len));
    double dt = now() - t;
    CHECK(loom_text_embed_row_logits(e, 0, x, 248320, &n));
    if (n != 248320)
      return 1;
    int token = loom_text_embed_row_token(e, 0);
    unsigned best = 0;
    for (unsigned j = 0; j < width; j++) {
      if (!isfinite(x[j])) {
        fprintf(stderr, "nonfinite at %u\n", j);
        return 1;
      }
      if (x[j] > x[best])
        best = j;
    }
    fprintf(stderr, "%u %u %.6f %d %u %f\n", idx, len, dt, token, best,
            x[best]);
    // g_head_select maps endoftext to the configured chat EOS after ranking.
    // Keep the unmodified logits for scoring and both IDs in the trace.
    int mapped_eos = width == 248320 && best == 248044 && token == 248046;
    if (token < 0 || (unsigned)token >= width ||
        (!mapped_eos && x[token] != x[best]) || x[best] == 0)
      return 1;
    char path[80];
    snprintf(path, sizeof(path), "/out/%u.bin", idx);
    FILE *f = fopen(path, "wbx");
    uint32_t hdr[] = {width, 1, 0, 0, 0, 0};
    if (!f || fwrite("mbuflgt1", 1, 8, f) != 8 || fwrite(hdr, 4, 6, f) != 6 ||
        fwrite(x, 4, width, f) != width || fclose(f)) {
      perror(path);
      return 1;
    }
    loom_text_embed_row_end(e, 0);
  }
  loom_text_embed_request_free(r);
  loom_text_embed_close(e);
  return 0;
}
