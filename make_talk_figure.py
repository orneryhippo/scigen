#!/usr/bin/env python3
"""
make_talk_figure.py – Generate an SVG-based talk figure and convert to EPS
                       (Python port of make-talk-figure.pl)

Usage:
    python make_talk_figure.py [--seed SEED] [--file FILE]
                               [--sysname NAME] [--type TYPE]

Supported types:  network (default), anything

This file is part of SCIgen.
SCIgen is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation; either version 2 of the License, or (at your
option) any later version.
"""

import sys
import os
import re
import random
import argparse
import subprocess

import scigen


FIGURE_TYPES = {
    "network":  "NETWORK_DIAGRAM",
    "anything": "ANYTHING_DIAGRAM",
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate an SVG-based talk figure",
        add_help=False,
    )
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--seed", default=None)
    parser.add_argument("--file", default=None, dest="filename")
    parser.add_argument("--sysname", default=None)
    parser.add_argument("--type", default="network", dest="fig_type")

    args = parser.parse_args()
    if args.help:
        parser.print_help(sys.stderr)
        sys.exit(1)

    if args.fig_type not in FIGURE_TYPES:
        sys.exit(f"Bad type: {args.fig_type}")

    # ── seed ──────────────────────────────────────────────────────────────────
    if args.seed is not None:
        seed = int(args.seed)
    else:
        seed = random.randint(0, 0xFFFFFFFF)
    random.seed(seed)

    # ── temp file paths ───────────────────────────────────────────────────────
    pid = os.getpid()
    tmp_pre  = f"/tmp/scimaketalkfig.{pid}"
    svg_file = f"{tmp_pre}.svg"
    eps_file = f"{tmp_pre}.eps"
    png_file = f"{tmp_pre}.png"

    if args.filename:
        eps_file = args.filename

    # ── load svg_figures.in ───────────────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(script_dir, "svg_figures.in"), 'r') as fh:
        dat: dict = {}
        scigen.read_rules(fh, dat, debug=0)
    compiled_re = scigen.compute_re(dat)

    # ── set figure type ───────────────────────────────────────────────────────
    dat["FIGURE_TYPE"] = [FIGURE_TYPES[args.fig_type]]

    # ── network-specific setup ────────────────────────────────────────────────
    if args.fig_type == "network":
        num_nodes = int(
            scigen.generate(dat, "NETWORK_NUM_COMPS", compiled_re, 0, False)
        )

        dat["COMPUTERS"] = [f"COMPUTERS_{num_nodes}"]

        num_edges = random.randint(0, num_nodes // 2) + int(num_nodes * 3 / 2) - 1
        if num_edges > 16:
            num_edges = 16
        elif num_edges == 0:
            num_edges = 1
        dat["LINES"] = [f"LINE_P2P_{num_edges}"]

        num_partners = random.randint(0, num_nodes - 1) + 1
        dat["COMPUTER_PARTNERS"] = [f"COMPUTER_PARTNER_{num_partners}"]

    compiled_re = scigen.compute_re(dat)

    # ── generate SVG ──────────────────────────────────────────────────────────
    svg = scigen.generate(dat, "SVG_FIG", compiled_re, debug=0, pretty=False)

    # Expand relative hrefs to absolute paths (mirrors the Perl: s/href="(.*)"/href="$PWD\/$1"/)
    cwd = os.getcwd()
    svg = re.sub(
        r'href="((?!/).*)"',
        lambda m: f'href="{cwd}/{m.group(1)}"',
        svg,
        flags=re.IGNORECASE,
    )

    # ── post-process: replace OLDPOINT placeholders ───────────────────────────
    lines = svg.split('\n')
    positions: list[str] = []
    svg_out_lines: list[str] = []

    for line in lines:
        # Collect positions of placed objects
        m = re.search(
            r'x="(\d+)"\s+y="(\d+)"\s+width="(\d+)px"\s+height="(\d+)px"',
            line
        )
        if m:
            cx = int(m.group(1)) + int(m.group(3)) // 2
            cy = int(m.group(2)) + int(m.group(4)) // 2
            positions.append(f"{cx} {cy}")

        # Replace OLDPOINT / OLDPOINT1 / OLDPOINT2 … with actual coordinates
        while re.search(r'OLDPOINT\d*', line):
            m2 = re.search(r'OLDPOINT(\d*)', line)
            num_suffix = m2.group(1)  # may be empty string
            if positions:
                point = random.choice(positions)
                xy = point.split()
                replacement = f'x{num_suffix}="{xy[0]}" y{num_suffix}="{xy[1]}"'
            else:
                replacement = f'x{num_suffix}="0" y{num_suffix}="0"'
            line = re.sub(r'OLDPOINT\d*', replacement, line, count=1)

        svg_out_lines.append(line)

    svg_out = '\n'.join(svg_out_lines)

    with open(svg_file, 'w') as f:
        f.write(svg_out)

    # ── convert SVG → PNG → EPS ───────────────────────────────────────────────
    ret = subprocess.call(
        f"inkscape -z --export-png={png_file} -b white -D {svg_file} && "
        f"convert {png_file} {eps_file}",
        shell=True
    )
    if ret != 0:
        sys.exit(f"Can't run inkscape or convert on {svg_file}")

    if not args.filename:
        ret = subprocess.call(["gv", eps_file])
        if ret != 0:
            sys.exit(f"Can't run gv on {eps_file}")
    else:
        # The Perl script copies eps_file → filename (already set above)
        pass

    # ── cleanup ───────────────────────────────────────────────────────────────
    subprocess.call(f"rm -f {tmp_pre}*", shell=True)


if __name__ == "__main__":
    main()
