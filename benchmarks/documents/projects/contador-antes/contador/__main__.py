"""É o comando: cuida de toda a entrada, saída e erros."""

import argparse
import sys
from pathlib import Path

from contador.palavras import contar, mais_repetidas


def inteiro_positivo(valor: str) -> int:
    """Valida o N de --top.

    Se for menor que 1 ou não for número, o argparse mostra a mensagem na saída de erro
    e termina com código 2, antes de abrir o arquivo.
    """
    error = argparse.ArgumentTypeError(f"deve ser um número inteiro maior que 0: {valor!r}")
    try:
        number = int(valor)
    except ValueError:
        raise error from None
    if number < 1:
        raise error
    return number


def main() -> int:
    """Lê os argumentos e o arquivo em UTF-8, mostra o resultado e devolve o código de saída.

    Se o arquivo não existe, mostra 'Arquivo não encontrado: <caminho>' na saída de erro
    e devolve 1. O total é a soma da contagem.
    """
    parser = argparse.ArgumentParser(
        prog="python3 -m contador", description="Conta as palavras de um arquivo de texto."
    )
    parser.add_argument("arquivo", help="arquivo de texto em UTF-8")
    parser.add_argument(
        "--top", type=inteiro_positivo, metavar="N", help="mostra as N palavras mais repetidas"
    )
    arguments = parser.parse_args()

    try:
        text = Path(arguments.arquivo).read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"Arquivo não encontrado: {arguments.arquivo}", file=sys.stderr)
        return 1

    counts = contar(text)
    print(f"Total: {counts.total()}")
    if arguments.top is not None:
        for word, count in mais_repetidas(counts, arguments.top):
            print(f"{word}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
