"""Core scientific calculation logic and safe expression evaluation."""

from __future__ import annotations

import ast
import operator
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, MutableMapping, Union

Number = Union[int, float]
FunctionMap = Mapping[str, Callable[..., Number]]
ConstantMap = Mapping[str, Number]


class CalculationError(Exception):
    """Base exception for calculator errors."""


class ExpressionSyntaxError(CalculationError):
    """Raised when an expression cannot be parsed."""


class UnsafeExpressionError(CalculationError):
    """Raised when an expression contains unsupported or unsafe constructs."""


class UnknownNameError(CalculationError):
    """Raised when an expression references an unknown variable or constant."""


class MathEvaluationError(CalculationError):
    """Raised when a math operation fails during evaluation."""


def _load_functions_registry() -> Dict[str, Callable[..., Number]]:
    """
    Load supported functions from `scicalc.functions`.

    Supports a few common registry names to reduce coupling.
    """
    from . import functions as fn_module

    candidate_names = (
        "FUNCTIONS",
        "SUPPORTED_FUNCTIONS",
        "SCIENTIFIC_FUNCTIONS",
        "DEFAULT_FUNCTIONS",
    )
    for name in candidate_names:
        value = getattr(fn_module, name, None)
        if isinstance(value, Mapping):
            loaded: Dict[str, Callable[..., Number]] = {}
            for key, func in value.items():
                if isinstance(key, str) and callable(func):
                    loaded[key] = func
            if loaded:
                return loaded

    # Optional helper-style API in functions module.
    get_functions = getattr(fn_module, "get_functions", None)
    if callable(get_functions):
        value = get_functions()
        if isinstance(value, Mapping):
            loaded = {}
            for key, func in value.items():
                if isinstance(key, str) and callable(func):
                    loaded[key] = func
            if loaded:
                return loaded

    raise RuntimeError(
        "Could not locate function registry in scicalc.functions. "
        "Expected a mapping such as FUNCTIONS or SUPPORTED_FUNCTIONS."
    )


def _load_constants_registry() -> Dict[str, Number]:
    """
    Load supported constants from `scicalc.functions`.

    Supports a few common registry names to reduce coupling.
    """
    from . import functions as fn_module

    candidate_names = (
        "CONSTANTS",
        "SUPPORTED_CONSTANTS",
        "SCIENTIFIC_CONSTANTS",
        "DEFAULT_CONSTANTS",
    )
    for name in candidate_names:
        value = getattr(fn_module, name, None)
        if isinstance(value, Mapping):
            loaded: Dict[str, Number] = {}
            for key, const in value.items():
                if isinstance(key, str) and isinstance(const, (int, float)) and not isinstance(
                    const, bool
                ):
                    loaded[key] = const
            if loaded:
                return loaded

    # Optional helper-style API in functions module.
    get_constants = getattr(fn_module, "get_constants", None)
    if callable(get_constants):
        value = get_constants()
        if isinstance(value, Mapping):
            loaded = {}
            for key, const in value.items():
                if isinstance(key, str) and isinstance(const, (int, float)) and not isinstance(
                    const, bool
                ):
                    loaded[key] = const
            if loaded:
                return loaded

    # Constants can be optional if users only need numeric literals and functions.
    return {}


