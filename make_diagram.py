#!/usr/bin/env python3
"""
make_diagram.py – Generate a random graphviz architecture diagram
                  (Python port of make-diagram.pl)

Usage:
    python make_diagram.py --sysname NAME [--seed SEED] [--file FILE]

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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a random graphviz architecture diagram",
        add_help=False,
    )
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--seed", default=None)
    parser.add_argument("--file", default=None, dest="filename")
    parser.add_argument("--sysname", "--sys", default=None, dest="sysname")

    args = parser.parse_args()
    if args.help:
        parser.print_help(sys.stderr)
        sys.exit(1)

    if args.sysname is None:
        sys.exit("--sysname required")

    # ── seed ──────────────────────────────────────────────────────────────────
    if args.seed is not None:
        seed = int(args.seed)
    else:
        seed = random.randint(0, 0xFFFFFFFF)
    random.seed(seed)

    # ── temp file paths ───────────────────────────────────────────────────────
    pid = os.getpid()
    tmp_pre = f"/tmp/scimakediagram.{pid}"
    viz_file = f"{tmp_pre}.viz"
    eps_file = f"{tmp_pre}.eps"

    if args.filename:
        eps_file = args.filename

    # ── load graphviz.in ──────────────────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(script_dir, "graphviz.in"), 'r') as fh:
        dat: dict = {}
        scigen.read_rules(fh, dat, debug=0)
    compiled_re = scigen.compute_re(dat)

    # ── generate structural parameters ────────────────────────────────────────
    label_types = [
        "NODE_LABEL_LET", "NODE_LABEL_PROG",
        "NODE_LABEL_NET", "NODE_LABEL_IP",
        "NODE_LABEL_HW",  "NODE_LABEL_DEC",
    ]
    edge_label_types = [
        '""', '""', '""', '""', '""', "EDGE_LABEL_YESNO",
    ]
    graph_type_map = {
        "digraph": "DIR_LAYOUT",
        "graph":   "UNDIR_LAYOUT",
    }
    edge_op_map = {
        "digraph": "->",
        "graph":   "--",
    }

    num_nodes    = int(scigen.generate(dat, "NUM_NODES",        compiled_re, 0, False))
    graph_type   = scigen.generate(dat, "PICK_GRAPH_TYPE",  compiled_re, 0, False).strip()
    label_idx    = int(scigen.generate(dat, "PICK_LABEL_TYPE", compiled_re, 0, False))
    shape_type   = scigen.generate(dat, "PICK_SHAPE_TYPE",  compiled_re, 0, False).strip()

    edge_label_type = edge_label_types[label_idx]
    label_type      = label_types[label_idx]
    dir_rule        = graph_type_map.get(graph_type, "DIR_LAYOUT")
    edge_type       = edge_op_map.get(graph_type, "->")
    program         = scigen.generate(dat, dir_rule, compiled_re, 0, False).strip()

    # good number of edges: n-1 → 2n-1
    num_edges = random.randint(0, num_nodes - 1) + num_nodes
    if num_edges > 16:
        num_edges = 16
    elif num_edges == 0:
        num_edges = 1

    # ── inject computed values into rules ─────────────────────────────────────
    dat["GRAPH_DIR"]   = [graph_type]
    dat["NODE_LABEL"]  = [label_type]
    dat["EDGEOP"]      = [edge_type]
    dat["EDGE_LABEL"]  = [edge_label_type]
    dat["NODES"]       = [f"NODES_{num_nodes}"]
    dat["EDGES"]       = [f"EDGES_{num_edges}"]

    # Strip italic markup for use in diagrams
    sysname = args.sysname
    m = re.match(r'\{\\em (.*)\}', sysname)
    if m:
        sysname = m.group(1)
    dat["SYSNAME"] = [sysname]

    shapes = shape_type.split()
    dat["SHAPE_TYPE"] = shapes

    compiled_re = scigen.compute_re(dat)

    # ── generate graphviz source ──────────────────────────────────────────────
    graph_file = scigen.generate(dat, "GRAPHVIZ", compiled_re, debug=0, pretty=False)

    with open(viz_file, 'w') as f:
        f.write(graph_file)

    # ── render with graphviz ──────────────────────────────────────────────────
    ret = subprocess.call(
        f"{program} -Tps {viz_file} > {eps_file}.tmp && "
        f"ps2epsi {eps_file}.tmp {eps_file}",
        shell=True
    )
    if ret != 0:
        sys.exit(f"Can't run {program} on {viz_file}")

    # Fix bounding box on Linux (ps2epsi quirk)
    uname = subprocess.check_output(["uname"], text=True).strip()
    if uname == "Linux":
        bb_out = subprocess.check_output(
            f"grep 'BoundingBox' {eps_file}.tmp | tail -1",
            shell=True, text=True
        ).strip()
        if bb_out:
            subprocess.call(
                f"sed -i 's/%%BoundingBox.*/{bb_out}/' {eps_file}",
                shell=True
            )

    if not args.filename:
        ret = subprocess.call(["gv", eps_file])
        if ret != 0:
            sys.exit(f"Can't run gv on {eps_file}")

    # ── cleanup ───────────────────────────────────────────────────────────────
    subprocess.call(f"rm -f {tmp_pre}*", shell=True)


if __name__ == "__main__":
    main()
