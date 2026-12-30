#ifndef DATASET_ROUTE_H
#define DATASET_ROUTE_H

#include <stddef.h>
#include <stdint.h>

/* Header-only C11. No allocation or mutable state. */
typedef struct {
    int validation;
    uint32_t shard;
} dr_assignment;

typedef enum { DR_OK = 0, DR_INVALID = 1 } dr_status;

/* Separate the two output domains before mixing the high and low bits. */
static inline uint64_t dr_finish(uint64_t h, uint64_t domain)
{
    uint64_t x = (h ^ domain) * UINT64_C(1099511628211);
    x = (x ^ (x >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)) * UINT64_C(0x94d049bb133111eb);
    return x ^ (x >> 31);
}

/* Pass either the record bytes or the group key. NULL is valid for empty
 * input. On DR_INVALID, out is untouched. The caller supplies valid storage. */
static inline dr_status dr_assign(const void *key, size_t n, uint64_t seed,
                                  uint64_t validation_bp, uint64_t shards,
                                  dr_assignment *out)
{
    if (!out || (!key && n) || seed > UINT32_MAX || validation_bp > 10000 ||
        !shards || shards > 65536)
        return DR_INVALID;

    const uint8_t *data = (const uint8_t *)key;
    const uint64_t prime = UINT64_C(1099511628211);
    uint64_t h = UINT64_C(14695981039346656037);
    for (unsigned i = 0; i < 4; ++i)
        h = (h ^ ((seed >> (8 * i)) & 255u)) * prime;
    for (size_t i = 0; i < n; ++i)
        h = (h ^ data[i]) * prime;
    out->validation = dr_finish(h, 1) % 10000 < validation_bp;
    out->shard = (uint32_t)(dr_finish(h, 2) % shards);
    return DR_OK;
}

#endif
