## Chosen design: Dois módulos: a contagem já sai sem as ignoradas

Não cria módulos. A função `contar` ganha um segundo texto, opcional, com as palavras a ignorar, e devolve a contagem já sem elas. O total e as mais repetidas saem certos sem outra mudança. O comando lê os dois arquivos, chama `contar` e escolhe entre linhas de texto e JSON.

**Modules**

- `contador/palavras.py (muda)`: Continua dono do que é uma palavra, da contagem e da ordem. `contar(texto: str, ignoradas: str = "") -> Counter[str]` separa as palavras dos dois textos com a mesma regra e tira da contagem as que aparecem em `ignoradas`. Com o valor padrão, faz o mesmo que hoje. `mais_repetidas(contagem, n) -> list[tuple[str, int]]` não muda. O módulo continua sem conhecer arquivos, argumentos, tela ou JSON.
- `contador/__main__.py (muda)`: Continua dono da entrada, da saída e dos erros. `main() -> int` ganha `--ignorar ARQUIVO` e `--json`. Ela lê os dois arquivos antes de mostrar qualquer coisa, chama `contar(texto, ignoradas=...)` e mostra as linhas ou o JSON. Uma função nova, `ler_texto(caminho: str) -> str`, lê um arquivo em UTF-8 e é usada para os dois. Um só tratamento de arquivo inexistente mostra o caminho como o usuário escreveu e devolve 1. `inteiro_positivo(valor: str) -> int` não muda.
- `README.md e CLAUDE.md (mudam)`: Explicam as duas opções novas e atualizam a descrição do comando e dos módulos.
- `tests/test_ignorar_e_json.py (novo)`: Testa `contar` com palavras ignoradas e o comando com `--ignorar`, `--json` e as duas juntas. Os testes antigos não mudam.

**Data:** Nada é guardado entre uma execução e outra. O caminho é: dois textos lidos, uma contagem já filtrada, a saída. A contagem é a única fonte do total e das mais repetidas. Sem `--ignorar`, o texto de ignoradas é vazio, igual ao de um arquivo vazio. No JSON, `total` sempre aparece e `palavras` só aparece com `--top`; se não sobrar nenhuma palavra, `palavras` é uma lista vazia. Os acentos são escritos normalmente. Se os dois arquivos não existem, o erro mostra o do texto, que é lido primeiro.

**Libraries**

- none

**Good at:** É o que precisa de menos código. Quem chama `contar` não precisa separar palavras nem lembrar de filtrar depois. A regra do que é uma palavra continua em um só lugar. Não há módulo novo para conhecer, e o código segue a divisão que já existe.

**Weak at:** `main` cresce: além de ler e tratar erros, passa a escolher entre dois formatos. O formato só é testado rodando o comando. `contar` recebe dois textos do mesmo tipo, e trocar a ordem deles não daria erro; por isso `ignoradas` deve ser passado pelo nome.
