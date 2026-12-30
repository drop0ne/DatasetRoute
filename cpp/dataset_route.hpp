#ifndef DATASET_ROUTE_HPP
#define DATASET_ROUTE_HPP

#include <climits>
#include <cstdint>
#include <stdexcept>
#include <string_view>

namespace dataset_route {
static_assert(CHAR_BIT == 8, "DatasetRoute requires 8-bit bytes");

struct Assignment {
    bool validation;
    std::uint32_t shard;
};

// Pass a length-aware view for embedded zero bytes. No retained references.
inline Assignment assign(std::string_view key, std::uint64_t seed = 0,
                         std::uint64_t validation_bp = 1000, std::uint64_t shards = 1)
{
    if (seed > 0xffffffffu || validation_bp > 10000 || !shards || shards > 65536)
        throw std::invalid_argument("invalid DatasetRoute parameters");

    constexpr std::uint64_t prime = 1099511628211ULL;
    std::uint64_t h = 14695981039346656037ULL;
    for (unsigned shift = 0; shift < 32; shift += 8)
        h = (h ^ ((seed >> shift) & 255u)) * prime;
    for (char ch : key)
        h = (h ^ static_cast<unsigned char>(ch)) * prime;

    const auto finish = [h](std::uint64_t domain) {
        auto x = (h ^ domain) * prime;
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
        return x ^ (x >> 31);
    };
    return {finish(1) % 10000 < validation_bp,
            static_cast<std::uint32_t>(finish(2) % shards)};
}
}  // namespace dataset_route
#endif
