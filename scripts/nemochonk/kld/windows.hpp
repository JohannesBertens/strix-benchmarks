#pragma once
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

constexpr int vocab = 262144;

template <class Forward> int capture_windows(const char *dir, Forward forward) {
  for (int window = 0; window < 20; ++window) {
    int w, n, count;
    if (!(std::cin >> w >> n >> count) || w != window || n <= 0 || n > 2048 ||
        count != 512)
      return 4;
    std::vector<int32_t> ids(n), positions(count);
    for (auto &id : ids)
      if (!(std::cin >> id) || id < 0 || id >= vocab)
        return 5;
    for (auto &pos : positions)
      if (!(std::cin >> pos) || pos < 1 || pos >= n)
        return 6;
    std::ofstream out(std::string(dir) + "/" + std::to_string(w) + ".bin",
                      std::ios::binary);
    if (!forward(ids, positions, out))
      return 7;
    out.close();
    if (!out)
      return 8;
    std::cerr << "window " << w << " complete\n";
  }
  return 0;
}
