#!/usr/bin/env python3
"""
make_latex.py – Generate a SCIgen LaTeX paper or talk (Python port of make-latex.pl)

Usage:
    python make_latex.py [options]

Options:
    --help                  Display this help message
    --author NAME           An author of the paper (repeatable)
    --seed SEED             Seed the PRNG
    --file FILE             Save the postscript/PDF in this file
    --tar  FILE             Tar all generated files into FILE
    --savedir DIR           Save files in DIR without running LaTeX/dvips
    --remote                Use scigend daemon for system-name resolution
    --talk                  Generate a talk instead of a paper
    --title TITLE           Set the paper/talk title
    --sysname NAME          Set the system name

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
import shutil
import tempfile

import scigen

# ── helpers ────────────────────────────────────────────────────────────────────

def usage_and_exit(parser: argparse.ArgumentParser) -> None:
    parser.print_help(sys.stderr)
    sys.exit(1)


def get_system_name(name_dat: dict, name_re, remote: bool) -> str:
    """Generate (or fetch remotely) a system name."""
    if remote:
        name = scigen.get_system_name_remote()
    else:
        name = scigen.generate(name_dat, "SYSTEM_NAME", name_re, debug=0, pretty=False)
        name = name.strip()

    r = random.random()
    if r < 0.1:
        name = r"{{\em {}}}".format(name)
    elif len(name) <= 6 and r < 0.4:
        name = name.upper()
    return name


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a SCIgen LaTeX paper or talk",
        add_help=False,
    )
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--author", action="append", default=[],
                        metavar="NAME", dest="authors")
    parser.add_argument("--seed", default=None)
    parser.add_argument("--file", default=None, dest="outfile")
    parser.add_argument("--tar", default=None)
    parser.add_argument("--savedir", default=None)
    parser.add_argument("--remote", action="store_true", default=False)
    parser.add_argument("--talk", action="store_true", default=False)
    parser.add_argument("--title", default=None)
    parser.add_argument("--sysname", default=None)

    args = parser.parse_args()
    if args.help:
        usage_and_exit(parser)

    # ── seed the PRNG ─────────────────────────────────────────────────────────
    if args.seed is not None:
        seed = int(args.seed)
    else:
        seed = random.randint(0, 0xFFFFFFFF)
    random.seed(seed)

    # ── temp directory setup ──────────────────────────────────────────────────
    pid = os.getpid()
    tmp_dir = f"/tmp/scitmp.{pid}"
    tmp_pre = os.path.join(tmp_dir, f"scimakelatex.")
    tex_prefix = f"scimakelatex.{pid}"
    tex_file = f"{tmp_pre}{pid}.tex"
    dvi_file = f"{tmp_pre}{pid}.dvi"
    ps_file  = f"{tmp_pre}{pid}.ps"
    pdf_file = f"{tmp_pre}{pid}.pdf"
    bib_file = os.path.join(tmp_dir, "scigenbibfile.bib")
    class_files = ["IEEEtran.cls", "IEEE.bst"]

    os.makedirs(tmp_dir, exist_ok=True)

    # ── system-name resolution ────────────────────────────────────────────────
    name_dat: dict = {}
    name_re = None

    def _ensure_name_rules():
        nonlocal name_re
        if name_re is None:
            with open("system_names.in", 'r') as fh:
                scigen.read_rules(fh, name_dat, debug=0)
            name_re = scigen.compute_re(name_dat)

    if args.sysname:
        sysname = args.sysname
    else:
        if not args.remote:
            _ensure_name_rules()
        sysname = get_system_name(name_dat, name_re, args.remote)

    # ── load grammar and generate LaTeX ──────────────────────────────────────
    tex_dat: dict = {}
    rules_file = "talkrules.in" if args.talk else "scirules.in"
    start_rule = "SCITALK_LATEX" if args.talk else "SCIPAPER_LATEX"

    with open(rules_file, 'r') as tex_fh:
        scigen.read_rules(tex_fh, tex_dat, debug=0)

    tex_dat["SYSNAME"] = [sysname]
    tex_dat["AUTHOR_NAME"] = list(args.authors)

    # Build SCIAUTHORS string
    authors = args.authors
    author_parts = []
    for i, _ in enumerate(authors):
        author_parts.append("AUTHOR_NAME")
        if i < len(authors) - 2:
            author_parts.append(", ")
        elif i == len(authors) - 2:
            author_parts.append(" and ")
    tex_dat["SCIAUTHORS"] = ["".join(author_parts)]

    tex_re = scigen.compute_re(tex_dat)

    if args.title:
        tex_dat["SCI_TITLE"] = [args.title]
        tex_re = scigen.compute_re(tex_dat)

    tex = scigen.generate(tex_dat, start_rule, tex_re, debug=0, pretty=True)

    with open(tex_file, 'w') as f:
        f.write(tex)

    # ── scan .tex for figures and citations ───────────────────────────────────
    cite_labels: dict = {}
    figures: list = []

    script_dir = os.path.dirname(os.path.abspath(__file__))

    with open(tex_file, 'r') as f:
        for line in f:
            # gnuplot figures
            m = re.search(r'figure=(figure.*),', line)
            if m:
                figfile = os.path.join(tmp_dir, m.group(1))
                done = False
                while not done:
                    newseed = random.randint(0, 0xFFFFFFFF)
                    color_arg = ["--color"] if args.talk else []
                    ret = subprocess.call(
                        [sys.executable,
                         os.path.join(script_dir, "make_graph.py"),
                         "--file", figfile,
                         "--seed", str(newseed)] + color_arg
                    )
                    if ret == 0:
                        done = True
                figures.append(figfile)

            # diagram figures
            m2 = re.search(r'[=\{](dia[^\,\}]*)[\,\}]', line)
            if m2:
                figfile = os.path.join(tmp_dir, m2.group(1))
                done = False
                while not done:
                    newseed = random.randint(0, 0xFFFFFFFF)
                    neato_path = shutil.which("neato")
                    if neato_path:
                        ret = subprocess.call(
                            [sys.executable,
                             os.path.join(script_dir, "make_diagram.py"),
                             "--sys", sysname,
                             "--file", figfile,
                             "--seed", str(newseed)]
                        )
                        if ret == 0 and os.path.isfile(figfile):
                            done = True
                    else:
                        ret = subprocess.call(
                            [sys.executable,
                             os.path.join(script_dir, "make_graph.py"),
                             "--file", figfile,
                             "--seed", str(newseed)]
                        )
                        if ret == 0:
                            done = True
                figures.append(figfile)

            # talk SVG figures
            m3 = re.search(r'[=\{]([^\{]*)-( talkfig[^\,\}]*)[\,\}]', line)
            if m3:
                fig_type = m3.group(1)
                fig_name = m3.group(2)
                figfile = os.path.join(tmp_dir, f"{fig_type}-{fig_name}")
                done = False
                while not done:
                    newseed = random.randint(0, 0xFFFFFFFF)
                    ret = subprocess.call(
                        [sys.executable,
                         os.path.join(script_dir, "make_talk_figure.py"),
                         "--file", figfile,
                         "--seed", str(newseed),
                         "--type", fig_type]
                    )
                    if ret == 0:
                        done = True
                figures.append(figfile)

            # citations
            tmp_line = line
            while True:
                mc = re.search(r'(cite:\d+)[,\}]', tmp_line)
                if not mc:
                    break
                cite_labels[mc.group(1)] = 1
                tmp_line = tmp_line[mc.end():]
            mc2 = re.search(r'(cite:\d+)$', line.rstrip())
            if mc2:
                cite_labels[mc2.group(1)] = 1

    # ── generate BibTeX ───────────────────────────────────────────────────────
    for author in authors:
        for _ in range(10):
            tex_dat.setdefault("SCI_SOURCE", []).append(author)

    with open(bib_file, 'w') as bib_fh:
        for clabel in cite_labels:
            sysname_cite = get_system_name(name_dat, name_re, args.remote)
            tex_dat["SYSNAME"] = [sysname_cite]
            tex_dat["CITE_LABEL_GIVEN"] = [clabel]
            tex_re = scigen.compute_re(tex_dat)
            bib = scigen.generate(tex_dat, "BIBTEX_ENTRY", tex_re, debug=0, pretty=True)
            bib_fh.write(bib)

    # ── run LaTeX / dvips ─────────────────────────────────────────────────────
    seed_string = f"seed={seed} " + " ".join(f"author={a}" for a in authors)

    if not args.savedir:
        land = "-t landscape" if args.talk else ""
        # Copy class files to tmp_dir
        for cf in class_files:
            shutil.copy(cf, tmp_dir)

        latex_cmd = (
            f"cd {tmp_dir} && "
            f"latex {tex_prefix} && "
            f"bibtex {tex_prefix} && "
            f"latex {tex_prefix} && "
            f"latex {tex_prefix} && "
            f"rm -f {' '.join(class_files)}"
        )
        ret = subprocess.call(latex_cmd, shell=True)
        if ret != 0:
            sys.exit("Couldn't run LaTeX.")

        dvips_cmd = f"dvips {land} -o {ps_file} {dvi_file}"
        ret = subprocess.call(dvips_cmd, shell=True)
        if ret != 0:
            sys.exit("Couldn't run dvips.")

        if args.outfile:
            f_out = args.outfile
            if args.talk:
                ret = subprocess.call(f"ps2pdf {ps_file} {pdf_file}", shell=True)
                if ret != 0:
                    sys.exit("Couldn't ps2pdf.")
                shutil.copy(pdf_file, f_out)
            else:
                shutil.copy(ps_file, f_out)
        elif args.talk:
            ret = subprocess.call(f"ps2pdf {ps_file} {pdf_file} && acroread {pdf_file}",
                                  shell=True)
            if ret != 0:
                sys.exit("Couldn't ps2pdf/acroread.")
        else:
            ret = subprocess.call(f"gv {ps_file}", shell=True)
            if ret != 0:
                sys.exit("Couldn't gv.")

    # ── tar / savedir ─────────────────────────────────────────────────────────
    if args.tar or args.savedir:
        tartmp = os.path.join(tmp_dir, f"tartmp.{pid}")
        os.makedirs(tartmp, exist_ok=True)
        all_files = [tex_file] + class_files + figures + [bib_file]
        for af in all_files:
            try:
                shutil.copy(af, tartmp)
            except Exception:
                pass
        seed_txt = os.path.join(tartmp, "seed.txt")
        with open(seed_txt, 'w') as sf:
            sf.write(seed_string + "\n")

        if args.tar:
            tgz = os.path.join(tartmp, f"{pid}.tgz")
            basenames = [os.path.basename(x) for x in all_files] + ["seed.txt"]
            ret = subprocess.call(
                f"cd {tartmp} && tar -czf {tgz} {' '.join(basenames)}",
                shell=True
            )
            if ret != 0:
                sys.exit(f"Couldn't tar to {args.tar}")
            shutil.copy(tgz, args.tar)
            shutil.rmtree(tartmp, ignore_errors=True)
        else:
            # savedir
            save = args.savedir
            if os.path.isdir(save):
                shutil.rmtree(save)
            shutil.move(tartmp, save)
    else:
        print(seed_string)

    # ── cleanup ───────────────────────────────────────────────────────────────
    for f_path in figures:
        try:
            os.unlink(f_path)
        except OSError:
            pass
    try:
        os.unlink(bib_file)
    except OSError:
        pass
    # Remove tmp tex/dvi/ps/pdf and diagram temp files
    for f_path in [tex_file, dvi_file, ps_file, pdf_file]:
        try:
            os.unlink(f_path)
        except OSError:
            pass
    subprocess.call(f"rm -f {tmp_dir}/dia*.tmp", shell=True)
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass


if __name__ == "__main__":
    main()
