#!/usr/bin/env python3
"""
make_graph.py – Generate a random gnuplot graph (Python port of make-graph.pl)

Usage:
    python make_graph.py [--seed SEED] [--file FILE] [--color]

This file is part of SCIgen.
SCIgen is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation; either version 2 of the License, or (at your
option) any later version.
"""

import sys
import os
import re
import math
import random
import argparse
import subprocess
import tempfile

import scigen


# ── noise helper ───────────────────────────────────────────────────────────────

MARGIN = 0.1

def add_noise(x: float) -> float:
    n = random.random() * abs(x * (MARGIN * 2))
    return x + (n - MARGIN)


# ── safe expression evaluator ──────────────────────────────────────────────────

_SAFE_NAMES = {
    k: v for k, v in vars(math).items() if not k.startswith('_')
}
_SAFE_NAMES['abs'] = abs

def safe_eval(expr: str) -> float | None:
    """Evaluate a numeric expression with standard math functions."""
    try:
        result = eval(expr, {"__builtins__": {}}, _SAFE_NAMES)  # noqa: S307
        if result is None or (isinstance(result, float) and math.isnan(result)):
            return None
        return float(result)
    except Exception:
        return None


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a random gnuplot graph",
        add_help=False,
    )
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--seed", default=None)
    parser.add_argument("--file", default=None, dest="filename")
    parser.add_argument("--color", action="store_true", default=False)

    args = parser.parse_args()
    if args.help:
        parser.print_help(sys.stderr)
        sys.exit(1)

    # ── seed ──────────────────────────────────────────────────────────────────
    if args.seed is not None:
        seed = int(args.seed)
    else:
        seed = random.randint(0, 0xFFFFFFFF)
    random.seed(seed)

    # ── axis range ────────────────────────────────────────────────────────────
    xmax = xmin = 0
    while xmax == xmin:
        xmax = random.randint(0, 99) + 10        # 10..109
        xmin = xmax - random.randint(0, 2 * xmax)

    NUM_POINTS_SCATTER = random.randint(0, 999) + 100
    NUM_POINTS_CURVE   = random.randint(0, 99)  + 10
    NUM_BARS           = random.randint(0, 19)  + 10

    # ── load scirules.in ──────────────────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(script_dir, "scirules.in"), 'r') as fh:
        dat: dict = {}
        scigen.read_rules(fh, dat, debug=0)
    compiled_re = scigen.compute_re(dat)

    graph = scigen.generate(dat, "GNUPLOT", compiled_re, debug=0, pretty=False)
    graph_lines = graph.split('\n')

    # ── load functions.in ─────────────────────────────────────────────────────
    with open(os.path.join(script_dir, "functions.in"), 'r') as fh:
        funcdat: dict = {}
        scigen.read_rules(fh, funcdat, debug=0)
    func_re = scigen.compute_re(funcdat)

    # ── temp files ────────────────────────────────────────────────────────────
    pid = os.getpid()
    tmp_dir = f"/tmp/scigengraph."
    gpfile   = f"{tmp_dir}{pid}.gnuplot"
    epsfile  = f"{tmp_dir}{pid}.eps"
    datafile = f"{tmp_dir}{pid}.dat"

    if args.filename:
        epsfile = args.filename

    # ── parse graph descriptor ────────────────────────────────────────────────
    graph_type = None
    curves = 0
    error = False
    labels = []
    num_points = 10

    with open(gpfile, 'w') as gpfh:
        color_str = "color" if args.color else ""
        gpfh.write(f'set terminal postscript eps {color_str} 26\n')
        gpfh.write(f'set output "{epsfile}"\n')

        for line in graph_lines:
            m = re.match(r'graphtype (.*)=(.*)', line)
            if m:
                graph_type = m.group(1)
                curves = int(m.group(2))
                num_points = NUM_POINTS_SCATTER if graph_type == "scatter" else NUM_POINTS_CURVE
                continue

            m2 = re.match(r'curvelabel (.*)', line)
            if m2:
                labels.append(m2.group(1))
                continue

            if re.search(r'errorbars', line):
                error = True
                continue

            gpfh.write(line + '\n')

        # ── build x values ────────────────────────────────────────────────────
        x_vals = []
        if graph_type == "bargraph":
            step = (xmax - xmin) / NUM_BARS if NUM_BARS else 1
            v = xmin
            while v <= xmax:
                x_vals.append(v)
                v += step
        else:
            for _ in range(num_points):
                x_vals.append(random.random() * (xmax - xmin) + xmin)
        x_vals.sort()

        # ── write plot command ────────────────────────────────────────────────
        plot_parts = []
        for i in range(curves):
            label = labels[i] if i < len(labels) else ""
            part = f"'{datafile}.{i}' {label} with "
            if graph_type == "scatter":
                part += "points"
            elif graph_type == "curve":
                part += "linespoints"
                if error:
                    part += f", '{datafile}.{i}' notitle with errorbars"
            elif graph_type == "cdf":
                part += "lines"
            else:
                part += "boxes"
            plot_parts.append(part)

        gpfh.write("plot " + ", ".join(plot_parts) + "\n")

    # ── generate data files ───────────────────────────────────────────────────
    for i in range(curves):
        actual_points = 0
        y_cdf = []

        while actual_points == 0:
            y_cdf = []
            func = scigen.generate(funcdat, "EXPR", func_re, debug=0, pretty=False)

            with open(f"{datafile}.{i}", 'w') as dat_fh:
                for x in x_vals:
                    expr = func.replace("xxx", str(x))
                    y = safe_eval(expr)
                    if y is None:
                        continue

                    yn = add_noise(y)

                    if graph_type == "curve" and error:
                        ymin = yn - random.random() * abs(yn)
                        ymax = yn + random.random() * abs(yn)
                        yn_str = f"{yn} {ymin} {ymax}"
                    else:
                        yn_str = str(yn)

                    if graph_type != "cdf":
                        dat_fh.write(f"{x} {yn_str}\n")
                    else:
                        prev = y_cdf[-1] if y_cdf else 0.0
                        y_cdf.append(abs(yn) + prev)

                    actual_points += 1

        # CDF normalisation pass
        if graph_type == "cdf" and y_cdf:
            total = y_cdf[-1]
            with open(f"{datafile}.{i}", 'w') as dat_fh:
                for k, (x, y) in enumerate(zip(x_vals, y_cdf)):
                    ynorm = y / total if total else 0.0
                    dat_fh.write(f"{x} {ynorm}\n")

    # ── run gnuplot ───────────────────────────────────────────────────────────
    ret = subprocess.call(["gnuplot", gpfile])
    if ret != 0:
        _clean(tmp_dir, pid)
        sys.exit(f"Couldn't run gnuplot {gpfile}")

    if not args.filename:
        ret = subprocess.call(["gv", epsfile])
        if ret != 0:
            _clean(tmp_dir, pid)
            sys.exit(f"Couldn't gv {epsfile}")

    _clean(tmp_dir, pid)


def _clean(tmp_dir: str, pid: int) -> None:
    import glob
    for f in glob.glob(f"{tmp_dir}{pid}*"):
        try:
            os.unlink(f)
        except OSError:
            pass


if __name__ == "__main__":
    main()
