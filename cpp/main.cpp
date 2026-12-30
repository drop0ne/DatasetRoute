#include <new>
#include "dataset_route.hpp"
#include "../common/driver.h"

static int route(const char *key, size_t n, const options *o, int *validation, uint32_t *shard)
{
    try {
        const auto a = dataset_route::assign({key, n}, o->seed, o->bp, o->shards);
        *validation = a.validation;
        *shard = a.shard;
        return 0;
    } catch (const std::invalid_argument &) {
        return 2;
    } catch (const std::bad_alloc &) {
        return 1;
    }
}

int main(int argc, char **argv) { return drive(argc, argv, route); }
