#!/usr/bin/env python3
"""
scigen_cli.py – Simple context-free grammar expander (Python port of scigen.pl)

Usage:
    python scigen_cli.py [--filename FILE] [--start RULE] [--pretty 0|1]
                         [--debug LEVEL] [NAME=VALUE ...]

This file is part of SCIgen.
SCIgen is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation; either version 2 of the License, or (at your
option) any later version.
"""

import sys
import argparse
import scigen


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simple context-free grammar expander",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--filename", default=None,
                        help="Input rules file (default: stdin)")
    parser.add_argument("--start", default="START",
                        help="Start rule name (default: START)")
    parser.add_argument("--pretty", type=int, default=1,
                        help="Pretty-print output (1=yes, 0=no; default: 1)")
    parser.add_argument("--debug", type=int, default=0,
                        help="Debug verbosity level (default: 0)")
    # Remaining positional args are treated as NAME=VALUE pre-seeds
    parser.add_argument("overrides", nargs="*",
                        help="NAME=VALUE rule overrides")

    args = parser.parse_args()

    # ── open the rules source ────────────────────────────────────────────────
    if args.filename:
        try:
            fh = open(args.filename, 'r')
        except OSError as e:
            sys.exit(f"cannot open input file: {args.filename}\n{e}")
    else:
        fh = sys.stdin

    # ── pre-seed rules from NAME=VALUE arguments ─────────────────────────────
    dat: dict = {}
    for override in args.overrides:
        if '=' in override:
            name, value = override.split('=', 1)
        else:
            name, value = override, ""
        dat.setdefault(name, []).append(value)

    # ── parse and generate ────────────────────────────────────────────────────
    scigen.read_rules(fh, dat, debug=args.debug)
    if args.filename:
        fh.close()

    compiled_re = scigen.compute_re(dat)
    result = scigen.generate(dat, args.start, compiled_re,
                             debug=args.debug, pretty=bool(args.pretty))
    print(result)


if __name__ == "__main__":
    main()
