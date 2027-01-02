# Ignorar palavras e mostrar em JSON

## Problema
As palavras mais repetidas de um texto em português são quase sempre "o", "de" e "que", que não dizem nada sobre ele. E quem quer usar o resultado em outro programa precisa recortar o texto que o comando mostra. É para quem já usa o contador no terminal.

## O que entra
Duas opções novas, que funcionam juntas ou separadas:

- `--ignorar ARQUIVO`: deixa de fora da contagem as palavras desse arquivo. Elas não entram no total nem nas mais repetidas.
- `--json`: mostra o resultado em JSON, no lugar das linhas de texto.

No arquivo de palavras ignoradas, uma palavra é definida como no texto: maiúsculas e minúsculas contam como a mesma, e pontuação, espaços e linhas separam palavras.

Exemplo, para um texto com `O gato viu o rato. O rato fugiu!` e um arquivo de ignoradas com `o`:

```
$ python3 -m contador texto.txt --top 1 --ignorar ignoradas.txt
Total: 5
rato: 2

$ python3 -m contador texto.txt --top 1 --ignorar ignoradas.txt --json
{"total": 5, "palavras": [{"palavra": "rato", "quantidade": 2}]}
```

Sem as opções novas, o comando continua igual ao de hoje. A opção `--saida ARQUIVO`, que já existe e grava o resultado em um arquivo, passa a gravar em JSON quando usada com `--json`.

## O que fica de fora
- Uma lista pronta de palavras comuns.
- Mais de um arquivo de ignoradas por vez.
- Outros formatos, como CSV.
- Mostrar os erros em JSON.
- Mudar o que acontece com um arquivo que existe e não pode ser lido, como uma pasta. Hoje aparece o erro do Python, e o arquivo de ignoradas faz o mesmo.

## Critérios de aceite
1. Para um texto com `O gato viu o rato. O rato fugiu!` e um arquivo de ignoradas com `o`, `--ignorar` com `--top 2` mostra as linhas `Total: 5`, `rato: 2` e `fugiu: 1`, nessa ordem, e termina com código 0.
2. Para o mesmo texto e um arquivo de ignoradas com `RATO, viu` em uma linha e `Gato` em outra, `--ignorar` sem `--top` mostra só a linha `Total: 4`.
3. Com um arquivo de ignoradas vazio, `--ignorar` mostra só a linha `Total: 8` para o mesmo texto.
4. Se o arquivo de ignoradas não existe, o comando mostra `Arquivo não encontrado: ` seguido do caminho dele, na saída de erro, não mostra nada na saída normal e termina com código 1. Se o arquivo do texto também não existe, a mensagem mostra só o caminho do texto.
5. Para o mesmo texto, `--json` com `--top 2` mostra na saída normal só um JSON igual a `{"total": 8, "palavras": [{"palavra": "o", "quantidade": 3}, {"palavra": "rato", "quantidade": 2}]}` e termina com código 0. Os espaços entre os campos do JSON não importam.
6. Para o mesmo texto, `--json` sem `--top` mostra só um JSON igual a `{"total": 8}`.
7. Para um texto com `Ação`, `--json` com `--top 1` mostra a palavra como `ação`, com os acentos escritos normalmente, e não como códigos `\u`.
8. Para o texto e o arquivo de ignoradas do critério 1, `--json`, `--ignorar` e `--top 1` juntos mostram só um JSON igual a `{"total": 5, "palavras": [{"palavra": "rato", "quantidade": 2}]}`.
9. Se todas as palavras forem ignoradas, `--json` com `--top 1` mostra só um JSON igual a `{"total": 0, "palavras": []}`.
10. Para o texto do critério 1, `--json --saida resultado.json` grava em `resultado.json` um JSON igual ao do critério 6 e, como já acontece com `--saida`, não mostra nada na saída normal.

## Tecnologia e limites
- Python 3.12, só com a biblioteca padrão.
- O arquivo de ignoradas é lido em UTF-8.
- Os testes que já existem continuam passando sem mudança.
