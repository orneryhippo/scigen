# SCIgen Python – Hosting & Running Guide

SCIgen is a context-free grammar engine that generates random computer-science
research papers, talks, and figures.  This document covers every way to run the
Python port: directly on your machine, inside Docker, and as a background TCP
daemon.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Quick Start (CLI)](#2-quick-start-cli)
3. [Generating a Full Paper](#3-generating-a-full-paper)
4. [Running the TCP Daemon (scigend)](#4-running-the-tcp-daemon-scigend)
5. [Docker](#5-docker)
6. [Command Reference](#6-command-reference)
7. [Optional System Dependencies](#7-optional-system-dependencies)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Prerequisites

### Python

Python **3.11 or newer** is required.  No third-party packages are needed for
the core library – everything in `scigen.py`, `scigen_cli.py`, and `scigend.py`
uses only the Python standard library.

```bash
python3 --version   # must be 3.11+
```

If you need to manage multiple Python versions, [pyenv](https://github.com/pyenv/pyenv)
is a convenient option:

```bash
pyenv install 3.11.9
pyenv local 3.11.9
```

### Cloning the repository

```bash
git clone https://github.com/orneryhippo/scigen.git
cd scigen
```

All commands in this guide assume your working directory is the project root
(`scigen/`).

---

## 2. Quick Start (CLI)

`scigen_cli.py` is the simplest entry point.  It reads a grammar rules file,
expands the `START` rule, and prints the result to stdout.

### Generate raw grammar output

```bash
python scigen_cli.py --filename scirules.in
```

### Disable pretty-printing

By default the output is pretty-printed (title-cased headings, sentence-cased
body text, spacing fixes).  Pass `--pretty 0` to get the raw expansion:

```bash
python scigen_cli.py --filename scirules.in --pretty 0
```

### Choose a different start rule

```bash
python scigen_cli.py --filename scirules.in --start ABSTRACT
```

### Pre-seed rule values

Any extra `NAME=VALUE` arguments are injected as rule overrides before
expansion begins:

```bash
python scigen_cli.py --filename scirules.in \
    "AUTHOR_NAME=Jane Smith" "SYSNAME=TurboCache"
```

### Read rules from stdin

Omit `--filename` to read the rules file from stdin:

```bash
cat scirules.in | python scigen_cli.py --start ABSTRACT
```

### Debug output

`--debug N` increases verbosity.  Level 5 prints each rule expansion to stderr:

```bash
python scigen_cli.py --filename scirules.in --debug 5 2>debug.log
```

---

## 3. Generating a Full Paper

`make_latex.py` generates a complete IEEE-style LaTeX paper (or talk slides),
compiles it with LaTeX/BibTeX/dvips, and optionally saves the result.

> **Note:** Running the full pipeline requires the system tools listed in
> [§ 7 Optional System Dependencies](#7-optional-system-dependencies).
> If you only want the raw `.tex` source, use `--savedir` (no LaTeX needed).

### Save the raw LaTeX source without compiling

```bash
python make_latex.py --savedir ./my_paper
```

This writes `*.tex`, `*.bib`, figure files, and a `seed.txt` into `./my_paper/`
without invoking `latex`, `bibtex`, or `dvips`.

### Generate a paper and save the PostScript

```bash
python make_latex.py --author "Ada Lovelace" --file paper.ps
```

### Generate a paper with multiple authors

```bash
python make_latex.py \
    --author "Ada Lovelace" \
    --author "Alan Turing" \
    --file paper.ps
```

### Set a fixed title and system name

```bash
python make_latex.py \
    --author "Grace Hopper" \
    --title "Towards Reliable Heuristics" \
    --sysname "COBOLT" \
    --file paper.ps
```

### Reproduce a previous run with a seed

Every run prints `seed=<N> author=...` to stdout.  Pass that seed back to
reproduce the exact same paper:

```bash
python make_latex.py --seed 3141592653 --author "Alan Turing" --file paper.ps
```

### Generate a talk instead of a paper

```bash
python make_latex.py --talk --author "Grace Hopper" --file talk.pdf
```

### Bundle everything into a tar archive

```bash
python make_latex.py --author "Ada Lovelace" --tar bundle.tgz
```

### Use the running scigend daemon for system-name resolution

```bash
python make_latex.py --remote --author "Alan Turing" --file paper.ps
```

---

## 4. Running the TCP Daemon (scigend)

`scigend.py` is a lightweight TCP server that listens on **port 4724** and
returns a randomly generated system name for each connection.  Other tools
(e.g., `make_latex.py --remote`) can query it instead of generating names
locally.

### Start the daemon in the foreground

```bash
python scigend.py
```

Expected startup output:

```
about to use port 4724
Initialized . . .
```

The process blocks until you press **Ctrl-C**.

### Start the daemon in the background (Linux/macOS)

```bash
nohup python scigend.py > scigend.log 2>&1 &
echo "scigend PID: $!"
```

To stop it later:

```bash
kill $(cat scigend.pid 2>/dev/null) 2>/dev/null || pkill -f scigend.py
```

### Test the daemon manually

```bash
echo "SYSTEM_NAME" | nc localhost 4724
```

Expected output: a randomly generated name such as `FALCON` or `{\em Zebra}`.

### Protocol

| Direction | Message |
|-----------|---------|
| Client → Server | Any single line of text (conventionally `SYSTEM_NAME\n`) |
| Server → Client | A generated system name followed by `\n`, then the connection closes |

---

## 5. Docker

A `Dockerfile` is provided that bundles Python 3.11 and all optional system
tools (LaTeX, Graphviz, Gnuplot, Inkscape, ImageMagick).

### Build the image

```bash
docker build -t scigen .
```

### Run the CLI (one-shot, prints to stdout)

```bash
docker run --rm scigen
```

The default `CMD` runs `scigen_cli.py` with `scirules.in`.

### Generate a paper and save it locally

```bash
docker run --rm \
    -v "$(pwd)/output:/out" \
    scigen \
    python make_latex.py \
        --author "Ada Lovelace" \
        --savedir /out/my_paper
```

### Run the daemon inside Docker

```bash
docker run -d \
    --name scigend \
    -p 4724:4724 \
    scigen \
    python scigend.py
```

Verify it is running:

```bash
docker logs scigend
echo "SYSTEM_NAME" | nc localhost 4724
```

Stop and remove:

```bash
docker stop scigend && docker rm scigend
```

### Docker Compose (optional)

Create a `docker-compose.yml` in the project root if you want to manage the
daemon alongside other services:

```yaml
services:
  scigend:
    build: .
    command: python scigend.py
    ports:
      - "4724:4724"
    restart: unless-stopped
```

```bash
docker compose up -d
docker compose logs -f scigend
docker compose down
```

---

## 6. Command Reference

### scigen_cli.py

```
python scigen_cli.py [OPTIONS] [NAME=VALUE ...]

Options:
  --filename FILE    Rules file to read (default: stdin)
  --start RULE       Starting rule name (default: START)
  --pretty 0|1       Enable/disable pretty-printing (default: 1)
  --debug LEVEL      Verbosity: 0=silent, 5=rule expansions (default: 0)
```

### make_latex.py

```
python make_latex.py [OPTIONS]

Options:
  --author NAME      Paper author (repeatable)
  --seed SEED        Integer PRNG seed for reproducibility
  --file FILE        Save PostScript/PDF output to FILE
  --tar FILE         Bundle all generated files into FILE.tgz
  --savedir DIR      Save raw LaTeX/BibTeX/figure files to DIR (no LaTeX run)
  --remote           Query scigend daemon for system names
  --talk             Generate a talk instead of a paper
  --title TITLE      Override the generated paper/talk title
  --sysname NAME     Override the generated system name
  --help             Show help message
```

### make_diagram.py

```
python make_diagram.py --sysname NAME [--seed SEED] [--file FILE]

Options:
  --sysname NAME     System name to embed in the diagram (required)
  --seed SEED        Integer PRNG seed
  --file FILE        Output EPS file path (displays with gv if omitted)
  --help             Show help message
```

Requires `neato` (Graphviz), `ps2epsi`, and optionally `gv`.

### make_graph.py

```
python make_graph.py [--seed SEED] [--file FILE] [--color]

Options:
  --seed SEED        Integer PRNG seed
  --file FILE        Output EPS file path (displays with gv if omitted)
  --color            Generate a colour PostScript graph
  --help             Show help message
```

Requires `gnuplot` and optionally `gv`.

### make_talk_figure.py

```
python make_talk_figure.py [--seed SEED] [--file FILE]
                           [--sysname NAME] [--type TYPE]

Options:
  --seed SEED        Integer PRNG seed
  --file FILE        Output EPS file path
  --sysname NAME     System name used inside the figure
  --type TYPE        Figure type: network (default) | anything
  --help             Show help message
```

Requires `inkscape` and `convert` (ImageMagick).

### scigend.py

```
python scigend.py

Starts the TCP daemon on port 4724 (no CLI flags).
Stop with Ctrl-C or SIGTERM.
```

---

## 7. Optional System Dependencies

The core Python library (`scigen.py`) and the CLI (`scigen_cli.py`) have **no
system dependencies**.  The following tools are only needed for the full
paper-generation and figure-rendering pipelines.

| Tool | Package (Debian/Ubuntu) | Used by |
|------|------------------------|---------|
| `latex`, `bibtex`, `dvips` | `texlive-latex-base texlive-latex-extra texlive-bibtex-extra` | `make_latex.py` |
| `ps2pdf` | `ghostscript` | `make_latex.py --talk` |
| `gnuplot` | `gnuplot` | `make_graph.py` |
| `neato`, `dot`, etc. | `graphviz` | `make_diagram.py` |
| `inkscape` | `inkscape` | `make_talk_figure.py` |
| `convert` | `imagemagick` | `make_talk_figure.py` |
| `gv` | `gv` | Interactive preview (all figure scripts) |
| `nc` / `netcat` | `netcat-openbsd` | Manual daemon testing |

### Install on Debian / Ubuntu

```bash
sudo apt-get update && sudo apt-get install -y \
    texlive-latex-base \
    texlive-latex-extra \
    texlive-bibtex-extra \
    bibtex2html \
    dvipng \
    ghostscript \
    gnuplot \
    graphviz \
    inkscape \
    imagemagick \
    gv \
    netcat-openbsd
```

### Install on macOS (Homebrew)

```bash
brew install gnuplot graphviz imagemagick netcat
brew install --cask inkscape mactex
```

---

## 8. Troubleshooting

### `ModuleNotFoundError: No module named 'scigen'`

All scripts must be run from the **project root directory** so that `scigen.py`
is on the Python path:

```bash
cd /path/to/scigen
python scigen_cli.py --filename scirules.in
```

Alternatively, set `PYTHONPATH`:

```bash
PYTHONPATH=/path/to/scigen python /path/to/scigen/scigen_cli.py --filename scirules.in
```

### `cannot open input file: scirules.in`

The rules files (`scirules.in`, `system_names.in`, etc.) must be present in the
working directory when you run the scripts.  Always `cd` into the project root
first.

### `Couldn't run LaTeX` / `Couldn't run dvips`

Ensure the LaTeX toolchain is installed (see § 7) and available on `PATH`.
Use `--savedir` to skip compilation entirely and inspect the generated `.tex`
file directly:

```bash
python make_latex.py --author "Test" --savedir /tmp/sci_debug
ls /tmp/sci_debug/
```

### Port 4724 already in use

```bash
# Find what is using the port
lsof -i :4724
# or
ss -tlnp | grep 4724

# Kill the existing process
kill <PID>
```

### Docker build fails on system package installation

Ensure your Docker daemon has internet access and that the base image
(`python:3.11-slim`) is up to date:

```bash
docker pull python:3.11-slim
docker build --no-cache -t scigen .
```

### `socket didn't work` warning from `make_latex.py --remote`

The scigend daemon must be **running and reachable** on `localhost:4724` before
you invoke `--remote`.  Start it first:

```bash
python scigend.py &
python make_latex.py --remote --author "Alan Turing" --file paper.ps
```
