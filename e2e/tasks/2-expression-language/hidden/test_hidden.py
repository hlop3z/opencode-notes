import unittest

from expr import ExprError, evaluate


class Values(unittest.TestCase):
    def check(self, source, want, env=None):
        got = evaluate(source, env)
        self.assertEqual((type(got), got), (type(want), want), source)

    def test_precedence(self):
        for source, want in [
            ("1 + 2 * 3", 7), ("(1 + 2) * 3", 9), ("10 - 4 - 3", 3), ("2 ** 3 ** 2", 512),
            ("-2 ** 2", -4), ("2 ** -1", 0.5), ("--3", 3), ("6 / 2", 3.0), ("-7 % 3", 2),
            ("1 + 1 == 2 && 2 < 3", True), ("true || false && false", True),
            ("!true == false", True), ("2 * -3", -6), ("1 < 2 == true", True), ("2 ** -2 ** 0", 0.5),
        ]:
            self.check(source, want)

    def test_strings(self):
        self.check(r'"a\"b\\n\n"', 'a"b\\n\n')
        self.check('"a" + "b" == "ab"', True)
        self.check('"a" < "b"', True)

    def test_equality(self):
        self.check("true == 1", False)
        self.check("1 == 1.0", True)
        self.check('"1" != 1', True)
        self.check("false == 0", False)

    def test_ternary_and_short_circuit(self):
        self.check("false ? 1 : true ? 2 : 3", 2)
        self.check("true ? 1 : 1 / 0", 1)
        self.check("false && 1 / 0 == 1", False)
        self.check("true || missing", True)

    def test_lambdas(self):
        self.check("(x => x + 1)(2)", 3)
        self.check("((x, y) => x * y)(3, 4)", 12)
        self.check("(() => 5)()", 5)
        self.check("(x => y => x - y)(10)(3)", 7)
        self.check("(x => x > 0 ? x : -x)(-4)", 4)
        self.check("(f => f(f, 5))((f, n) => n <= 1 ? 1 : n * f(f, n - 1))", 120)
        self.check("(x => (g => ((x) => g(0))(99))(y => x))(1)", 1)

    def test_env(self):
        self.check("max(a, 3)", 7, {"a": 7, "max": max})
        self.check("apply(x => x * 2)", 42, {"apply": lambda f: f(21)})
        self.check("trueish", 1, {"trueish": 1})


class Errors(unittest.TestCase):
    def check(self, source, position, env=None):
        with self.assertRaises(ExprError, msg=source[:60]) as caught:
            evaluate(source, env)
        if position is not None:
            self.assertEqual(caught.exception.position, position, source)

    def test_syntax(self):
        for source, position in [
            ("", 0), ("1 +", 3), ("1 2", 2), ("(1", 2), ("1 + * 2", 4), ("1 $ 2", 2),
            ("f(1,)", 4), ("a ? 1", 5), ("  )", 2),
        ]:
            self.check(source, position, {"f": abs, "a": True})
        self.check('"abc', None)
        self.check(r'"\q"', None)

    def test_types(self):
        for source, position in [
            ("true + 1", 5), ("1 && true", 2), ("!1", 0), ("1 ? 2 : 3", 2), ("-true", 0),
            ('"a" < 1', 4), ("1 / 0", 2), ("5 % 0", 2), ("0 ** -1", 2), ('"a" * 3', 4),
            ("true < false", 5),
        ]:
            self.check(source, position)

    def test_names_and_calls(self):
        env = {"boom": lambda: [][1], "f": lambda a: a}
        self.check("1 + nope", 4)
        self.check("5(1)", 1)
        self.check("boom()", 4, env)
        self.check("f(1, 2)", 1, env)
        self.check("(x => x)(1, 2)", 8)
        self.check("(x => 1 / x)(0)", 8)

    def test_odd_numbers(self):
        self.check("(0 - 8) ** 0.5", None)
        self.check("10.0 ** 1000", 5)

    def test_depth(self):
        self.check("(" * 100000 + "1" + ")" * 100000, None)
        self.check("(f => f(f))(f => f(f))", None)
