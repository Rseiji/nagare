# Part 1: Com --ignorar, as palavras de um arquivo ficam fora da contagem

Em `contador/palavras.py`: `contar(texto: str, ignoradas: str = "") -> Counter[str]` separa as palavras dos dois textos com a mesma regra e tira da contagem as que aparecem em `ignoradas`. Com o valor padrão, faz o mesmo que hoje. `mais_repetidas` não muda.

Em `contador/__main__.py`: crie `ler_texto(caminho: str) -> str`, que lê um arquivo em UTF-8 e é usada para os dois arquivos. `main` ganha `--ignorar ARQUIVO`, lê o texto primeiro e as ignoradas depois, e passa `ignoradas` a `contar` pelo nome. Um só tratamento de arquivo inexistente mostra `Arquivo não encontrado: ` e o caminho como o usuário escreveu, na saída de erro, e devolve 1. `inteiro_positivo` não muda.

Explique a opção em `README.md` e `CLAUDE.md`. Ponha os testes em `tests/test_ignorar_e_json.py`. Os testes antigos não mudam.

Fica para a parte 2: a opção `--json`.

**Acceptance criteria**

1. Para um texto com `O gato viu o rato. O rato fugiu!` e um arquivo de ignoradas com `o`, `--ignorar` com `--top 2` mostra as linhas `Total: 5`, `rato: 2` e `fugiu: 1`, nessa ordem, e termina com código 0.
2. Para o mesmo texto e um arquivo de ignoradas com `RATO, viu` em uma linha e `Gato` em outra, `--ignorar` sem `--top` mostra só a linha `Total: 4`.
3. Com um arquivo de ignoradas vazio, `--ignorar` mostra só a linha `Total: 8` para o mesmo texto.
4. Se o arquivo de ignoradas não existe, o comando mostra `Arquivo não encontrado: ` seguido do caminho dele, na saída de erro, não mostra nada na saída normal e termina com código 1. Se o arquivo do texto também não existe, a mensagem mostra só o caminho do texto.

**Model:** sonnet, level medium. Dois módulos, com um filtro que usa a regra de palavras que já existe.

# Part 2: Com --json, o resultado sai em JSON

Precisa da parte 1, que já tem `--ignorar`, para o critério 8.

Em `contador/__main__.py`: a função `mostrar(resultado)`, que já existe e hoje monta as linhas de texto, passa a montar também o JSON. `main` só ganha a opção `--json` e a repassa. As linhas de texto ficam como estão quando a opção não é usada. No JSON, `total` sempre aparece. `palavras` só aparece com `--top`, como lista de objetos com `palavra` e `quantidade`, e é uma lista vazia se não sobrar nenhuma palavra. Os acentos são escritos normalmente, sem códigos `\u`. Os erros continuam em texto.

Explique a opção em `README.md` e `CLAUDE.md`. Acrescente os testes em `tests/test_ignorar_e_json.py`. Os testes antigos não mudam. Nada fica para depois.

**Acceptance criteria**

5. Para o mesmo texto, `--json` com `--top 2` mostra na saída normal só um JSON igual a `{"total": 8, "palavras": [{"palavra": "o", "quantidade": 3}, {"palavra": "rato", "quantidade": 2}]}` e termina com código 0. Os espaços entre os campos do JSON não importam.
6. Para o mesmo texto, `--json` sem `--top` mostra só um JSON igual a `{"total": 8}`.
7. Para um texto com `Ação`, `--json` com `--top 1` mostra a palavra como `ação`, com os acentos escritos normalmente, e não como códigos `\u`.
8. Para o texto e o arquivo de ignoradas do critério 1, `--json`, `--ignorar` e `--top 1` juntos mostram só um JSON igual a `{"total": 5, "palavras": [{"palavra": "rato", "quantidade": 2}]}`.
9. Se todas as palavras forem ignoradas, `--json` com `--top 1` mostra só um JSON igual a `{"total": 0, "palavras": []}`.

**Model:** haiku, level simple. Uma opção que muda só a forma da saída.
