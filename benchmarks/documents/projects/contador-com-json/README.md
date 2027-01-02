# contador-de-palavras

Comando de terminal que mostra o total de palavras de um arquivo de texto (UTF-8) e, com
`--top N`, as N palavras mais repetidas.

```
$ python3 -m contador texto.txt --top 2
Total: 8
o: 3
rato: 2
```

Duas opções, que funcionam juntas ou separadas:

- `--ignorar ARQUIVO`: as palavras desse arquivo (UTF-8) não entram no total nem nas mais
  repetidas. Elas são separadas e comparadas como as do texto.
- `--json`: mostra o resultado em JSON. A lista `palavras` só aparece com `--top`. Os
  erros continuam em texto.

Para o mesmo texto, `O gato viu o rato. O rato fugiu!`, e um `ignoradas.txt` com `o`:

```
$ python3 -m contador texto.txt --top 1 --ignorar ignoradas.txt
Total: 5
rato: 2
$ python3 -m contador texto.txt --top 1 --ignorar ignoradas.txt --json
{"total": 5, "palavras": [{"palavra": "rato", "quantidade": 2}]}
```

## Verificação

```
uv sync
uv run python -P check.py
```
