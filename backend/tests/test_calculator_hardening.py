import asyncio
import time

import pytest

from tools.calculator.tool import CalculatorTool

calc = CalculatorTool()


@pytest.mark.parametrize(
    "expression,expected",
    [
        ("800*0.15", 120.0),
        ("-5 + 3", -2),
        ("(2+3)*4", 20),
        ("10 % 3", 1),
        ("7 // 2", 3),
        ("2 ** 10", 1024),
        ("--4", 4),
        ("2**100", 2**100),
    ],
)
def test_valid_expressions(expression, expected):

    assert calc.safe_calculate(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "9**9**9",              # previously hung the process
        "'a'*10**9",            # previously allocated 1 GB
        "'abc'",
        "True + 1",
        "(-8) ** 0.5",          # complex result
        "(2**100)**100",        # huge integer
        "1e308 * 10",           # overflow to inf
        "__import__('os')",
        "abs(-1)",
        "[1,2]",
        "1 +",
        "9" * 300,
    ],
)
def test_dangerous_or_invalid_expressions_are_rejected_fast(expression):

    started = time.monotonic()

    with pytest.raises(Exception):
        calc.safe_calculate(expression)

    assert time.monotonic() - started < 1.0


def test_execute_returns_failure_result_for_division_by_zero():

    result = asyncio.run(calc.execute(None, expression="1/0"))

    assert result.success is False
    assert result.error


def test_execute_accepts_non_string_expression():

    result = asyncio.run(calc.execute(None, expression=42))

    assert result.success is True
    assert result.output == {"value": 42}
