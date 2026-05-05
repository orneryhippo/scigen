# SCIgen User Guide

SCIgen is a context-free grammar engine that generates random, plausible-looking computer science research papers, talks, and figures. This guide covers installation, configuration, and use of every tool in the Python version of the application.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Requirements](#2-requirements)
3. [Installation](#3-installation)
4. [Project Structure](#4-project-structure)
5. [Quick Start](#5-quick-start)
6. [Tools Reference](#6-tools-reference)
   - 6.1 [scigen_cli.py — Grammar Expander](#61-scigen_clipy--grammar-expander)
   - 6.2 [make_latex.py — Paper & Talk Generator](#62-make_latexpy--paper--talk-generator)
   - 6.3 [make_graph.py — Graph Generator](#63-make_graphpy--graph-generator)
   - 6.4 [make_diagram.py — Architecture Diagram Generator](#64-make_diagrampy--architecture-diagram-generator)
   - 6.5 [make_talk_figure.py — Talk Figure Generator](#65-make_talk_figurepy--talk-figure-generator)
   - 6.6 [scigend.py — System-Name Daemon](#66-scigendpy--system-name-daemon)
7. [Rules Files](#7-rules-files)
8. [Writing Custom Rules](#8-writing-custom-rules)
9. [Using SCIgen as a Python Library](#9-using-scigen-as-a-python-library)
10. [Docker Deployment](#10-docker-deployment)
11. [Reproducibility & Seeds](#11-reproducibility--seeds)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Overview

SCIgen works by expanding a **context-free grammar** defined in plain-text rules files (`.in` files). Each rule maps a token name to one or more possible expansions, chosen randomly at runtime. The grammar engine recursively replaces tokens until no more tokens remain, producing human-readable text, LaTeX source, Graphviz diagrams, or gnuplot scripts.

### What each tool does

| Tool | What it produces |
|---|---|
| `scigen_cli.py` | Raw grammar expansion — any start rule, any rules file |
| `make_latex.py` | A complete LaTeX paper (`.ps`) or conference talk (`.pdf`) |
| `make_graph.py` | An EPS gnuplot graph (scatter, curve, CDF, or bar chart) |
| `make_diagram.py` | An EPS Graphviz architecture diagram |
| `make_talk_figure.py` | An EPS talk figure converted from SVG (network or freeform) |
| `scigend.py` | A TCP daemon that serves system names to remote callers |

---

## 2. Requirements

### Python
- **Python 3.9 or later** (no third-party packages required — pure stdlib)

### System tools (only needed for specific tools)

| Tool needed | Used by | Install (Debian/Ubuntu) |
|---|---|---|
| `latex`, `bibtex`, `dvips` | `make_latex.py` | `apt install texlive-latex-base texlive-latex-extra` |
| `ps2pdf` | `make_latex.py --talk` | included with `ghostscript` |
| `gnuplot` | `make_graph.py` | `apt install gnuplot` |
| `neato` / `dot` | `make_diagram.py` | `apt install graphviz` |
| `ps2epsi` | `make_diagram.py` | included with `ghostscript` |
| `inkscape` | `make_talk_figure.py` | `apt install inkscape` |
| `convert` (ImageMagick) | `make_talk_figure.py` | `apt install imagemagick` |
| `gv` (GhostView) | interactive preview | `apt install gv` |

> **Note:** `scigen_cli.py` and the library (`scigen.py`) work with **zero** system dependencies.

---

## 3. Installation

### Option A — Run directly

```bash
git clone https://github.com/orneryhippo/scigen.git
cd scigen
python3 scigen_cli.py --filename scirules.in --start SCI_TITLE
```

### Option B — Docker

```bash
docker build -t scigen .
docker run --rm scigen
```

The default Docker command runs the CLI against `scirules.in`. See [Section 10](#10-docker-deployment) for customising this.

---

## 4. Project Structure

```
scigen/
│
│  ── Python source ──────────────────────────────────────────────────
├── scigen.py              Core library (grammar engine + pretty-printer)
├── scigen_cli.py          CLI entry point (grammar expander)
├── make_latex.py          Full paper / talk generator
├── make_graph.py          gnuplot graph generator
├── make_diagram.py        Graphviz architecture diagram generator
├── make_talk_figure.py    SVG → EPS talk figure generator
├── scigend.py             TCP daemon for remote system-name serving
│
│  ── Grammar / data files ────────────────────────────────────────────
├── scirules.in            Main grammar for papers
├── talkrules.in           Grammar for conference talks
├── system_names.in        Grammar for invented system names
├── functions.in           Math functions used in graphs
├── graphviz.in            Grammar for architecture diagrams
├── svg_figures.in         Grammar for SVG network/talk figures
│
│  ── LaTeX class files ────────────────────────────────────────────────
├── IEEEtran.cls           IEEE conference LaTeX class
├── IEEE.bst               IEEE BibTeX style
│
│  ── Infrastructure ──────────────────────────────────────────────────
├── Dockerfile
└── USER_GUIDE.md          This file
```

---

## 5. Quick Start

All commands must be run from the **project root** directory (where the `.in` files live).

### Generate a paper title
```bash
python3 scigen_cli.py --filename scirules.in --start SCI_TITLE --pretty 0
```
Example output:
```
decoupling Byzantine fault tolerance from RAID in sensor networks
```

### Generate five system names
```bash
for i in $(seq 5); do
  python3 scigen_cli.py --filename system_names.in --start SYSTEM_NAME --pretty 0
done
```

### Generate a full paper (PostScript)
```bash
python3 make_latex.py --author "Alice Smith" --author "Bob Jones" --file paper.ps
```

### Generate a conference talk (PDF)
```bash
python3 make_latex.py --talk --author "Alice Smith" --file talk.pdf
```

### Generate a graph figure
```bash
python3 make_graph.py --file figure1.eps
```

### Reproduce a previous result using a seed
```bash
python3 make_latex.py --seed 123456789 --author "Alice Smith" --file paper.ps
```

---

## 6. Tools Reference

### 6.1 `scigen_cli.py` — Grammar Expander

The low-level CLI. It reads a rules file, optionally pre-seeds rule values, then expands from a named start rule and prints the result.

```
python3 scigen_cli.py [OPTIONS] [NAME=VALUE ...]
```

#### Options

| Flag | Default | Description |
|---|---|---|
| `--filename FILE` | stdin | Rules file to read. If omitted, reads from standard input. |
| `--start RULE` | `START` | The grammar rule name to begin expansion from. |
| `--pretty 0\|1` | `1` | Apply pretty-printing (title case, sentence case, a/an fixes). Set to `0` for raw output. |
| `--debug LEVEL` | `0` | Verbosity. `5` = print each rule expansion to stderr. `11` = also print rule weights. |

#### Positional arguments — rule overrides

Any extra arguments of the form `NAME=VALUE` are injected as rule alternatives **before** the rules file is parsed, letting you pin specific tokens.

```bash
# Force the system name to "Veldt"
python3 scigen_cli.py --filename scirules.in --start SCI_TITLE SYSNAME=Veldt
```

#### Useful start rules in `scirules.in`

| Rule | What it generates |
|---|---|
| `SCI_TITLE` | A paper title |
| `SCIPAPER_LATEX` | A complete LaTeX paper (very long) |
| `GNUPLOT` | A gnuplot script descriptor |
| `BIBTEX_ENTRY` | A single BibTeX reference entry |
| `SCI_ABSTRACT` | An abstract paragraph |

#### Examples

```bash
# Generate from stdin
echo "START hello world" | python3 scigen_cli.py --start START

# Raw title, no pretty-printing
python3 scigen_cli.py --filename scirules.in --start SCI_TITLE --pretty 0

# Debug mode: see each rule being expanded
python3 scigen_cli.py --filename scirules.in --start SCI_TITLE --debug 5 2>&1 | head -30
```

---

### 6.2 `make_latex.py` — Paper & Talk Generator

The main paper-generation tool. It orchestrates grammar expansion, figure generation, BibTeX compilation, and the full LaTeX build pipeline.

```
python3 make_latex.py [OPTIONS]
```

#### Options

| Flag | Description |
|---|---|
| `--author "Name"` | Add an author. Repeat the flag for multiple authors. |
| `--seed N` | Integer seed for the PRNG. If omitted, a random seed is chosen and printed at the end so the run can be reproduced. |
| `--file FILE` | Save the output to FILE. For papers this is a `.ps` PostScript file; for talks (with `--talk`) it is a `.pdf` file. If omitted, the result is opened with `gv` (papers) or `acroread` (talks). |
| `--tar FILE` | Package all generated source files (`.tex`, figures, `.bib`, seed) into FILE as a `.tar.gz` archive. |
| `--savedir DIR` | Save all source files into DIR as loose files without running LaTeX. Useful for inspecting the raw `.tex` or building it manually. |
| `--remote` | Contact the `scigend.py` daemon (localhost:4724) for system-name generation instead of generating locally. |
| `--talk` | Generate a conference talk instead of a paper. Uses `talkrules.in` and produces a landscape PDF. |
| `--title "Title"` | Pin the paper/talk title. If omitted, a title is randomly generated. |
| `--sysname "Name"` | Pin the invented system name (e.g. `Veldt`). If omitted, one is randomly generated from `system_names.in`. |

#### Output files

When run normally (no `--savedir` or `--tar`), `make_latex.py` compiles everything in a temporary directory under `/tmp/scitmp.<pid>/`, then copies the final output to the path specified by `--file`. Temporary files are cleaned up automatically.

When the run ends, the **seed string** is printed to stdout:
```
seed=2947103821 author=Alice Smith author=Bob Jones
```
Save this to reproduce the same paper later with `--seed`.

#### Examples

```bash
# Minimal: one author, save PostScript
python3 make_latex.py --author "Alice Smith" --file paper.ps

# Two authors, fixed title, fixed system name
python3 make_latex.py \
  --author "Alice Smith" \
  --author "Bob Jones" \
  --title "On the Synthesis of Semaphores" \
  --sysname "Veldt" \
  --file paper.ps

# Generate a talk PDF
python3 make_latex.py --talk --author "Alice Smith" --file talk.pdf

# Save raw sources for manual inspection (does not run LaTeX)
python3 make_latex.py --author "Alice Smith" --savedir ./my_paper_sources

# Reproduce a previous run
python3 make_latex.py --seed 2947103821 --author "Alice Smith" --file paper_repro.ps

# Package everything into a tar archive
python3 make_latex.py --author "Alice Smith" --tar paper_bundle.tar.gz
```

---

### 6.3 `make_graph.py` — Graph Generator

Generates a random EPS graph figure using gnuplot. Graph types (scatter, curve, CDF, bar chart), axis labels, and data functions are all grammar-driven.

```
python3 make_graph.py [OPTIONS]
```

#### Options

| Flag | Description |
|---|---|
| `--seed N` | PRNG seed. |
| `--file FILE` | Save the EPS to FILE. If omitted, opens the result with `gv`. |
| `--color` | Render the graph in colour (useful for talk figures). |

#### How it works

1. Expands the `GNUPLOT` rule from `scirules.in` to determine graph type, number of curves, axis labels, and styling.
2. Expands the `EXPR` rule from `functions.in` for each curve to get a mathematical function in terms of `xxx` (the x-variable).
3. Generates data points by evaluating each function, adding a small amount of random noise.
4. Writes a gnuplot script and runs `gnuplot` to produce the EPS.

#### Graph types produced

| Type | Description |
|---|---|
| `scatter` | 100–1100 random data points |
| `curve` | 10–110 points with optional error bars |
| `cdf` | Cumulative distribution function, normalised to [0, 1] |
| `bargraph` | Bar chart with 10–30 bars |

#### Examples

```bash
# Generate a graph, display interactively
python3 make_graph.py

# Save to file
python3 make_graph.py --file fig1.eps

# Colour graph (for talks)
python3 make_graph.py --color --file fig1_color.eps

# Reproduce
python3 make_graph.py --seed 42 --file fig1.eps
```

---

### 6.4 `make_diagram.py` — Architecture Diagram Generator

Generates a random EPS system architecture diagram using Graphviz (`neato` or `dot`).

```
python3 make_diagram.py --sysname "Name" [OPTIONS]
```

#### Options

| Flag | Description |
|---|---|
| `--sysname NAME` | **(Required)** The name of the invented system to label the diagram with. |
| `--seed N` | PRNG seed. |
| `--file FILE` | Save the EPS to FILE. If omitted, opens with `gv`. |

#### How it works

1. Reads `graphviz.in` to determine graph type (directed / undirected), node count, node labels, edge count, node shapes, and layout program.
2. Generates a Graphviz DOT source file.
3. Runs the selected layout program (`neato` for undirected, `dot` for directed) to produce a PostScript file, then converts it to EPS with `ps2epsi`.
4. On Linux, fixes the bounding box (a known `ps2epsi` quirk).

#### Examples

```bash
python3 make_diagram.py --sysname "Veldt" --file arch.eps
python3 make_diagram.py --sysname "KILLER" --seed 999 --file arch.eps
```

---

### 6.5 `make_talk_figure.py` — Talk Figure Generator

Generates an EPS figure for a conference talk slide by first producing an SVG file (from `svg_figures.in`) and converting it via Inkscape and ImageMagick.

```
python3 make_talk_figure.py [OPTIONS]
```

#### Options

| Flag | Description |
|---|---|
| `--type TYPE` | Figure type. One of `network` (default) or `anything`. |
| `--seed N` | PRNG seed. |
| `--file FILE` | Save the EPS to FILE. If omitted, opens with `gv`. |
| `--sysname NAME` | Optional system name for labelling. |

#### Figure types

| Type | Description |
|---|---|
| `network` | A network topology diagram with computers, links, and partners |
| `anything` | A generic freeform diagram |

#### How it works

1. Loads `svg_figures.in`.
2. For `network` figures: randomly determines node count, edge count, and partner count, then expands the grammar to produce an SVG string.
3. Post-processes the SVG to replace `OLDPOINT` placeholders with actual coordinates of already-placed objects (used for drawing connecting lines).
4. Runs `inkscape` to convert SVG → PNG, then `convert` (ImageMagick) to produce EPS.

#### Examples

```bash
python3 make_talk_figure.py --file network_fig.eps
python3 make_talk_figure.py --type anything --file misc_fig.eps
python3 make_talk_figure.py --type network --seed 777 --file net.eps
```

---

### 6.6 `scigend.py` — System-Name Daemon

A long-running TCP server that generates system names on demand. Useful when you want to centralise name generation across multiple parallel paper-generation processes.

```
python3 scigend.py
```

No command-line arguments. The daemon listens on **port 4724**.

#### Protocol

The protocol is minimal:
1. Client connects to `localhost:4724`.
2. Client sends **any single line** (e.g. `SYSTEM_NAME\n`).
3. Server responds with a generated system name followed by `\n`.
4. Server closes the connection.

#### Using the daemon with make_latex.py

```bash
# Terminal 1: start the daemon
python3 scigend.py

# Terminal 2: generate a paper using the daemon for name resolution
python3 make_latex.py --remote --author "Alice Smith" --file paper.ps
```

#### Testing the daemon manually

```bash
echo "SYSTEM_NAME" | nc localhost 4724
```

#### Running as a background service

```bash
# Simple background process
nohup python3 scigend.py > scigend.log 2>&1 &
echo "Daemon PID: $!"
```

---

## 7. Rules Files

| File | Used by | Contents |
|---|---|---|
| `scirules.in` | `make_latex.py`, `make_graph.py`, `scigen_cli.py` | The main paper grammar: titles, abstracts, sections, figures, BibTeX entries, gnuplot descriptors |
| `talkrules.in` | `make_latex.py --talk` | Conference talk / slide grammar |
| `system_names.in` | `make_latex.py`, `scigend.py` | Invented system name vocabulary |
| `functions.in` | `make_graph.py` | Mathematical expressions for graph data curves |
| `graphviz.in` | `make_diagram.py` | Node/edge labels, graph types, shapes |
| `svg_figures.in` | `make_talk_figure.py` | SVG network diagram components |

---

## 8. Writing Custom Rules

Rules files are plain text. The syntax is simple.

### Single-line rule

```
RULE_NAME  expansion text here
```

The first whitespace-separated token is the rule name. Everything after it (on the same line) is the expansion.

### Multi-line rule

```
RULE_NAME {
Line one of the expansion.
Line two of the expansion.
}
```

The opening `{` must be the only token after the rule name. The closing `}` must be on its own line.

### Multiple alternatives

List the same rule name multiple times. The grammar engine picks one uniformly at random:

```
GREETING  Hello
GREETING  Hi
GREETING  Hey there
```

### Weighted alternatives

Append `+N` to the rule name to make it N times more likely to be chosen:

```
GREETING     Hello
GREETING+3   Hi
```
`Hi` will be chosen 75% of the time, `Hello` 25% of the time.

### Non-duplicate rule

Append `!` to force the rule to never produce the same expansion twice in a single generation run:

```
AUTHOR_NAME!
AUTHOR_NAME  Alice Smith
AUTHOR_NAME  Bob Jones
AUTHOR_NAME  Carol White
```

### Include directive

```
extra_rules.in.include  extra_rules.in
```

Causes `extra_rules.in` to be read and merged in. Each file is included at most once per run.

### Embedding tokens in expansions

Any token that matches a known rule name anywhere in an expansion string is automatically expanded recursively:

```
SYS_DESC    SYSNAME is a ADJECTIVE system
ADJECTIVE   distributed
ADJECTIVE   fault-tolerant
ADJECTIVE   scalable
```

### Counter and random-reference suffixes

| Suffix | Meaning |
|---|---|
| `RULE+` | Generates sequential integers: 0, 1, 2, … each time it is expanded |
| `RULE#` | Picks a random integer from the range already generated by `RULE+` |

These are used internally for figure and citation numbering.

### Comments and blank lines

Lines starting with `#` are comments and are ignored. Blank lines are also ignored.

---

## 9. Using SCIgen as a Python Library

`scigen.py` is a standalone module with no dependencies. Import it directly in your own Python code.

```python
import scigen

# ── Step 1: load a rules file ─────────────────────────────────────────────────
rules = {}
with open("scirules.in") as fh:
    scigen.read_rules(fh, rules, debug=0)

# ── Step 2: optionally pre-seed rules ─────────────────────────────────────────
rules["SYSNAME"] = ["Veldt"]
rules["AUTHOR_NAME"] = ["Alice Smith"]

# ── Step 3: compile the regex (required once after all rules are loaded) ───────
compiled_re = scigen.compute_re(rules)

# ── Step 4: generate text ──────────────────────────────────────────────────────
title = scigen.generate(rules, "SCI_TITLE", compiled_re, debug=0, pretty=True)
print(title)

# Generate raw (no pretty-printing)
raw = scigen.generate(rules, "SCI_TITLE", compiled_re, pretty=False)
print(raw)
```

### API summary

| Function | Description |
|---|---|
| `read_rules(fh, rules, debug=0)` | Parse a rules file into the `rules` dict. |
| `compute_re(rules)` → `re.Pattern` | Build the compiled regex used for token matching. Call this once after all rules are loaded, and again any time you add new rules. |
| `generate(rules, start, compiled_re, debug=0, pretty=True)` → `str` | Expand from `start` and return the result string. |
| `expand(rules, start, compiled_re, debug=0)` → `str` | Like `generate` but without pretty-printing. |
| `pretty_print(s)` → `str` | Apply title-casing, sentence-casing, and spacing fixes to a string. |
| `get_system_name_remote(host='localhost')` → `str` | Ask the `scigend.py` daemon for a system name. |
| `SCIGEND_PORT` | Integer constant: `4724`. |

### Controlling randomness

```python
import random
import scigen

# Reproducible output
random.seed(42)

rules = {}
with open("system_names.in") as fh:
    scigen.read_rules(fh, rules)
cre = scigen.compute_re(rules)

name = scigen.generate(rules, "SYSTEM_NAME", cre, pretty=False)
print(name)
```

### Generating multiple independent documents

Each call to `generate` mutates the `rules` dict (counters, duplicate-prevention lists). To generate fully independent documents, either:

- **Re-seed** `random` between calls, or
- **Deep-copy** the rules dict before each generation:

```python
import copy, random, scigen

base_rules = {}
with open("scirules.in") as fh:
    scigen.read_rules(fh, base_rules)

for seed in [1, 2, 3]:
    rules = copy.deepcopy(base_rules)
    rules["SYSNAME"] = ["Veldt"]
    cre = scigen.compute_re(rules)
    random.seed(seed)
    title = scigen.generate(rules, "SCI_TITLE", cre, pretty=False)
    print(f"seed={seed}: {title.strip()}")
```

---

## 10. Docker Deployment

The `Dockerfile` uses `python:3.11-slim` and installs all system-level tools needed for the full LaTeX/graph/diagram pipeline.

### Build

```bash
docker build -t scigen .
```

### Run the CLI (default)

```bash
# Generate a paper title from scirules.in
docker run --rm scigen
```

### Override the command

```bash
# Generate a system name
docker run --rm scigen python scigen_cli.py \
  --filename system_names.in --start SYSTEM_NAME --pretty 0

# Generate raw LaTeX source and write it to the host
docker run --rm -v "$PWD/output:/out" scigen \
  python make_latex.py --author "Alice Smith" --savedir /out/paper
```

### Run the daemon

```bash
docker run -d -p 4724:4724 --name scigend scigen python scigend.py
echo "SYSTEM_NAME" | nc localhost 4724
```

### Exposed port

| Port | Service |
|---|---|
| `4724` | `scigend.py` daemon |

---

## 11. Reproducibility & Seeds

Every random-output tool accepts `--seed N` where N is a 32-bit unsigned integer. When no seed is given, a random seed is chosen and **printed at the end of the run** so you can record it.

```
seed=2947103821 author=Alice Smith author=Bob Jones
```

To reproduce:

```bash
python3 make_latex.py \
  --seed 2947103821 \
  --author "Alice Smith" \
  --author "Bob Jones" \
  --file paper_reproduced.ps
```

> **Note:** Results are only guaranteed to be identical if you use the **same Python version** on the **same platform**, because `random.choice` behaviour may vary across implementations.

---

## 12. Troubleshooting

### `ModuleNotFoundError: No module named 'scigen'`
Run all scripts from the **project root** directory where `scigen.py` lives, or add that directory to `PYTHONPATH`:
```bash
PYTHONPATH=/path/to/scigen python3 make_latex.py ...
```

### `FileNotFoundError: scirules.in` (or any `.in` file)
All tools expect the `.in` files to be in the **current working directory**. Always `cd` into the project root before running.

### `Couldn't run LaTeX` / `latex: command not found`
Install a LaTeX distribution:
```bash
sudo apt install texlive-latex-base texlive-latex-extra bibtex2html
```

### `gnuplot: command not found`
```bash
sudo apt install gnuplot
```

### `neato: command not found` (diagrams fall back to gnuplot graphs)
```bash
sudo apt install graphviz
```

### `inkscape: command not found` / `convert: command not found`
```bash
sudo apt install inkscape imagemagick
```

### Daemon connection refused
Make sure `scigend.py` is running **before** calling `make_latex.py --remote`:
```bash
python3 scigend.py &
sleep 1
python3 make_latex.py --remote --author "Alice" --file paper.ps
```

### Generated paper looks garbled / missing sections
This is expected — SCIgen intentionally produces nonsensical content. If LaTeX itself fails, check the log files in `/tmp/scitmp.<pid>/` (they persist if the run crashes before cleanup).

### `RecursionError: maximum recursion depth exceeded`
Some pathological rule combinations can cause deep recursion. Increase Python's stack limit:
```bash
python3 -c "import sys; sys.setrecursionlimit(5000)" && python3 make_latex.py ...
```
Or add to the top of the script:
```python
import sys; sys.setrecursionlimit(5000)
```

### Reproducibility: output differs despite same seed
Ensure you are using the **same Python version**. The `random` module's output is consistent within a major.minor version but may differ between e.g. Python 3.9 and 3.11.
