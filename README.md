# DatasetRoute 0.1.0

**Copyright © 2026 Jacob Dougherty. All rights reserved.**

This code is public for researchers and testers. For licensing and permissions,
contact [drop0ne@outlook.com](mailto:drop0ne@outlook.com). I’m open to fair,
good-faith proposals. [Read the full notice](LICENSE).

Route each byte key to training or validation and a zero-based shard. Assignments
are stable when records are reordered, retried or appended. Pass the same document,
user or source ID for every related example to keep that group together. No
collection of previous keys, network access, model or external dependency is needed.

## Quick start

Use Python 3.9+ directly. For the native CLIs, run Make with C11 and C++17
compilers in a POSIX shell. Each line below demonstrates one independent command.

~~~sh
make
printf 'hello\nalpha\n' | ./build/route-c 42 2500 8
printf 'hello\nalpha\n' | ./build/route-cpp 42 2500 8
printf 'hello\nalpha\n' | python3 python/route_cli.py 42 2500 8
printf 'hello\ta\nhello\tb\n' | ./build/route-c --group 42 2500 8
~~~

The first three filters produce two rows. The first is validation, shard 2,
payload hello. The second is train, shard 6, payload alpha. In group mode both
records belong to validation shard 2.

## Stream contract

**route [--group] [SEED [VALIDATION_BP [SHARDS]]]**

| Parameter | Default | Inclusive range |
| --- | --- | --- |
| SEED | 0 | 0 to 4294967295 |
| VALIDATION_BP | 1000 | 0 to 10000, in basis points |
| SHARDS | 1 | 1 to 65536 |

Use unsigned ASCII decimal arguments without leading zeroes. Input is a stream of
LF-delimited binary records up to 1 MiB each, excluding LF. A last nonempty
unterminated record is accepted. Empty records, tabs, NUL, carriage returns and
arbitrary bytes are significant. Use a UTF-8 validator or normalize line endings
before routing if required. A compatible upstream source is RecordStream --emit.

The default key is the complete payload. With **--group**, the first tab is
required and the key is the nonempty byte prefix before it. Output is the ASCII
label **train** or **validation**, a tab, the decimal shard, a tab, the entire
original payload and LF. Split only at the first two tabs. Each split has its
own shard numbering from zero. Route rows to separate destinations downstream.

Exit status 0 indicates success, 1 an I/O or memory failure, and 2 invalid
arguments or a bad record. A stream can already have emitted complete records on
failure. Check exit status before accepting any output. For durable jobs, stage
output in a temporary file and install it after successful completion.

## Standalone libraries

Copy only the single header or module for the chosen language. The driver
under common is used only by the native CLI programs. Library calls scan the
key in linear time and use constant auxiliary space. The CLI adds one bounded
record buffer. The 1 MiB cap applies to the CLI alone.

| File | Call | Errors |
| --- | --- | --- |
| c/dataset_route.h | dr_assign("hello", 5, 42, 2500, 8, &a) with dr_assignment a | DR_OK or DR_INVALID, output untouched on error |
| cpp/dataset_route.hpp | dataset_route::assign("hello", 42, 2500, 8) | std::invalid_argument |
| python/dataset_route.py | assign(b"hello", 42, 2500, 8) | TypeError or ValueError |

Read the **validation** flag and **shard** integer from the returned assignment.
C requires a valid output pointer and a readable key buffer of the given size.
A NULL key is accepted for zero bytes. C++ callers with embedded zeroes should
pass an explicit length in std::string_view. Python expects bytes, plus integer
parameters. C++ and Python have the same defaults as the CLI.

## Version 1 routing specification

Unsigned arithmetic wraps modulo 2^64 throughout the hash. Use 8-bit bytes.
The scheme is noncryptographic and intended for reproducible partitioning.

1. Set h to the FNV-1a 64-bit offset 14695981039346656037. For each byte b of
   the four-byte little-endian seed followed by the exact key, set
   h = (h XOR b) * 1099511628211.
2. Independently for domains d = 1 (split) and d = 2 (shard), append one
   domain byte using x = (h XOR d) * 1099511628211. Mix x using the following
   unsigned right shifts and multipliers in order.

~~~text
x = (x XOR (x >> 30)) * 0xbf58476d1ce4e5b9
x = (x XOR (x >> 27)) * 0x94d049bb133111eb
x = x XOR (x >> 31)
~~~

3. Validation is true if the domain 1 result modulo 10000 is strictly less
   than VALIDATION_BP. The shard is the domain 2 result modulo SHARDS.

Changing the shard count leaves the split unchanged. Changing the validation
threshold leaves the shard unchanged. Splits approximate a fraction of distinct
keys. Uneven group sizes, repetitions, small datasets and modulo reduction can
skew counts. There is no exact quota, stratification, deduplication or protection
against deliberately chosen keys. Near-duplicates may cross splits unless
grouped explicitly. Keep seed, thresholds, version, grouping rule and prior
normalization choices with the dataset for reproduction.

## Tests and performance

~~~sh
make test
make bench
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 make sanitize
make clean
~~~

The sanitizer target uses Linux GCC or compatible sanitizer flags. Leak checking
was disabled because the test host runs under tracing. Regular and instrumented
runs passed 81 CLI invocations each, including 8,050 reproducible binary records
under three configurations, golden vectors, a group fixture, invalid arguments,
bad records, exact size limits, and isolated library checks. CLI builds use
strict warnings. Isolated interface examples compile independently of CLI flags.

On one Linux x86-64 run with GCC/G++ 14.2 at -O2 and Python 3.12, the median
of three end-to-end runs over 40,000 synthetic 64-byte rows, including startup,
stdin and output to the null device, was 43.75 MiB/s in C, 36.40 MiB/s in C++
and 3.00 MiB/s in Python. This is a local measurement. Re-run the benchmark
to compare systems. Version 0.1.0 is the first standalone release.
