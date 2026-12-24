#!/bin/sh
# Runs in a container WITH network (once). Copies the clone to /work/repo (writable copy), makes a venv in /work/venv and
# installs the brain with its dev extras from PyPI (pytest etc). Nothing from Freefall runs here except setuptools building the package.
set -e
rm -rf /work/repo /work/venv
cp -r /repo /work/repo
cd /work/repo
python3 -m venv /work/venv
/work/venv/bin/pip install --quiet --disable-pip-version-check -e '.[dev,voice]' 2>&1 | tail -5
/work/venv/bin/pip list 2>/dev/null | wc -l
/work/venv/bin/python -c "import freefall,sys; print('freefall', freefall.__file__, sys.version.split()[0])"
