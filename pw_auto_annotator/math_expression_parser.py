#!/usr/bin/env python3
"""Parse MathInk's deliberately small, renderer-safe expression notation.

Supported input notation: sqrt{...}, sqrt_open, frac{...}{...}, ^, _, parentheses,
ASCII variables/digits, and + - =. It produces the renderer's semantic tree.
This parser is intentionally not a general LaTeX parser.
"""
from __future__ import annotations
import re
from typing import Any

_TOKEN = re.compile(r"sqrt_open|\\sqrt|\\frac|sqrt|frac|[A-Za-z]|[0-9]+|[=+\-−*/(){}_^]")


class MathExpressionError(ValueError):
    pass


def _row(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    if not nodes:
        raise MathExpressionError("Empty mathematical expression")
    return nodes[0] if len(nodes) == 1 else {"type": "row", "children": nodes}


class _Parser:
    def __init__(self, expression: str):
        self.original = expression
        # Backward-compatible normalization for a model's deliberate
        # whitespace-only radical placeholder: sqrt{ } -> sqrt_open.
        # Truly empty braces sqrt{} remain invalid, as do empty fractions.
        token_input = re.sub(r"(?:\\sqrt|sqrt)\{\s+\}", "sqrt_open", expression)
        self.tokens: list[str] = []
        pos = 0
        while pos < len(token_input):
            if token_input[pos].isspace():
                pos += 1
                continue
            match = _TOKEN.match(token_input, pos)
            if not match:
                raise MathExpressionError(
                    f"Unsupported character {expression[pos]!r} in expression {expression!r}"
                )
            self.tokens.append(match.group(0))
            pos = match.end()
        self.index = 0

    def peek(self) -> str | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise MathExpressionError("Unexpected end of expression")
        self.index += 1
        return token

    def expect(self, expected: str) -> None:
        actual = self.take()
        if actual != expected:
            raise MathExpressionError(f"Expected {expected!r}, got {actual!r}")

    def parse(self) -> dict[str, Any]:
        result = self.parse_sequence(stop=set())
        if self.peek() is not None:
            raise MathExpressionError(f"Unexpected token {self.peek()!r}")
        return result

    def parse_sequence(self, stop: set[str]) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        while self.peek() is not None and self.peek() not in stop:
            token = self.peek()
            if token in {"^", "_", "}", ")"}:
                raise MathExpressionError(f"Unexpected token {token!r}")
            if token in {"=", "+", "-", "−", "*", "/"}:
                op = self.take()
                nodes.append({"type": "operator", "value": "-" if op == "−" else op})
                continue
            nodes.append(self.parse_postfix_atom())
        if not nodes:
            if stop == {"}"}:
                raise MathExpressionError(
                    f"Empty brace group in expression {self.original!r}; "
                    "do not use empty constructs such as sqrt{} or frac{}{}."
                )
            if stop == {")"}:
                raise MathExpressionError(
                    f"Empty parenthesized group in expression {self.original!r}; "
                    "do not use empty parentheses ()."
                )
            raise MathExpressionError(f"Empty mathematical expression {self.original!r}")
        return _row(nodes)

    def parse_group(self) -> dict[str, Any]:
        self.expect("{")
        value = self.parse_sequence(stop={"}"})
        self.expect("}")
        return value

    def parse_primary(self) -> dict[str, Any]:
        token = self.take()
        if token == "sqrt_open":
            return {"type": "radical_open"}
        if token in {"sqrt", r"\sqrt"}:
            if self.peek() == "{":
                # A teacher may first draw the radical hook before writing its
                # radicand. Represent that deliberate intermediate state as a
                # dedicated node; empty groups remain invalid everywhere else.
                self.expect("{")
                if self.peek() == "}":
                    raise MathExpressionError(
                        f"Empty brace group in expression {self.original!r}; "
                        "use sqrt_open (or whitespace form sqrt{ }) for an intentional open radical."
                    )
                self.index -= 1  # let parse_group consume the opening brace
                radicand = self.parse_group()
            else:
                radicand = self.parse_postfix_atom()
            return {"type": "radical", "radicand": radicand}
        if token in {"frac", r"\frac"}:
            numerator = self.parse_group()
            denominator = self.parse_group()
            return {"type": "fraction", "numerator": numerator, "denominator": denominator}
        if token == "(":
            body = self.parse_sequence(stop={")"})
            self.expect(")")
            return {"type": "fence", "open": "(", "body": body, "close": ")"}
        if token == "{":
            self.index -= 1
            return self.parse_group()
        if re.fullmatch(r"[A-Za-z]|[0-9]+", token):
            return {"type": "symbol", "value": token}
        raise MathExpressionError(f"Unsupported primary token {token!r}")

    def parse_postfix_atom(self) -> dict[str, Any]:
        node = self.parse_primary()
        while self.peek() in {"^", "_"}:
            operator = self.take()
            if self.peek() == "{":
                script = self.parse_group()
            else:
                script = self.parse_primary()
            node = {
                "type": "superscript" if operator == "^" else "subscript",
                "base": node,
                "script": script,
            }
        return node


def parse_math_expression(expression: str) -> dict[str, Any]:
    """Convert compact math notation to a semantic MathInk node tree."""
    if not isinstance(expression, str) or not expression.strip():
        raise MathExpressionError("Math expression must be a non-empty string")
    return _Parser(expression).parse()
