#!/bin/bash
set -euo pipefail
cd /opt/app
python3 -m unittest discover -s tests -v

# Keep the traced runtime importable without bundling the whole standard library.
python3 .sandstorm/prepare-python-runtime.py
