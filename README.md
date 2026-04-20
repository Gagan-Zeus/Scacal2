# Scientific Calculator

## Overview

`scicalc` is a lightweight scientific calculator implemented in Python.

It provides:

- Safe expression evaluation (no raw `eval`)
- Common scientific functions (for example: `sin`, `cos`, `tan`, `sqrt`, `log`, `log10`, etc.)
- Useful constants (for example: `pi`, `e`)
- Two CLI modes:
  - **One-shot mode**: pass an expression as an argument
  - **Interactive mode**: run without arguments and evaluate expressions in a REPL-style session

Project layout:

- `src/scicalc/engine.py` – core expression parsing/evaluation
- `src/scicalc/functions.py` – function and constant registry
- `src/scicalc/__main__.py` – CLI entry point

## Setup

From the project root, create a virtual environment and install in editable mode:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

If you prefer not to install the package, you can run it directly with `PYTHONPATH=src` (examples below).

## Run

One-shot calculation (installed CLI):

```bash
scicalc "2 + 2"
scicalc "sin(pi / 2) + log10(1000)"
scicalc "sqrt(49) * cos(0)"
```

One-shot calculation (without installation):

```bash
PYTHONPATH=src python -m scicalc "2 + 2"
```

Interactive mode:

```bash
python -m scicalc
```

## Testing

The following commands are non-interactive and CI-friendly.

Bytecode compilation check:

```bash
python -m compileall src
```

CLI smoke checks:

```bash
PYTHONPATH=src python -m scicalc "2 + 2"
PYTHONPATH=src python -m scicalc "sin(pi / 2)"
PYTHONPATH=src python -m scicalc "sqrt(81) + log10(1000)"
```

Programmatic assertions:

```bash
PYTHONPATH=src python - <<'PY'
from math import isclose
from scicalc.engine import calculate

assert calculate("2 + 2") == 4
assert isclose(calculate("sin(pi / 2)"), 1.0, rel_tol=0.0, abs_tol=1e-12)
assert isclose(calculate("sqrt(81) + log10(1000)"), 12.0, rel_tol=0.0, abs_tol=1e-12)

print("All validations passed.")
PY
```