"""
scigen.py - Core SCIgen library (Python port of scigen.pm)

Context-free grammar expander for generating computer science research papers.

Original Perl version:
  $Id: scigen.pm,v ... strib Exp $

This file is part of SCIgen.
SCIgen is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation; either version 2 of the License, or (at your
option) any later version.
"""

import re
import random
import socket

# ── daemon settings ────────────────────────────────────────────────────────────
SCIGEND_PORT = 4724


# ── name helpers ───────────────────────────────────────────────────────────────

def dup_name(name: str) -> str:
    """Return the 'already-used' sentinel key for a rule."""
    return name + "!!!"


def file_name(name: str) -> str:
    """Return the 'file-already-included' sentinel key for a filename."""
    return name + ".file"


# ── rule I/O ───────────────────────────────────────────────────────────────────

def read_rules(fh, rules: dict, debug: int = 0) -> None:
    """
    Parse a SCIgen rules file and populate *rules*.

    Parameters
    ----------
    fh     : file-like object opened for reading
    rules  : dict that will be populated with lists of rule alternatives
    debug  : verbosity level (0 = silent)
    """
    lines = iter(fh)
    for line in lines:
        # Skip comment lines and blank lines
        if re.match(r'^#', line):
            continue
        if not re.search(r'\S', line):
            continue

        words = line.split()
        if not words:
            continue
        name = words[0]
        rule = ""

        # ── non-duplicate rule: "RULENAME!" ────────────────────────────────
        m = re.match(r'^([^\+]*)\!$', name)
        if m:
            name = m.group(1)
            rules.setdefault(dup_name(name), []).append("")
            continue

        # ── include directive: "something.include <filename>" ───────────────
        if name.endswith('.include'):
            inc_file = words[1] if len(words) > 1 else ""
            if rules.get(file_name(inc_file)) is not None:
                if debug > 0:
                    print(f"Skipping duplicate included file {inc_file}")
                continue
            rules[file_name(inc_file)] = 1
            if debug > 0:
                print(f"Opening included file {inc_file}")
            try:
                with open(inc_file, 'r') as inc_fh:
                    read_rules(inc_fh, rules, debug)
            except OSError as e:
                raise RuntimeError(f"Couldn't open included file {inc_file}") from e
            continue  # .include is not itself a rule

        # ── multi-line rule: "RULENAME {" … "}" ────────────────────────────
        if len(words) == 2 and words[1] == '{':
            end_found = False
            rule_lines = []
            for inner in lines:
                if re.match(r'^}[\r\n]+$', inner) or inner.rstrip('\r\n') == '}':
                    end_found = True
                    break
                rule_lines.append(inner)
            if not end_found:
                raise RuntimeError(f"{name}: EOF found before close rule")
            rule = "".join(rule_lines)
        else:
            # single-line rule: everything after the first token
            m2 = re.match(r'^\S+\s+(.*)', line)
            rule = m2.group(1).rstrip('\r\n') if m2 else ""

        # ── optional weight suffix: "RULENAME+N" ───────────────────────────
        weight = 1
        mw = re.match(r'^([^\+]*)\+(\d+)$', name)
        if mw:
            name = mw.group(1)
            weight = int(mw.group(2))
            if debug > 10:
                import sys
                print(f"weighting rule by {weight}: {name} -> {rule}", file=sys.stderr)

        for _ in range(weight):
            rules.setdefault(name, []).append(rule)


def compute_re(rules: dict) -> re.Pattern:
    """
    Build (and return) a compiled regex that matches the longest rule key
    found anywhere in a string.

    The returned pattern has two capturing groups:
      group 1 – text *before* the matched key
      group 2 – the matched key itself
    """
    # Sort longest-first so greedier matches win
    keys = sorted(rules.keys(), key=len, reverse=True)
    escaped = [re.escape(k) for k in keys]
    pattern = r'^(.*?)(' + '|'.join(escaped) + r')'
    return re.compile(pattern, re.DOTALL)


# ── generation ─────────────────────────────────────────────────────────────────

def pick_rand(choices: list):
    """Return a uniformly random element from *choices*."""
    return random.choice(choices)


def pop_first_rule(input_str: str, compiled_re: re.Pattern):
    """
    Find the first rule token in *input_str*.

    Returns (preamble, rule_key, remainder) if a token is found,
    or (None, None, input_str) if no token was found.
    """
    m = compiled_re.match(input_str)
    if m:
        preamble = m.group(1)
        rule_key = m.group(2)
        remainder = input_str[m.end():]
        return preamble, rule_key, remainder
    return None, None, input_str


def expand(rules: dict, start: str, compiled_re: re.Pattern, debug: int = 0) -> str:
    """
    Recursively expand the grammar starting from *start*.

    Special suffixes:
      ``+``  – generate a sequential integer (counter)
      ``#``  – pick a random integer from the already-generated range
    """
    # ── counter rule: "RULE+" ───────────────────────────────────────────────
    m_plus = re.match(r'^(.*)\+$', start)
    if m_plus:
        rule = m_plus.group(1)
        i = rules.get(rule)
        if not isinstance(i, int):
            i = 0
            rules[rule] = 1
        else:
            rules[rule] = i + 1
        return str(i)

    # ── random-pick rule: "RULE#" ────────────────────────────────────────────
    m_hash = re.match(r'^(.*)\#$', start)
    if m_hash:
        rule = m_hash.group(1)
        i = rules.get(rule)
        if not isinstance(i, int) or i == 0:
            return "0"
        return str(random.randint(0, i - 1))

    full_token = ""
    repeat = True
    count = 0

    while repeat:
        choices = rules.get(start)
        if not choices:
            # Unknown rule – return the token name verbatim (graceful fallback)
            return start

        input_str = pick_rand(choices)
        count += 1
        if debug >= 5:
            import sys
            print(f"{start} -> {input_str}", file=sys.stderr)

        components = []
        repeat = False

        while True:
            preamble, rule_key, input_str = pop_first_rule(input_str, compiled_re)
            if rule_key is None:
                break
            ex = expand(rules, rule_key, compiled_re, debug)
            if preamble:
                components.append(preamble)
            if ex:
                components.append(ex)

        if input_str:
            components.append(input_str)

        full_token = "".join(components)

        # ── duplicate-prevention ────────────────────────────────────────────
        dup_key = dup_name(start)
        if dup_key in rules:
            dups = rules[dup_key]
            if full_token in dups:
                repeat = True
            if not repeat:
                rules[dup_key].append(full_token)
            elif count > 50:
                repeat = False

    return full_token


