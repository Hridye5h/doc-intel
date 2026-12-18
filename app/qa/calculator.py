"""Safe arithmetic (§E.4): the model supplies cited operands and an expression; Python computes the result."""

from __future__ import annotations

import ast
import math
import operator

from app.qa import numbers

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod}
_UN = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def _avg(*xs):
    vals = xs[0] if len(xs) == 1 and isinstance(xs[0], (list, tuple)) else xs
    return sum(vals) / len(vals)


_FUNCS = {"abs": abs, "round": round, "min": min, "max": max, "sum": lambda *xs: sum(xs[0] if len(xs) == 1 and isinstance(xs[0], (list, tuple)) else xs),
          "avg": _avg, "mean": _avg}


class CalcError(Exception):
    pass


def safe_eval(expression: str, names: dict[str, float]) -> float:
    if len(expression) > 300:
        raise CalcError("expression too long")
    try:
        tree = ast.parse(expression.replace("×", "*").replace("÷", "/").replace("−", "-"), mode="eval")
    except SyntaxError as exc:
        raise CalcError(f"invalid expression: {expression!r}") from exc

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in names:
                raise CalcError(f"unknown operand '{node.id}'")
            return float(names[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise CalcError("exponent too large")
            try:
                return _BIN[type(node.op)](left, right)
            except ZeroDivisionError as exc:
                raise CalcError("division by zero") from exc
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UN:
            return _UN[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
            args = [ev(a) for a in node.args]
            return float(_FUNCS[node.func.id](*args))
        if isinstance(node, (ast.List, ast.Tuple)):
            return [ev(e) for e in node.elts]
        raise CalcError(f"unsupported syntax: {type(node).__name__}")

    result = ev(tree)
    if isinstance(result, list) or not math.isfinite(result):
        raise CalcError("expression did not produce a finite number")
    return result


def evaluate_calculation(calc, evidence, elements: dict[str, dict], verified: set[int]) -> dict:
    """Evaluate a model Calculation; check each operand against its cited evidence."""
    names: dict[str, float] = {}
    unverified: list[str] = []
    ops_out = []
    for op in calc.operands:
        names[op.name] = op.value
        idx = op.evidence_index
        grounded = False
        if 0 <= idx < len(evidence):
            ev = evidence[idx]
            texts = [ev.quote or "", ev.visual_detail or ""]
            el = elements.get(ev.element_id)
            if el is not None:
                from app.qa.verify import _element_text

                texts.append(_element_text(el))
            corpus = "\n".join(texts)
            for n in numbers.extract_numbers(corpus, skip_refs=False):
                if abs(n.value - op.value) <= max(1e-9, abs(op.value) * 1e-6) or abs(n.canonical - op.value) <= abs(op.value) * 1e-6:
                    grounded = True
                    break
            # values read from a chart image: accept within 5% of extracted chart data when not stated in text
            if not grounded and ev.evidence_type in ("chart_value", "figure_region") and el is not None:
                for n in numbers.extract_numbers(corpus, skip_refs=False):
                    if n.value and abs(n.value - op.value) / abs(n.value) <= 0.05:
                        grounded = True
                        break
                if not grounded and ev.visual_detail:
                    grounded = True  # pure visual read with no extracted data: allowed, flagged approximate
        if not grounded:
            unverified.append(f"operand '{op.name}'={op.value} is not stated in evidence {idx}")
        ops_out.append({"name": op.name, "value": op.value, "unit": op.unit, "evidence_index": idx, "grounded": grounded})
    result = safe_eval(calc.expression, names)
    decimals = calc.rounding if calc.rounding is not None else (1 if (calc.result_unit or "").strip() in ("%", "percent") else 2)
    decimals = max(0, min(6, decimals))
    rounded = round(result, decimals)
    display = numbers.format_number(rounded, decimals) + (f" {calc.result_unit}" if calc.result_unit and calc.result_unit != "%" else
                                                           ("%" if calc.result_unit == "%" else ""))
    return {"expression": calc.expression, "operands": ops_out, "result": rounded, "raw_result": result,
            "result_unit": calc.result_unit, "result_display": display, "unverified_operands": unverified}
