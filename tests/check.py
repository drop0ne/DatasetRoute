"""Run portable contract tests and a small end-to-end throughput experiment."""
from collections import Counter
import os
from pathlib import Path
from random import Random
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from dataset_route import assign

APPS = {"C": [ROOT / "build" / "route-c"],
        "C++": [ROOT / "build" / "route-cpp"],
        "Python": [sys.executable, ROOT / "python" / "route_cli.py"]}
COUNT = 0


def native_api(source, header, language, compiler, dialect):
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        shutil.copyfile(ROOT / language / header, directory / header)
        demo = f"demo.{language}"
        (directory / demo).write_text(source, encoding="ascii")
        args = shlex.split(compiler) + [f"-std={dialect}", "-Wall", "-Wextra", "-Werror",
                                      "-Wconversion", "-Wpedantic", demo, "-o", "demo"]
        subprocess.run(args, cwd=temp, timeout=30, check=True)
        subprocess.run([directory / "demo"], cwd=temp, timeout=10, check=True)


class Tests(unittest.TestCase):
    def check(self, args, data, expected=b"", code=0):
        global COUNT
        for label, app in APPS.items():
            COUNT += 1
            result = subprocess.run(app + list(map(str, args)), input=data,
                                    capture_output=True, timeout=20)
            self.assertEqual(result.returncode, code, (label, args, result.stderr[:300]))
            self.assertEqual(bool(result.stderr), bool(code))
            self.assertEqual(len(result.stdout), len(expected), label)
            self.assertTrue(result.stdout == expected, (label, args, result.stdout[:80]))

    def test_golden(self):
        self.check([], b"")
        self.check([42, 2500, 8], b"alpha\nhello\n\n\0b\n\xff\nfew",
                   b"train\t6\talpha\nvalidation\t2\thello\ntrain\t2\t\n"
                   b"train\t7\t\0b\ntrain\t1\t\xff\nvalidation\t4\tfew\n")
        self.check(["--group", 42, 2500, 8], b"hello\ta\nhello\tb\tc\nalpha\t",
                   b"validation\t2\thello\ta\nvalidation\t2\thello\tb\tc\ntrain\t6\talpha\t\n")
        self.check([0, 0], b"\n\r\n", b"train\t0\t\ntrain\t0\t\r\n")
        self.check([0, 10000], b"word", b"validation\t0\tword\n")

    def test_deterministic_properties(self):
        rng = Random(61589)
        keys = [bytes(rng.randrange(256) for _ in range(rng.randrange(1, 28)))
                .replace(b"\n", b"\0") for _ in range(8000)]
        keys += keys[:50]
        ids = [assign(k, 42, 2000, 8) for k in keys]
        self.assertEqual(ids[:50], ids[-50:])
        self.assertTrue(1200 < sum(x.validation for x in ids) < 2000)
        counts = Counter(x.shard for x in ids)
        self.assertEqual(set(counts), set(range(8)))
        self.assertTrue(all(700 < n < 1300 for n in counts.values()))
        for key, item in zip(keys, ids):
            self.assertEqual(item.validation, assign(key, 42, 2000, 27).validation)
            self.assertEqual(item.shard, assign(key, 42, 9000, 8).shard)
        for config in [(42, 2000, 8), (4294967295, 10000, 65536), (0, 0, 1)]:
            output = bytearray()
            for key in keys:
                val, shard = assign(key, *config)
                output.extend(b"validation\t" if val else b"train\t")
                output.extend(str(shard).encode() + b"\t" + key + b"\n")
            self.check(config, b"\n".join(keys), bytes(output))
            keys.reverse()

    def test_failures(self):
        for args in [["-1"], [4294967296], [0, 10001], [0, 0, 0], [0, 0, 65537],
                     ["01"], ["+1"], ["1.5"], ["x" * 12000], [0, 1, 2, 3], ["--missing"]]:
            self.check(args, b"", code=2)
        for record in (b"\n", b"\tbad\n", b"missing"):
            self.check(["--group"], record, code=2)
        self.check(["--group", 0, 0], b"ok\ta\nbad", b"train\t0\tok\ta\n", 2)
        for args in [("abc",), (b"a", True), (b"a", 0, "0")]:
            with self.assertRaises(TypeError):
                assign(*args)
        for params in [(-1,), (4294967296,), (1, -1), (1, 10001), (1, 5, 65537), (1, 0, 0)]:
            with self.assertRaises(ValueError):
                assign(b"", *params)

    def test_limits(self):
        key = b"X" * (1 << 20)
        self.check([1, 0], key + b"\n", b"train\t0\t" + key + b"\n")
        self.check([1, 0], key, b"train\t0\t" + key + b"\n")
        self.check([], key + b"x\n", code=2)
        self.check([], b"ok\n" + key + b"x", b"train\t0\tok\n", 2)

    def test_native_apis(self):
        native_api(r'''
#include "dataset_route.h"
#include <assert.h>
int main(void) {
    dr_assignment a;
    assert(dr_assign("hello", 5, 42, 2500, 8, &a) == DR_OK);
    assert(a.validation && a.shard == 2);
    assert(dr_assign(NULL, 0, 0, 0, 1, &a) == DR_OK);
    assert(!a.validation && !a.shard);
    assert(dr_assign(NULL, 1, 0, 0, 1, &a) == DR_INVALID);
    assert(dr_assign(NULL, 0, 1, 0, 0, &a) == DR_INVALID);
    assert(dr_assign(NULL, 0, 1, 0, 1, NULL) == DR_INVALID);
    assert(dr_assign(NULL, 0, UINT64_MAX, 0, 1, &a) == DR_INVALID);
    return 0;
}
''', "dataset_route.h", "c", os.getenv("CC", "cc"), "c11")
        native_api(r'''
#include "dataset_route.hpp"
#include <cassert>
int main() {
    const auto v = dataset_route::assign("hello", 42, 2500, 8);
    assert(v.validation && v.shard == 2);
    assert(dataset_route::assign(std::string_view("\0b", 2), 42, 2500, 8).shard == 7);
    try { dataset_route::assign("", 1, 10001, 1); }
    catch (const std::invalid_argument &) { return 0; }
    return 1;
}
''', "dataset_route.hpp", "cpp", os.getenv("CXX", "c++"), "c++17")


def bench():
    count = 40000
    data = b"".join(f"row-{i:08d}\t".encode() + b"x" * 50 + b"\n" for i in range(count))
    print(f"Records={count} bytes={len(data)} median of 3 CLI runs")
    for label, app in APPS.items():
        timings = []
        for _ in range(3):
            start = time.perf_counter()
            subprocess.run(app + ["42", "2000", "8"], input=data, stdout=subprocess.DEVNULL,
                           check=True, timeout=60)
            timings.append(time.perf_counter() - start)
        t = statistics.median(timings)
        print(f"{label} {t:.4f} s {count/t:.0f} records/s {len(data)/2**20/t:.2f} MiB/s")


if __name__ == "__main__":
    if sys.argv[1:] == ["--bench"]:
        bench()
    else:
        suite = unittest.main(verbosity=2, exit=False)
        print(f"CLI invocations: {COUNT}")
        sys.exit(not suite.result.wasSuccessful())
