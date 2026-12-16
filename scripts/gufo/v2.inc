// Inside the pinned Qwen4 probe, bypass its lossy KLD encoding.
if (kld_base == "v2") {
  std::ifstream in("/work/inputs.bin", std::ios::binary);
  for (int w = 0; w < 20; ++w) {
    std::int32_t n = 0;
    in.read(reinterpret_cast<char*>(&n), sizeof(n));
    if (n < 2 || n > batch) return 3;
    std::vector<std::int32_t> ids(n);
    in.read(reinterpret_cast<char*>(ids.data()), n * sizeof(ids[0]));
    auto session = executor->CreateSession(gufo::core::SessionMode::kAutoregressive,
                                           context, &error);
    std::vector<float> logits(std::size_t(n) * c.vocab_size);
    if (!in || !session ||
        !executor->Forward(*session, ids, n, logits.data(),
                           q::rocm::Executor::ForwardMode::kPrefill, &error, {}, {})) {
      std::fprintf(stderr, "window %d: %s\n", w, error.c_str());
      return 4;
    }
    std::ofstream out("/work/window-" + std::to_string(w) + ".bin", std::ios::binary);
    out.write(reinterpret_cast<char*>(logits.data()), logits.size() * sizeof(float));
    out.close();
    if (!out) return 5;
    std::fprintf(stderr, "window %d tokens %d vocab %u\n", w, n, c.vocab_size);
  }
  return 0;
}
