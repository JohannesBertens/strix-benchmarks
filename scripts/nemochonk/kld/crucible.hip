#include "gfx1151/runtime_memory_policy.h"
#include "model/nemochonk/forward.h"
#include "windows.hpp"
using namespace crucible::nemochonk;
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  static_assert(kVocab == vocab);
  setenv("CRUCIBLE_EXACT", "0", 1);
  Network net(argv[1], 2048);
  return capture_windows(argv[2], [&](auto &ids, auto &positions, auto &out) {
    net.Reset();
    int start = 0;
    for (int p : positions) {
      auto span = std::span<const int>(ids).subspan(start, p - start);
      net.Target(span, start, 1);
      net.Commit(span, start, false);
      auto row = net.Logits(0);
      if (row.size() != vocab)
        return false;
      out.write(reinterpret_cast<const char *>(row.data()),
                vocab * sizeof(float));
      start = p;
    }
    return true;
  });
}
