"""É o comando: cuida de toda a entrada, saída e erros."""

import argparse
import json
import sys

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


def ler_texto(caminho: str) -> str:
    """Lê um arquivo em UTF-8.

    Usa open, e não Path, para que o erro guarde o caminho como o usuário escreveu.
    """
    with open(caminho, encoding="utf-8") as file:
        return file.read()


def main() -> int:
    """Lê os argumentos e os arquivos, mostra o resultado e devolve o código de saída.

    O resultado sai em linhas de texto ou, com --json, em um objeto JSON. Se um arquivo
    não existe, mostra 'Arquivo não encontrado: <caminho>' na saída de erro e devolve 1.
    O total é a soma da contagem.
    """
    parser = argparse.ArgumentParser(
        prog="python3 -m contador", description="Conta as palavras de um arquivo de texto."
    )
    parser.add_argument("arquivo", help="arquivo de texto em UTF-8")
    parser.add_argument(
        "--top", type=inteiro_positivo, metavar="N", help="mostra as N palavras mais repetidas"
    )
    parser.add_argument(
        "--ignorar", metavar="ARQUIVO", help="não conta as palavras deste arquivo em UTF-8"
    )
    parser.add_argument("--json", action="store_true", help="mostra o resultado em JSON")
    arguments = parser.parse_args()

    try:
        text = ler_texto(arguments.arquivo)
        ignored = "" if arguments.ignorar is None else ler_texto(arguments.ignorar)
    except FileNotFoundError as error:
        print(f"Arquivo não encontrado: {error.filename}", file=sys.stderr)
        return 1

    counts = contar(text, ignoradas=ignored)
    top = None if arguments.top is None else mais_repetidas(counts, arguments.top)
    if arguments.json:
        result: dict[str, object] = {"total": counts.total()}
        if top is not None:
            result["palavras"] = [{"palavra": word, "quantidade": count} for word, count in top]
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"Total: {counts.total()}")
        for word, count in top or []:
            print(f"{word}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
