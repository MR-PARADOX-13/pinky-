import ast
import math
import operator


class Calculator:

    OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
        ast.FloorDiv: operator.floordiv,
    }

    FUNCTIONS = {
        name: getattr(math, name)
        for name in [
            "sqrt",
            "sin",
            "cos",
            "tan",
            "log",
            "log10",
            "exp",
            "fabs",
            "ceil",
            "floor",
            "factorial",
        ]
    }

    def calculate(
        self,
        expression,
    ):

        tree = ast.parse(
            expression,
            mode="eval",
        )

        return self._evaluate(
            tree.body
        )

    def _evaluate(self, node):

        if isinstance(
            node,
            ast.Constant,
        ):

            if isinstance(
                node.value,
                (int, float),
            ):
                return node.value

        if isinstance(
            node,
            ast.BinOp,
        ):

            operation = (
                self.OPERATORS.get(
                    type(node.op)
                )
            )

            if not operation:
                raise ValueError(
                    "Unsupported operator."
                )

            return operation(
                self._evaluate(
                    node.left
                ),
                self._evaluate(
                    node.right
                ),
            )

        if isinstance(
            node,
            ast.UnaryOp,
        ):

            operation = (
                self.OPERATORS.get(
                    type(node.op)
                )
            )

            if not operation:
                raise ValueError(
                    "Unsupported operator."
                )

            return operation(
                self._evaluate(
                    node.operand
                )
            )

        if isinstance(
            node,
            ast.Call,
        ):

            if not isinstance(
                node.func,
                ast.Name,
            ):
                raise ValueError(
                    "Invalid function."
                )

            function = (
                self.FUNCTIONS.get(
                    node.func.id
                )
            )

            if not function:
                raise ValueError(
                    "Function not allowed."
                )

            args = [
                self._evaluate(
                    argument
                )
                for argument
                in node.args
            ]

            return function(
                *args
            )

        raise ValueError(
            "Invalid expression."
        )
