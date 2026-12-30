#include "dataset_route.h"
#include "../common/driver.h"

static int route(const char *key, size_t n, const options *o, int *validation, uint32_t *shard)
{
    dr_assignment a;
    if (dr_assign(key, n, o->seed, o->bp, o->shards, &a) != DR_OK)
        return 2;
    *validation = a.validation;
    *shard = a.shard;
    return 0;
}

int main(int argc, char **argv) { return drive(argc, argv, route); }
