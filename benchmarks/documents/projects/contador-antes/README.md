# contador-de-palavras

Comando de terminal que mostra o total de palavras de um arquivo de texto (UTF-8) e, com
`--top N`, as N palavras mais repetidas.

```
$ python3 -m contador texto.txt --top 2
Total: 8
o: 3
rato: 2
```

## Verificação

```
uv sync
uv run python -P check.py
```