_ALLOWED_BINARY_OPERATORS: Mapping[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_ALLOWED_UNARY_OPERATORS: Mapping[type[ast.unaryop], Callable[[Any], Any]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


@dataclass(slots=True)
class ScientificCalculator:
    """
    Safe AST-based evaluator for scientific expressions.

    Notes:
    - Supports numeric literals, arithmetic operators, unary +/-,
      parenthesized expressions, function calls, constants, and optional variables.
    - Disallows attribute access, imports, comprehensions, indexing,
      assignments, and all statement-level Python features.
    """

    functions: FunctionMap
    constants: ConstantMap
    max_expression_length: int = 2_000
    max_ast_nodes: int = 750

    def evaluate(self, expression: str, variables: Mapping[str, Number] | None = None) -> Number:
        """
        Evaluate a mathematical expression safely.

        Args:
            expression: The input expression (e.g., "sin(pi/2) + 2^3").
            variables: Optional external numeric variables.

        Returns:
            Numeric result as int or float.

        Raises:
            ExpressionSyntaxError: Invalid syntax.
            UnsafeExpressionError: Unsupported/unsafe constructs.
            UnknownNameError: Name not found.
            MathEvaluationError: Numeric/domain errors.
        """
        normalized = self._normalize_expression(expression)
        tree = self._parse_expression(normalized)
        self._validate_ast(tree)

        context = self._build_context(variables)
        try:
            result = self._eval_node(tree.body, context)
        except CalculationError:
            raise
        except ZeroDivisionError as exc:
            raise MathEvaluationError("Division by zero.") from exc
        except OverflowError as exc:
            raise MathEvaluationError("Numeric overflow during evaluation.") from exc
        except ValueError as exc:
            raise MathEvaluationError(str(exc)) from exc
        except TypeError as exc:
            raise MathEvaluationError(f"Invalid argument type: {exc}") from exc

        if isinstance(result, bool) or not isinstance(result, (int, float)):
            raise MathEvaluationError("Expression did not resolve to a real numeric value.")

        return result

    def _normalize_expression(self, expression: str) -> str:
        if not isinstance(expression, str):
            raise ExpressionSyntaxError("Expression must be a string.")
        expr = expression.strip()
        if not expr:
            raise ExpressionSyntaxError("Expression cannot be empty.")
        if len(expr) > self.max_expression_length:
            raise UnsafeExpressionError(
                f"Expression exceeds maximum length ({self.max_expression_length} chars)."
            )
        # User-friendly: support caret as exponent operator.
        return expr.replace("^", "**")

    def _parse_expression(self, expression: str) -> ast.Expression:
        try:
            parsed = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            detail = exc.msg
            if exc.offset is not None:
                detail = f"{detail} at column {exc.offset}"
            raise ExpressionSyntaxError(f"Invalid expression syntax: {detail}.") from exc
        if not isinstance(parsed, ast.Expression):
            raise ExpressionSyntaxError("Expression parsing failed.")
        return parsed

    def _validate_ast(self, tree: ast.Expression) -> None:
        node_count = 0
        for node in ast.walk(tree):
            node_count += 1
            if node_count > self.max_ast_nodes:
                raise UnsafeExpressionError(
                    f"Expression is too complex (>{self.max_ast_nodes} AST nodes)."
                )

            if isinstance(
                node,
                (
                    ast.Expression,
                    ast.BinOp,
                    ast.UnaryOp,
                    ast.Call,
                    ast.Name,
                    ast.Load,
                    ast.Constant,
                ),
            ):
                continue

            if isinstance(node, ast.operator):
                if type(node) not in _ALLOWED_BINARY_OPERATORS:
                    raise UnsafeExpressionError(f"Operator '{type(node).__name__}' is not allowed.")
                continue

            if isinstance(node, ast.unaryop):
                if type(node) not in _ALLOWED_UNARY_OPERATORS:
                    raise UnsafeExpressionError(
                        f"Unary operator '{type(node).__name__}' is not allowed."
                    )
                continue

            raise UnsafeExpressionError(
                f"Expression contains unsupported syntax: {type(node).__name__}."
            )

    def _build_context(self, variables: Mapping[str, Number] | None) -> MutableMapping[str, Number]:
        context: MutableMapping[str, Number] = {}
        context.update(self.constants)

        if variables:
            for name, value in variables.items():
                if not isinstance(name, str) or not name:
                    raise UnknownNameError("Variable names must be non-empty strings.")
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise MathEvaluationError(
                        f"Variable '{name}' must be numeric (int or float), got {type(value).__name__}."
                    )
                context[name] = value
        return context

    def _eval_node(self, node: ast.AST, context: Mapping[str, Number]) -> Number:
        if isinstance(node, ast.Constant):
            value = node.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise UnsafeExpressionError(
                    "Only integer and float literals are allowed in expressions."
                )
            return value

        if isinstance(node, ast.Name):
            name = node.id
            if name in context:
                return context[name]
            if name in self.functions:
                raise UnknownNameError(f"Function '{name}' must be called with parentheses.")
            raise UnknownNameError(f"Unknown name: '{name}'.")

        if isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            op_fn = _ALLOWED_UNARY_OPERATORS.get(op_type)
            if op_fn is None:
                raise UnsafeExpressionError(f"Unary operator '{op_type.__name__}' is not allowed.")
            operand = self._eval_node(node.operand, context)
            return op_fn(operand)

        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            op_fn = _ALLOWED_BINARY_OPERATORS.get(op_type)
            if op_fn is None:
                raise UnsafeExpressionError(f"Operator '{op_type.__name__}' is not allowed.")
            left = self._eval_node(node.left, context)
            right = self._eval_node(node.right, context)
            return op_fn(left, right)

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise UnsafeExpressionError("Only direct function calls are allowed.")
            func_name = node.func.id
            func = self.functions.get(func_name)
            if func is None:
                raise UnknownNameError(f"Unknown function: '{func_name}'.")
            if node.keywords:
                raise UnsafeExpressionError("Keyword arguments are not supported.")
            args = [self._eval_node(arg, context) for arg in node.args]
            try:
                result = func(*args)
            except ZeroDivisionError:
                raise
            except OverflowError:
                raise
            except ValueError:
                raise
            except TypeError as exc:
                raise MathEvaluationError(
                    f"Invalid arguments for function '{func_name}': {exc}"
                ) from exc
            if isinstance(result, bool) or not isinstance(result, (int, float)):
                raise MathEvaluationError(
                    f"Function '{func_name}' returned non-numeric value of type {type(result).__name__}."
                )
            return result

        raise UnsafeExpressionError(f"Unsupported expression node: {type(node).__name__}.")


def _create_default_calculator() -> ScientificCalculator:
    functions = _load_functions_registry()
    constants = _load_constants_registry()
    return ScientificCalculator(functions=functions, constants=constants)


_DEFAULT_CALCULATOR = _create_default_calculator()


def evaluate_expression(expression: str, variables: Mapping[str, Number] | None = None) -> Number:
    """
    Evaluate a scientific expression using the default calculator engine.

    Args:
        expression: Expression string to evaluate.
        variables: Optional variable mapping.

    Returns:
        Numeric result.
    """
    return _DEFAULT_CALCULATOR.evaluate(expression, variables=variables)


__all__ = [
    "CalculationError",
    "ExpressionSyntaxError",
    "UnsafeExpressionError",
    "UnknownNameError",
    "MathEvaluationError",
    "ScientificCalculator",
    "evaluate_expression",
]