# Expression language

`evaluate(source, env=None)` returns the value of an expression. `env` maps
names to values. Every failure raises `ExprError(message, position)`, whose
`.position` is the 0-based index of the token that caused it, or
`len(source)` when the input ended too early. No other exception may escape.

Values: integers, floats, strings, booleans, and functions (Python callables in
`env`, or lambdas).

Literals: `12`, `1.5`, `"text"` with escapes `\"`, `\\` and `\n`, `true`, `false`.

Operators, loosest to tightest:

| Operators                     | Notes                                           |
|-------------------------------|-------------------------------------------------|
| `x => body`, `(x, y) => body` | lambda, also `() => body`; the body extends as far as possible |
| `c ? a : b`                   | right associative; only the chosen branch runs  |
| `\|\|`                        | short-circuits                                  |
| `&&`                          | short-circuits                                  |
| `== !=`                       | any types; values of different kinds are not equal |
| `< <= > >=`                   | two numbers or two strings                      |
| `+ -`                         | `+` also joins two strings                      |
| `* / %`                       | `/` always gives a float; `%` as in Python      |
| `-x` `!x`                     | unary                                           |
| `**`                          | right associative; tighter than unary on its left: `-2 ** 2` is `-4`, and `2 ** -1` is `0.5` |
| `f(a, b)`                     | call; can be chained: `f(1)(2)`                 |

- `&&`, `||`, `!` and the `?` condition accept only booleans.
- Booleans are not numbers: `true + 1` is an error and `true == 1` is `false`.
  `1 == 1.0` is `true`.
- Lambdas close over the scope where they are written.
- For operator errors (wrong types, division by zero), the position is the
  operator's. For an unknown name, it is the name's. For a failed call (not a
  function, wrong argument count, or an exception inside an `env` function), it
  is the opening parenthesis's. An `ExprError` raised inside a lambda's body
  keeps its own position.
- Nesting too deep to evaluate, including runaway recursion, is an `ExprError`
  too; any position is fine.
