import re
import sys
from fractions import Fraction


class Parser:
    def __init__(self, text):
        self.tokens = re.findall(r"\d+(?:\.\d+)?|\S", text)
        self.by_zero = False

    def peek(self):
        return self.tokens[0] if self.tokens else None

    def parse(self):
        value = self.sum()
        if self.tokens:
            raise ValueError
        if self.by_zero:
            raise ZeroDivisionError
        return value

    def sum(self):
        value = self.product()
        while self.peek() in ("+", "-"):
            sign = 1 if self.tokens.pop(0) == "+" else -1
            value += sign * self.product()
        return value

    def product(self):
        value = self.factor()
        while self.peek() in ("*", "/"):
            if self.tokens.pop(0) == "*":
                value *= self.factor()
            elif divisor := self.factor():
                value /= divisor
            else:
                self.by_zero = True
        return value

    def factor(self):
        token = self.tokens.pop(0) if self.tokens else ""
        if token == "-" and self.peek() != "-":
            return -self.factor()
        if token == "(":
            value = self.sum()
            if not self.tokens or self.tokens.pop(0) != ")":
                raise ValueError
            return value
        if not token[:1].isdecimal():
            raise ValueError
        return Fraction(token)


def show(value):
    text = f"{float(round(value, 6)):.6f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def main():
    if len(sys.argv) != 2:
        print('uso: python calc.py "<conta>"', file=sys.stderr)
        return 2
    try:
        print(show(Parser(sys.argv[1]).parse()))
    except ZeroDivisionError:
        print("erro: divisão por zero", file=sys.stderr)
        return 1
    except ValueError:
        print("erro: conta inválida", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
