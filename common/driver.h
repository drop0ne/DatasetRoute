#ifndef DATASET_ROUTE_DRIVER_H
#define DATASET_ROUTE_DRIVER_H
/* CLI plumbing only. No library depends on it. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

enum { RECORD_CAP = 1048576 };
static const char usage[] =
    "Usage: route [--group] [SEED [VALIDATION_BP [SHARDS]]]\n"
    "Defaults: 0 1000 1. Read LF-delimited bytes. --group uses the first TSV field.\n";

typedef struct { uint32_t seed, bp, shards; int grouped; } options;
typedef int (*assign_fn)(const char *, size_t, const options *, int *, uint32_t *);

static int number(const char *s, uint32_t maximum, uint32_t *result)
{
    if (!*s || (*s == '0' && s[1])) return 0;
    uint64_t x = 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9') return 0;
        x = 10 * x + (unsigned)(*s - '0');
        if (x > maximum) return 0;
    }
    *result = (uint32_t)x;
    return 1;
}

static int emit(const char *line, size_t n, const options *o, assign_fn assign)
{
    size_t length = n;
    if (o->grouped) {
        const char *tab = (const char *)memchr(line, '\t', n);
        if (!tab || tab == line) return 2;
        length = (size_t)(tab - line);
    }
    int validation;
    uint32_t shard;
    int status = assign(line, length, o, &validation, &shard);
    if (status) return status;
    if (printf("%s\t%" PRIu32 "\t", validation ? "validation" : "train", shard) < 0 ||
        fwrite(line, 1, n, stdout) != n || putchar('\n') == EOF) return 1;
    return 0;
}

static int drive(int argc, char **argv, assign_fn assign)
{
    if (argc == 2 && !strcmp(argv[1], "--help")) {
        fputs(usage, stdout);
        return 0;
    }
    options o = {0, 1000, 1, argc > 1 && !strcmp(argv[1], "--group")};
    int first = 1 + o.grouped;
    int count = argc - first;
    if (count > 3 || (count >= 1 && !number(argv[first], UINT32_MAX, &o.seed)) ||
        (count >= 2 && !number(argv[first+1], 10000, &o.bp)) ||
        (count >= 3 && !number(argv[first+2], 65536, &o.shards)) || !o.shards) {
        fputs(usage, stderr);
        return 2;
    }
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) < 0 ||
        _setmode(_fileno(stdout), _O_BINARY) < 0) return 1;
#endif
    char *line = (char *)malloc(RECORD_CAP);
    if (!line) {
        fputs("allocation failure\n", stderr);
        return 1;
    }
    int status = 0;
    size_t n = 0;
    int ch;
    while ((ch = getchar()) != EOF) {
        if (ch == '\n') {
            status = emit(line, n, &o, assign);
            if (status) break;
            n = 0;
        } else if (n == RECORD_CAP) {
            status = 2;
            break;
        } else {
            ((unsigned char *)line)[n++] = (unsigned char)ch;
        }
    }
    if (ferror(stdin)) status = 1;
    if (!status && n) status = emit(line, n, &o, assign);
    free(line);
    if (fflush(stdout) || ferror(stdout)) status = 1;
    if (status)
        fputs(status == 1 ? "I/O or allocation failure\n" :
              "record too long or missing group key\n", stderr);
    return status;
}
#endif
