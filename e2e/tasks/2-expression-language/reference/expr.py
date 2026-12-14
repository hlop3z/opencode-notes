import re


class ExprError(Exception):
    def __init__(self, message, position):
        super().__init__(message)
        self.position = position


TOKEN = re.compile(
    r'(?P<num>\d+(?:\.\d+)?)|(?P<str>"(?:[^"\\]|\\["\\n])*")|(?P<name>[A-Za-z_]\w*)'
    r"|(?P<op>=>|\|\||&&|==|!=|<=|>=|\*\*|[-+*/%<>!?:(),])|(?P<space>\s+)"
)
LEVELS = [("||",), ("&&",), ("==", "!="), ("<", "<=", ">", ">="), ("+", "-"), ("*", "/", "%")]


def tokenize(source):
    tokens, at = [], 0
    while at < len(source):
        match = TOKEN.match(source, at)
        if not match:
            raise ExprError("unexpected character", at)
        if match.lastgroup != "space":
            tokens.append((match.lastgroup, match[0], at))
        at = match.end()
    tokens.append(("end", "", len(source)))
    return tokens


class Parser:
    """Compiles tokens into closures that take a scope and return a value."""

    def __init__(self, source):
        self.tokens = tokenize(source)
        self.at = 0

    def next(self):
        token = self.tokens[self.at]
        self.at += 1
        return token

    def peek(self, *ops):
        kind, text, _ = self.tokens[self.at]
        return kind == "op" and text in ops

    def fail(self):
        _, text, position = self.tokens[self.at]
        raise ExprError(f"unexpected {text!r}" if text else "unexpected end", position)

    def expect(self, op):
        if not self.peek(op):
            self.fail()
        return self.next()[2]

    def params(self):
        """Parameter names if a lambda starts here, else None."""
        i = self.at
        kind, text, _ = self.tokens[i]
        if kind == "name" and text not in ("true", "false"):
            names, i = [text], i + 1
        elif self.peek("("):
            names, i = [], i + 1
            while self.tokens[i][0] == "name":
                names.append(self.tokens[i][1])
                i += 1
                if self.tokens[i][1] != "," or self.tokens[i + 1][0] != "name":
                    break
                i += 1
            if self.tokens[i][1] != ")":
                return None
            i += 1
        else:
            return None
        if self.tokens[i][1] != "=>":
            return None
        self.at = i + 1
        return names

    def expression(self):
        names = self.params()
        if names is not None:
            body = self.expression()
            return lambda scope: Lambda(names, body, scope)
        condition = self.binary(0)
        if not self.peek("?"):
            return condition
        position = self.next()[2]
        yes = self.expression()
        self.expect(":")
        no = self.expression()
        return lambda scope: (yes if boolean(condition(scope), position) else no)(scope)

    def binary(self, level):
        if level == len(LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while self.peek(*LEVELS[level]):
            _, op, position = self.next()
            left = operation(op, position, left, self.binary(level + 1))
        return left

    def unary(self):
        if not self.peek("-", "!"):
            return self.power()
        _, op, position = self.next()
        operand = self.unary()
        if op == "!":
            return lambda scope: not boolean(operand(scope), position)
        return lambda scope: -number(operand(scope), position)

    def power(self):
        base = self.call()
        if not self.peek("**"):
            return base
        position = self.next()[2]
        return operation("**", position, base, self.unary())

    def call(self):
        target = self.atom()
        while self.peek("("):
            position = self.next()[2]
            args = []
            if not self.peek(")"):
                args.append(self.expression())
                while self.peek(","):
                    self.next()
                    args.append(self.expression())
            self.expect(")")
            target = invocation(target, args, position)
        return target

    def atom(self):
        if self.peek("("):
            self.next()
            inner = self.expression()
            self.expect(")")
            return inner
        kind, text, position = self.tokens[self.at]
        if kind not in ("num", "str", "name"):
            self.fail()
        self.next()
        if kind == "name" and text not in ("true", "false"):
            return lambda scope: lookup(scope, text, position)
        if kind == "num":
            value = float(text) if "." in text else int(text)
        elif kind == "str":
            value = re.sub(r"\\(.)", lambda m: "\n" if m[1] == "n" else m[1], text[1:-1])
        else:
            value = text == "true"
        return lambda scope: value


class Lambda:
    def __init__(self, names, body, scope):
        self.names, self.body, self.scope = names, body, scope

    def __call__(self, *args):
        if len(args) != len(self.names):
            raise TypeError("wrong number of arguments")
        return self.body({**self.scope, **dict(zip(self.names, args))})


def lookup(scope, name, position):
    if name not in scope:
        raise ExprError(f"unknown name {name}", position)
    return scope[name]


def invocation(target, args, position):
    def run(scope):
        function = target(scope)
        values = [arg(scope) for arg in args]
        try:
            return function(*values)
        except (ExprError, RecursionError):
            raise
        except Exception as error:
            raise ExprError(f"call failed: {error}", position) from error

    return run


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def number(value, position):
    if not is_number(value):
        raise ExprError("expected a number", position)
    return value


def boolean(value, position):
    if not isinstance(value, bool):
        raise ExprError("expected a boolean", position)
    return value


OPERATIONS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: a / b,
    "%": lambda a, b: a % b,
    "**": lambda a, b: a**b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
}


def operation(op, position, left, right):
    if op == "&&":
        return lambda s: boolean(left(s), position) and boolean(right(s), position)
    if op == "||":
        return lambda s: boolean(left(s), position) or boolean(right(s), position)

    def run(scope):
        a, b = left(scope), right(scope)
        if op in ("==", "!="):
            same = isinstance(a, bool) == isinstance(b, bool) and a == b
            return same == (op == "==")
        numbers = is_number(a) and is_number(b)
        strings = isinstance(a, str) and isinstance(b, str)
        if not numbers and not (strings and op in ("+", "<", "<=", ">", ">=")):
            raise ExprError(f"wrong types for {op}", position)
        try:
            result = OPERATIONS[op](a, b)
        except (ArithmeticError, ValueError, MemoryError) as error:
            raise ExprError(str(error), position) from error
        if isinstance(result, complex):
            raise ExprError("result is not a real number", position)
        return result

    return run


def evaluate(source, env=None):
    try:
        parser = Parser(source)
        program = parser.expression()
        if parser.tokens[parser.at][0] != "end":
            parser.fail()
        return program(dict(env or {}))
    except RecursionError:
        raise ExprError("nested too deeply", 0) from None
