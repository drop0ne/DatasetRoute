"""Read LF records from stdin and prepend the split and shard."""
import re
import sys

from dataset_route import assign

CAP = 1 << 20
USAGE = ("Usage: route [--group] [SEED [VALIDATION_BP [SHARDS]]]\n"
         "Defaults: 0 1000 1. Read LF-delimited bytes. --group uses the first TSV field.")


def main(args):
    if args == ["--help"]:
        print(USAGE)
        return 0
    grouped = args[:1] == ["--group"]
    values = args[1:] if grouped else args
    if len(values) > 3 or not all(re.fullmatch(r"0|[1-9][0-9]{0,9}", s) for s in values):
        print(USAGE, file=sys.stderr)
        return 2
    params = list(map(int, values))
    try:
        assign(b"", *params)  # Check arguments even on an empty stream.
        dest = sys.stdout.buffer
        while raw := sys.stdin.buffer.readline(CAP + 1):
            line = raw.removesuffix(b"\n")
            if len(line) > CAP:
                raise ValueError("record too long")
            key = line
            if grouped:
                key, tab, _ = line.partition(b"\t")
                if not tab or not key:
                    raise ValueError("missing group key")
            validation, shard = assign(key, *params)
            dest.write(b"validation\t" if validation else b"train\t")
            dest.write(str(shard).encode("ascii") + b"\t")
            dest.write(line)
            dest.write(b"\n")
        dest.flush()
        return 0
    except (OSError, MemoryError) as exc:
        print(f"I/O or allocation failure ({exc})", file=sys.stderr)
        try:
            sys.stdout.buffer.close()
        except OSError:
            pass
        return 1
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
