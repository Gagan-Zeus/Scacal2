from __future__ import annotations

import math
from types import MappingProxyType
from typing import Any, Callable, Mapping, TypeAlias

Number: TypeAlias = int | float
CalcFunction: TypeAlias = Callable[..., Number | float]


def _as_integer(value: Number, *, argument_name: str) -> int:
    """Convert a numeric value to an integer with strict validation."""
    if isinstance(value, bool):
        raise TypeError(f"{argument_name} must be an integer, got bool")

    if isinstance(value, int):
        return value

    if isinstance(value, float) and value.is_integer():
        return int(value)

    raise TypeError(f"{argument_name} must be an integer value, got {value!r}")


def _cbrt(value: Number) -> float:
    """Return the real cube root for positive and negative numbers."""
    # math.cbrt is available in newer Python versions.
    if hasattr(math, "cbrt"):
        return math.cbrt(value)  # type: ignore[attr-defined]
    return math.copysign(abs(value) ** (1.0 / 3.0), value)


def _sec(value: Number) -> float:
    cos_value = math.cos(value)
    if math.isclose(cos_value, 0.0, abs_tol=1e-15):
        raise ValueError("sec is undefined for this input (cos(x) is zero)")
    return 1.0 / cos_value


def _csc(value: Number) -> float:
    sin_value = math.sin(value)
    if math.isclose(sin_value, 0.0, abs_tol=1e-15):
        raise ValueError("csc is undefined for this input (sin(x) is zero)")
    return 1.0 / sin_value


def _cot(value: Number) -> float:
    tan_value = math.tan(value)
    if math.isclose(tan_value, 0.0, abs_tol=1e-15):
        raise ValueError("cot is undefined for this input (tan(x) is zero)")
    return 1.0 / tan_value


def _factorial(value: Number) -> int:
    n = _as_integer(value, argument_name="n")
    if n < 0:
        raise ValueError("factorial is undefined for negative values")
    return math.factorial(n)


def _comb(n: Number, k: Number) -> int:
    n_int = _as_integer(n, argument_name="n")
    k_int = _as_integer(k, argument_name="k")
    if n_int < 0 or k_int < 0:
        raise ValueError("comb requires non-negative integer arguments")
    return math.comb(n_int, k_int)


def _perm(n: Number, k: Number | None = None) -> int:
    n_int = _as_integer(n, argument_name="n")
    if n_int < 0:
        raise ValueError("perm requires n to be non-negative")
    if k is None:
        return math.perm(n_int)
    k_int = _as_integer(k, argument_name="k")
    if k_int < 0:
        raise ValueError("perm requires k to be non-negative")
    return math.perm(n_int, k_int)


def _log(value: Number, base: Number = math.e) -> float:
    return math.log(value, base)


def _clamp(value: Number, low: Number, high: Number) -> Number:
    if low > high:
        raise ValueError("low must be less than or equal to high")
    return max(low, min(value, high))


def _sign(value: Number) -> int:
    if value > 0:
        return 1
    if value < 0:
        return -1
    return 0


def _gcd(*values: Number) -> int:
    if not values:
        raise ValueError("gcd requires at least one argument")
    result = 0
    for index, value in enumerate(values):
        result = math.gcd(result, _as_integer(value, argument_name=f"arg{index + 1}"))
    return result


def _lcm(*values: Number) -> int:
    if not values:
        raise ValueError("lcm requires at least one argument")
    result = 1
    for index, value in enumerate(values):
        result = math.lcm(result, _as_integer(value, argument_name=f"arg{index + 1}"))
    return result


_FUNCTIONS: dict[str, CalcFunction] = {
    # Arithmetic helpers
    "abs": abs,
    "round": round,
    "ceil": math.ceil,
    "floor": math.floor,
    "trunc": math.trunc,
    "clamp": _clamp,
    "sign": _sign,
    # Powers and logarithms
    "pow": math.pow,
    "sqrt": math.sqrt,
    "cbrt": _cbrt,
    "exp": math.exp,
    "expm1": math.expm1,
    "log": _log,
    "ln": math.log,
    "log10": math.log10,
    "lg": math.log10,
    "log2": math.log2,
    # Trigonometry
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "sec": _sec,
    "csc": _csc,
    "cot": _cot,
    "degrees": math.degrees,
    "radians": math.radians,
    # Hyperbolic
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "asinh": math.asinh,
    "acosh": math.acosh,
    "atanh": math.atanh,
    # Number theory / combinatorics
    "factorial": _factorial,
    "comb": _comb,
    "perm": _perm,
    "gcd": _gcd,
    "lcm": _lcm,
    # Misc
    "hypot": math.hypot,
    "fmod": math.fmod,
    "remainder": math.remainder,
    "isfinite": math.isfinite,
    "isinf": math.isinf,
    "isnan": math.isnan,
}

_CONSTANTS: dict[str, Number] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "inf": math.inf,
    "nan": math.nan,
    "phi": (1.0 + math.sqrt(5.0)) / 2.0,
}

SCIENTIFIC_FUNCTIONS: Mapping[str, CalcFunction] = MappingProxyType(_FUNCTIONS)
SCIENTIFIC_CONSTANTS: Mapping[str, Number] = MappingProxyType(_CONSTANTS)


def get_function_registry() -> Mapping[str, CalcFunction]:
    """Return the immutable mapping of supported calculator functions."""
    return SCIENTIFIC_FUNCTIONS


def get_constant_registry() -> Mapping[str, Number]:
    """Return the immutable mapping of supported calculator constants."""
    return SCIENTIFIC_CONSTANTS


def get_evaluation_context(extra_symbols: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """
    Build a combined symbol table for expression evaluation.

    Args:
        extra_symbols: Optional additional symbols to merge in. Existing names
            cannot be overridden.

    Returns:
        A new dict with all registered constants and functions.

    Raises:
        ValueError: If extra_symbols attempts to override a built-in symbol.
    """
    context: dict[str, Any] = {}
    context.update(SCIENTIFIC_CONSTANTS)
    context.update(SCIENTIFIC_FUNCTIONS)

    if extra_symbols:
        collisions = sorted(name for name in extra_symbols if name in context)
        if collisions:
            joined = ", ".join(collisions)
            raise ValueError(f"cannot override registered symbols: {joined}")
        context.update(extra_symbols)

    return context


__all__ = [
    "SCIENTIFIC_FUNCTIONS",
    "SCIENTIFIC_CONSTANTS",
    "get_function_registry",
    "get_constant_registry",
    "get_evaluation_context",
]