#!/usr/bin/env python3
"""Write deploy/params.env into the repo.

Replaces every __KEY__ token in the text files of this repo with the value of KEY from the
params file. Run once after filling in the params, then commit the result.

    python3 scripts/render-params.py deploy/params.env [--dry-run]

Refuses to run while any value is still a <placeholder>, and reports any token it did not
recognise so nothing is left half-filled.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache", "build", "dist"}
TEXT_EXT = {".py", ".sh", ".yml", ".yaml", ".md", ".json", ".txt", ".sql", ".mmd", ".js", ".ts",
            ".tsx", ".jsx", ".html", ".css", ".toml", ".cfg", ".ini", ".example"}


def load(path):
    values = {}
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            sys.exit(f"{path}:{n}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not args:
        sys.exit(__doc__)
    values = load(args[0])
    bad = [k for k, v in values.items() if not v or "<" in v or ">" in v]
    if bad:
        sys.exit("Fill in these parameters first: " + ", ".join(sorted(bad)))

    # Only the keys the example file defines are tokens. Other __NAME__ strings in the code
    # (upstream Ontos sentinels such as __NO_ROLE__) are left alone.
    example = os.path.join(os.path.dirname(os.path.abspath(args[0])), "params.env.example")
    if not os.path.exists(example):
        example = os.path.join(ROOT, "deploy", "params.env.example")
    known = {f"__{k}__" for k in load(example)}

    changed = 0
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() not in TEXT_EXT:
                continue
            path = os.path.join(dp, fn)
            if os.path.abspath(path) == os.path.abspath(args[0]):
                continue
            text = open(path, encoding="utf-8", errors="replace").read()
            new = text
            for key, value in values.items():
                new = new.replace(f"__{key}__", value)
            if new != text:
                changed += 1
                if not dry:
                    open(path, "w", encoding="utf-8").write(new)

    leftover = {}
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() not in TEXT_EXT:
                continue
            path = os.path.join(dp, fn)
            if os.path.abspath(path) == os.path.abspath(args[0]) or dry:
                continue
            found = set(re.findall(r"__[A-Z][A-Z0-9_]*__", open(path, encoding="utf-8", errors="replace").read()))
            for tok in found & known:
                leftover.setdefault(tok, []).append(os.path.relpath(path, ROOT))
    print(f"{'would change' if dry else 'changed'} {changed} file(s)")
    if leftover:
        print("parameter tokens still in the files (value missing from the params file):")
        for tok, where in sorted(leftover.items()):
            print(f"  {tok}: {where[0]}" + (f" (+{len(where)-1} more)" if len(where) > 1 else ""))
        sys.exit(1)
    print("all tokens resolved")


if __name__ == "__main__":
    main()
