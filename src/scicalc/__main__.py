from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from . import __version__


class CLIError(Exception):
    """Raised when CLI setup fails."""


@dataclass(frozen=True)
class Evaluator:
    """Runtime-resolved evaluator callable."""

    evaluate: Callable[[str], Any]


def _resolve_evaluator() -> Evaluator:
    """
    Resolve an expression evaluator from scicalc.engine.

    Supports common API shapes to keep the CLI decoupled from engine internals.
    """
    try:
        from . import engine
    except Exception as exc:  # pragma: no cover - defensive import guard
        raise CLIError(f"Failed to import calculation engine: {exc}") from exc

    module_level_candidates = ("evaluate_expression", "evaluate", "calculate", "compute")
    for name in module_level_candidates:
        fn = getattr(engine, name, None)
        if callable(fn):
            return Evaluator(evaluate=fn)

    class_candidates = ("ScientificCalculator", "Calculator", "Engine")
    method_candidates = ("evaluate_expression", "evaluate", "calculate", "compute")
    for class_name in class_candidates:
        cls = getattr(engine, class_name, None)
        if cls is None:
            continue
        try:
            instance = cls()
        except Exception:
            continue
        for method_name in method_candidates:
            method = getattr(instance, method_name, None)
            if callable(method):
                return Evaluator(evaluate=method)

    raise CLIError(
        "Could not find an evaluator in scicalc.engine. "
        "Expected a callable like evaluate_expression(expr: str)."
    )


def _load_supported_symbols() -> tuple[list[str], list[str]]:
    """
    Return (function_names, constant_names) from scicalc.functions when available.
    """
    try:
        from . import functions as fn_mod
    except Exception:
        return ([], [])

    function_names: set[str] = set()
    constant_names: set[str] = set()

    for attr_name in ("FUNCTIONS", "FUNCTION_REGISTRY", "SUPPORTED_FUNCTIONS"):
        value = getattr(fn_mod, attr_name, None)
        if isinstance(value, dict):
            function_names.update(str(k) for k in value.keys())

    for attr_name in ("CONSTANTS", "CONSTANT_REGISTRY", "SUPPORTED_CONSTANTS"):
        value = getattr(fn_mod, attr_name, None)
        if isinstance(value, dict):
            constant_names.update(str(k) for k in value.keys())

    return (sorted(function_names), sorted(constant_names))


def _format_result(result: Any) -> str:
    """Format output consistently for terminal display."""
    if isinstance(result, float) and result.is_integer():
        return str(int(result))
    return str(result)


def _evaluate_and_print(expression: str, evaluator: Evaluator) -> int:
    """Evaluate one expression and print result or error."""
    try:
        result = evaluator.evaluate(expression)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    else:
        print(_format_result(result))
        return 0


def _print_repl_help() -> None:
    fn_names, const_names = _load_supported_symbols()

    print("Commands:")
    print("  :help           Show this help")
    print("  :functions      List available scientific functions")
    print("  :constants      List available constants")
    print("  :quit / :exit   Leave interactive mode")
    print("  <expression>    Evaluate expression")
    if fn_names:
        print()
        print(f"Detected functions: {', '.join(fn_names)}")
    if const_names:
        print(f"Detected constants: {', '.join(const_names)}")


def _run_repl(evaluator: Evaluator, quiet: bool = False) -> int:
    """Run interactive prompt loop."""
    if not quiet:
        print(f"scicalc {__version__}")
        print("Interactive mode. Type :help for commands, :quit to exit.")

    while True:
        try:
            line = input("scicalc> ")
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            return 130

        expression = line.strip()
        if not expression:
            continue

        if expression in {":quit", ":exit"}:
            return 0
        if expression == ":help":
            _print_repl_help()
            continue
        if expression == ":functions":
            fn_names, _ = _load_supported_symbols()
            if fn_names:
                print(", ".join(fn_names))
            else:
                print("No function registry data available.")
            continue
        if expression == ":constants":
            _, const_names = _load_supported_symbols()
            if const_names:
                print(", ".join(const_names))
            else:
                print("No constant registry data available.")
            continue

        _evaluate_and_print(expression, evaluator)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scicalc",
        description="Scientific calculator CLI with one-shot and interactive modes.",
    )
    parser.add_argument(
        "expression",
        nargs="*",
        help="Expression to evaluate (omit for interactive mode).",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Force interactive mode even when an expression is provided.",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress interactive startup banner.",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        evaluator = _resolve_evaluator()
    except CLIError as exc:
        print(f"Startup error: {exc}", file=sys.stderr)
        return 1

    expression = " ".join(args.expression).strip()

    if args.interactive or not expression:
        return _run_repl(evaluator=evaluator, quiet=args.quiet)

    return _evaluate_and_print(expression, evaluator)


if __name__ == "__main__":
    raise SystemExit(main())