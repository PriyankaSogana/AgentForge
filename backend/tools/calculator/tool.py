"""
Calculator Tool.

Provides safe mathematical execution.
"""


import ast
import math
import operator

from core.base.base_tool import BaseTool

from core.base.base_types import ExecutionContext
from core.tools.tool_result import ToolResult


MAX_EXPRESSION_LENGTH = 200

MAX_EXPONENT = 100

MAX_INT_BITS = 4096


class CalculatorTool(BaseTool):


    @property
    def name(self):

        return "calculator"



    @property
    def description(self):

        return (
            "A calculator execution tool. "
            "Use this tool for arithmetic operations, "
            "percentage calculations, mathematical expressions, "
            "addition, subtraction, multiplication, and division."
        )



    @property
    def capabilities(self):

        return [

            "arithmetic execution",

            "percentage calculation",

            "expression evaluation",

            "mathematical operations"

        ]



    @property
    def input_schema(self):

        return {

            "expression":
            "Expression such as 800*0.25"

        }



    async def execute(
        self,
        context: ExecutionContext,
        **kwargs
    ):

        expression = kwargs.get(
            "expression"
        )


        if not expression:

            return ToolResult(

                success=False,

                tool_name=self.name,

                error="Expression missing"

            )


        try:

            value = self.safe_calculate(
                expression
            )


            return ToolResult(

                success=True,

                tool_name=self.name,

                input={

                    "expression":
                        expression

                },

                output={

                    "value":
                        value

                }

            )


        except Exception as error:


            return ToolResult(

                success=False,

                tool_name=self.name,

                input={

                    "expression":
                        expression

                },

                error=str(error)

            )



    def safe_calculate(
        self,
        expression
    ):

        """
        Safely evaluate mathematical expressions.

        Only plain int/float literals and arithmetic operators are
        accepted. Exponents and integer sizes are bounded so a
        single expression cannot hang or exhaust the server.
        """

        expression = str(expression).strip()

        if len(expression) > MAX_EXPRESSION_LENGTH:

            raise ValueError(
                "Expression too long"
            )

        binary_operations = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow
        }

        unary_operations = {
            ast.UAdd: operator.pos,
            ast.USub: operator.neg
        }

        def checked(value):

            if isinstance(value, complex):

                raise ValueError(
                    "Complex results are not supported"
                )

            if (
                isinstance(value, int)
                and value.bit_length() > MAX_INT_BITS
            ):

                raise ValueError(
                    "Result too large"
                )

            if (
                isinstance(value, float)
                and not math.isfinite(value)
            ):

                raise ValueError(
                    "Result out of range"
                )

            return value

        def evaluate(node):

            if isinstance(node, ast.Constant):

                value = node.value

                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                ):

                    raise ValueError(
                        "Only numbers are allowed"
                    )

                return checked(value)

            if isinstance(node, ast.UnaryOp):

                operation = unary_operations.get(
                    type(node.op)
                )

                if not operation:

                    raise ValueError(
                        "Unsupported operation"
                    )

                return checked(
                    operation(
                        evaluate(node.operand)
                    )
                )

            if isinstance(node, ast.BinOp):

                operation = binary_operations.get(
                    type(node.op)
                )

                if not operation:

                    raise ValueError(
                        "Unsupported operation"
                    )

                left = evaluate(node.left)

                right = evaluate(node.right)

                if (
                    isinstance(node.op, ast.Pow)
                    and abs(right) > MAX_EXPONENT
                ):

                    raise ValueError(
                        "Exponent too large"
                    )

                return checked(
                    operation(left, right)
                )

            raise ValueError(
                "Invalid expression"
            )

        tree = ast.parse(
            expression,
            mode="eval"
        )

        return evaluate(
            tree.body
        )

    @property
    def category(self):

        return "math"


    async def health_check(
        self
    ):

        return {

            "healthy": True,

            "message":
                "Calculator ready"

        }

