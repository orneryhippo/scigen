# Python 3.11 slim base – no Perl required
FROM python:3.11-slim

# Install system tools needed by the optional LaTeX/graphviz/gnuplot pipeline
RUN apt-get update && apt-get install -y --no-install-recommends \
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
    && rm -rf /var/lib/apt/lists/*

# Set the working directory inside the container
WORKDIR /usr/src/app

# Copy application files
COPY . .

# No third-party Python packages are required for the core library;
# add a requirements.txt if you introduce any.
# RUN pip install --no-cache-dir -r requirements.txt

# Expose the scigend daemon port
EXPOSE 4724

# Default command: run the CLI on stdin with the standard rules file
CMD ["python", "scigen_cli.py", "--filename", "scirules.in"]
