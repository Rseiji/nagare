## Option 1: Dois módulos: a contagem já sai sem as ignoradas

Não cria módulos. A função `contar` já tem um segundo texto, opcional, com as palavras a ignorar, que nenhum comando usa ainda. Ela devolve a contagem já sem elas. O total e as mais repetidas saem certos sem outra mudança. O comando lê os dois arquivos, chama `contar` e escolhe entre linhas de texto e JSON.

**Modules**

- `contador/palavras.py (não muda)`: Continua dono do que é uma palavra, da contagem e da ordem. `contar(texto: str, ignoradas: str = "") -> Counter[str]` já separa as palavras dos dois textos com a mesma regra e tira da contagem as que aparecem em `ignoradas`. `mais_repetidas(contagem, n) -> list[tuple[str, int]]` também fica como está. O módulo continua sem conhecer arquivos, argumentos, tela ou JSON.
- `contador/__main__.py (muda)`: Continua dono da entrada, da saída e dos erros. `main() -> int` ganha `--ignorar ARQUIVO` e `--json`. Ela lê os dois arquivos antes de mostrar qualquer coisa, chama `contar(texto, ignoradas=...)` e mostra as linhas ou o JSON. Uma função nova, `ler_texto(caminho: str) -> str`, lê um arquivo em UTF-8 e é usada para os dois. Um só tratamento de arquivo inexistente mostra o caminho como o usuário escreveu e devolve 1. `inteiro_positivo(valor: str) -> int` não muda.
- `README.md e CLAUDE.md (mudam)`: Explicam as duas opções novas e atualizam a descrição do comando e dos módulos.
- `tests/test_ignorar_e_json.py (novo)`: Testa `contar` com palavras ignoradas e o comando com `--ignorar`, `--json` e as duas juntas. Os testes antigos não mudam.

**Data:** Nada é guardado entre uma execução e outra. O caminho é: dois textos lidos, uma contagem já filtrada, a saída. A contagem é a única fonte do total e das mais repetidas. Sem `--ignorar`, o texto de ignoradas é vazio, igual ao de um arquivo vazio. No JSON, `total` sempre aparece e `palavras` só aparece com `--top`; se não sobrar nenhuma palavra, `palavras` é uma lista vazia. Os acentos são escritos normalmente. Se os dois arquivos não existem, o erro mostra o do texto, que é lido primeiro.

**Libraries**

- none

**Good at:** É o que precisa de menos código. Quem chama `contar` não precisa separar palavras nem lembrar de filtrar depois. A regra do que é uma palavra continua em um só lugar. Não há módulo novo para conhecer, e o código segue a divisão que já existe.

**Weak at:** `main` cresce: além de ler e tratar erros, passa a escolher entre dois formatos. O formato só é testado rodando o comando. `contar` recebe dois textos do mesmo tipo, e trocar a ordem deles não daria erro; por isso `ignoradas` deve ser passado pelo nome.

## Option 2: Três módulos: contar, filtrar e formatar em etapas

`contar` não muda. O comando conta os dois textos, tira uma contagem da outra com uma função nova e entrega o resultado a um módulo novo, que só monta a saída em texto ou em JSON.

**Modules**

- `contador/palavras.py (muda)`: Continua dono do que é uma palavra, da contagem e da ordem. `contar(texto: str) -> Counter[str]` e `mais_repetidas(contagem, n) -> list[tuple[str, int]]` não mudam. A função nova `sem_ignoradas(contagem: Counter[str], ignoradas: Counter[str]) -> Counter[str]` devolve uma contagem nova, sem nenhuma palavra que apareça em `ignoradas`, seja qual for a quantidade.
- `contador/formatos.py (novo)`: Dono da forma do resultado. `em_texto(total: int, palavras: list[tuple[str, int]] | None) -> str` monta as linhas de hoje. `em_json(total: int, palavras: list[tuple[str, int]] | None) -> str` monta o JSON, com os acentos escritos normalmente. Nas duas, `None` quer dizer que `--top` não foi pedido. O módulo não lê arquivos nem escreve na tela.
- `contador/__main__.py (muda)`: Cuida dos argumentos, da leitura, dos erros e da ordem das etapas. `main() -> int` ganha `--ignorar ARQUIVO` e `--json`, conta os dois textos, chama `sem_ignoradas`, calcula o total e as mais repetidas, escolhe `em_texto` ou `em_json` e mostra o que receber. Uma função nova, `ler_texto(caminho: str) -> str`, lê os dois arquivos em UTF-8. Um só tratamento de arquivo inexistente mostra o caminho como o usuário escreveu e devolve 1. `inteiro_positivo` não muda.
- `README.md e CLAUDE.md (mudam)`: Explicam as duas opções novas e descrevem o módulo novo.
- `tests/test_ignoradas.py e tests/test_formatos.py (novos)`: Testam o filtro, cada formato sem rodar o comando e o comando com as opções novas. Os testes antigos não mudam.

**Data:** Nada é guardado entre uma execução e outra. O caminho é: dois textos, duas contagens, uma contagem filtrada, depois o total e a lista de mais repetidas, e por fim o texto a mostrar. O comando é dono das contagens; `formatos.py` só recebe o total e a lista prontos. No JSON, `total` sempre aparece e `palavras` só aparece com `--top`; se não sobrar nenhuma palavra, `palavras` é uma lista vazia. Se os dois arquivos não existem, o erro mostra o do texto, que é lido primeiro.

**Libraries**

- none

**Good at:** Cada etapa pode ser testada sozinha, e os formatos podem ser testados sem rodar o comando. `contar` fica como está. `main` não conhece os detalhes do JSON.

**Weak at:** Tem mais código, mais um módulo e mais funções do que a tarefa pede. `main` precisa conhecer a ordem das etapas: se alguém calcular o total antes de filtrar, o resultado sai errado. Conta as repetições do arquivo de ignoradas sem precisar delas. A montagem das linhas de texto sai de `main`, o que mexe em código que já funciona.

Recommended: 1. O primeiro design atende a todos os critérios com menos código. A contagem já sai filtrada, então não há como o total e as mais repetidas discordarem. São só dois formatos, de poucas linhas cada, e um módulo só para eles ainda não compensa. Ele também mantém a divisão atual: `palavras.py` cuida das palavras, e `__main__.py` cuida da entrada e da saída.
