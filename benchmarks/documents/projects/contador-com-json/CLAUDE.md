# contador-de-palavras

Comando `python3 -m contador arquivo [--top N] [--ignorar ARQUIVO] [--json]`: mostra o
total de palavras de um arquivo de texto em UTF-8 e, com `--top N`, as N mais repetidas.
`--ignorar` tira da contagem as palavras de outro arquivo e `--json` mostra o resultado
em JSON.
Python 3.12, só com a biblioteca padrão. Textos em português; código em inglês, mas
os nomes de módulos e funções são os do design.

## Módulos

- `contador/__init__.py`: só marca a pasta como pacote.
- `contador/palavras.py`: define o que é uma palavra, conta, sem as ignoradas (`contar`),
  e ordena (`mais_repetidas`). Não conhece arquivos, argumentos, tela nem JSON.
- `contador/__main__.py`: o comando (`inteiro_positivo`, `ler_texto`, `main`). Cuida de
  toda a entrada, saída e erros.

## Verificação

    uv sync
    uv run python -P check.py

Ela formata o código e confere estilo, tipos e testes.

## Arquivos que não podem mudar

`check.py`, `pyproject.toml`, `uv.lock`, `.gitignore` e tudo em `tests/acceptance`.
Uma mudança neles é desfeita e o trabalho é recusado.

## Testes

Os testes do código ficam em `tests/`. Os de `tests/acceptance` pertencem ao script.
