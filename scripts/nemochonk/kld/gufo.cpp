#include <hip/hip_runtime.h>
#include "src/models/nemochonk_nano/nemochonk_engine.hpp"
#include "windows.hpp"
using namespace gufo::models::nemochonk;
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  static_assert(Config::kVocab == vocab);
  std::string err;
  auto engine = Engine::Load(argv[1], 2048, &err, {});
  if (!engine) {
    std::cerr << err;
    return 3;
  }
  float *device = nullptr;
  if (hipMalloc(&device, size_t(2048) * vocab * sizeof(float)) != hipSuccess)
    return 4;
  int status = capture_windows(argv[2], [&](auto &ids, auto &positions,
                                            auto &out) {
    auto session = engine->NewSession();
    engine->PrefillRows(*session, ids, device);
    if (hipStreamSynchronize(engine->stream()) != hipSuccess)
      return false;
    std::vector<float> row(vocab);
    for (int p : positions) {
      if (hipMemcpy(row.data(), device + size_t(p - 1) * vocab,
                    vocab * sizeof(float), hipMemcpyDeviceToHost) != hipSuccess)
        return false;
      out.write(reinterpret_cast<const char *>(row.data()),
                vocab * sizeof(float));
    }
    return true;
  });
  hipFree(device);
  return status;
}
