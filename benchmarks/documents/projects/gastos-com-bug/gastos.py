import csv
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

NUMBER = re.compile(r"-?(\d+|\d{1,3}(\.\d{3})+)(,\d{1,2})?")


def show(value):
    return f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def order(name):
    """The name without accents, and then the name itself."""
    letters = unicodedata.normalize("NFD", name)
    return "".join(c for c in letters if not unicodedata.combining(c)), name


def main():
    path = Path(sys.argv[1])
    month = sys.argv[3] if len(sys.argv) > 2 else ""
    if not path.exists():
        print("erro: arquivo não encontrado", file=sys.stderr)
        return 1
    totals = defaultdict(Decimal)
    ignored = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in list(csv.reader(file))[1:]:
            if len(row) < 2 and not "".join(row).strip():
                continue
            if not row[0].startswith(month):
                continue
            try:
                day, _, category, value = row
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not NUMBER.fullmatch(value):
                    raise ValueError
                date.fromisoformat(day)
            except ValueError:
                ignored += 1
                continue
            name = category.strip().lower() or "sem categoria"
            totals[name] += Decimal(value.replace(".", "").replace(",", "."))
    if not totals:
        print("Nenhum gasto.")
        return 0
    for name, value in sorted(totals.items(), key=lambda item: (-item[1], order(item[0]))):
        print(f"{name}: {show(value)}")
    print(f"total: {show(sum(totals.values()))}")
    if ignored:
        print(f"linhas ignoradas: {ignored}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