def generate(rules: dict, start: str, compiled_re: re.Pattern,
             debug: int = 0, pretty: bool = True) -> str:
    """
    Top-level generation entry point.

    Expands *start* and optionally pretty-prints the result.
    """
    s = expand(rules, start, compiled_re, debug)
    if pretty:
        s = pretty_print(s)
    return s


# ── pretty-printing ─────────────────────────────────────────────────────────────

def _title_case(text: str) -> str:
    """
    Approximate Perl Autoformat 'highlight' (title-case) behaviour.

    Small words (articles, conjunctions, short prepositions) are kept
    lowercase unless they are the first or last word.
    """
    SMALL = {
        'a', 'an', 'the',
        'and', 'but', 'or', 'nor', 'for', 'so', 'yet',
        'as', 'at', 'by', 'in', 'of', 'on', 'to', 'up',
        'via', 'per',
    }
    words = text.split()
    result = []
    for i, word in enumerate(words):
        # Preserve words that already contain capitals (acronyms, etc.)
        if any(c.isupper() for c in word):
            result.append(word)
        elif i == 0 or i == len(words) - 1 or word.lower() not in SMALL:
            result.append(word.capitalize())
        else:
            result.append(word.lower())
    return ' '.join(result)


def _sentence_case(text: str) -> str:
    """
    Approximate Perl Autoformat 'sentence' case: capitalise the first letter
    of each sentence while leaving the rest unchanged.
    """
    # Very simple: capitalise first alphabetic character
    result = []
    capitalise_next = True
    for ch in text:
        if capitalise_next and ch.isalpha():
            result.append(ch.upper())
            capitalise_next = False
        else:
            result.append(ch)
        if ch in '.!?':
            capitalise_next = True
    return ''.join(result)


def pretty_print(s: str) -> str:
    """
    Python port of scigen.pm::pretty_print.

    Applies spacing fixes, a/an correction, title-casing for headings,
    and sentence-casing for body text.
    """
    news_lines = []

    for line in s.split('\n'):
        newline = ""

        # Fix spacing before punctuation
        line = re.sub(r'(\s+)([.,?;:])', r'\2', line)
        # Fix "a [aeiou...]" → "an [aeiou...]"
        line = re.sub(r'\b(a)\s+([aeiou])', lambda m: m.group(1) + 'n ' + m.group(2),
                      line, flags=re.IGNORECASE)

        # \section*{...} or \section{...}
        m = re.match(r'^(\\section(\*?)\{)(.*)\}(.*)$', line)
        if m:
            newline = m.group(1) + _title_case(m.group(3)) + '}' + m.group(4)

        # \subsection{...} or \slideheading{...}
        elif re.match(r'^\\(?:subsection|slideheading)\{', line):
            m2 = re.match(r'^(\\(?:subsection|slideheading)\{)(.*)\}(.*)$', line)
            if m2:
                newline = m2.group(1) + _title_case(m2.group(2)) + '}' + m2.group(3)
            else:
                newline = line

        # \title{...}
        elif re.match(r'^\\title\{', line):
            m3 = re.match(r'^(\\title\{)(.*)\}(.*)$', line)
            if m3:
                newline = m3.group(1) + _title_case(m3.group(2)) + '}' + m3.group(3)
            else:
                newline = line

        # BibTeX field:  label = {value},
        elif re.match(r'^.*= \{.*\},$', line):
            m4 = re.match(r'^(.*= \{)(.*)\}(,)$', line)
            if m4:
                label_part = m4.group(1)
                curr = m4.group(2)
                # Wrap words containing capital letters in braces
                curr = re.sub(r'\b([^\s]*[A-Z]+[^\s:]*)\b', r'{\1}', curr)
                newline = label_part + _title_case(curr) + '},'
            else:
                newline = line

        # Plain body text (non-empty, not starting with \)
        elif re.search(r'\S', line):
            if re.match(r'^\\', line):
                newline = line
            else:
                newline = _sentence_case(line)
        else:
            newline = line

        # Fix \Em → \em (Perl artefact)
        newline = newline.replace('\\Em', '\\em')

        if not newline.endswith('\n'):
            newline += '\n'
        news_lines.append(newline)

    return ''.join(news_lines)


# ── remote system-name helper (used by make-latex / scigend) ───────────────────

def get_system_name_remote(host: str = 'localhost') -> str:
    """Ask a running scigend daemon for a system name."""
    try:
        with socket.create_connection((host, SCIGEND_PORT), timeout=5) as sock:
            sock.sendall(b'SYSTEM_NAME\n')
            data = b''
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
            return data.decode().strip()
    except OSError as e:
        import sys
        print(f"socket didn't work: {e}", file=sys.stderr)
        return ""
