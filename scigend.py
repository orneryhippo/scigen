#!/usr/bin/env python3
"""
scigend.py – SCIgen TCP daemon (Python port of scigend)

Listens on SCIGEND_PORT (default 4724) and serves system names on demand.
Each connection sends one line (the request), and the daemon responds with
a generated system name followed by a newline, then closes the connection.

Usage:
    python scigend.py

This file is part of SCIgen.
SCIgen is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation; either version 2 of the License, or (at your
option) any later version.
"""

import os
import re
import random
import socketserver
import sys

import scigen

# ── module-level state (loaded once at startup) ────────────────────────────────
_name_dat: dict = {}
_name_re = None


def _initialize() -> None:
    """Load all rule files into module-level dicts."""
    global _name_re

    script_dir = os.path.dirname(os.path.abspath(__file__))

    with open(os.path.join(script_dir, "system_names.in"), 'r') as fh:
        scigen.read_rules(fh, _name_dat, debug=0)
    _name_re = scigen.compute_re(_name_dat)

    # Also pre-load scirules.in (kept for daemon completeness / future use)
    _tex_dat: dict = {}
    with open(os.path.join(script_dir, "scirules.in"), 'r') as fh:
        scigen.read_rules(fh, _tex_dat, debug=0)


def _get_system_name() -> str:
    """Generate and optionally style a system name."""
    name = scigen.generate(_name_dat, "SYSTEM_NAME", _name_re, debug=0, pretty=False)
    name = name.strip()

    r = random.random()
    if r < 0.1:
        name = r"{{\em {}}}".format(name)
    elif len(name) <= 6 and r < 0.4:
        name = name.upper()

    return name


# ── request handler ────────────────────────────────────────────────────────────

class ScigenHandler(socketserver.StreamRequestHandler):
    """
    Handle one client connection.

    Protocol (mirrors the Perl daemon):
      client  → one line of text (e.g. "SYSTEM_NAME\\n")
      server  → generated system name + "\\n", then closes
    """

    def handle(self) -> None:
        try:
            line = self.rfile.readline().decode(errors='replace').strip()
            print(f"Received message: {line}")
            name = _get_system_name()
            self.wfile.write((name + "\n").encode())
        except Exception as exc:
            print(f"Handler error: {exc}", file=sys.stderr)


# ── entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    print(f"about to use port {scigen.SCIGEND_PORT}")

    _initialize()
    print("Initialized . . .")

    with socketserver.TCPServer(("", scigen.SCIGEND_PORT), ScigenHandler) as server:
        server.allow_reuse_address = True
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down.")


if __name__ == "__main__":
    main()
