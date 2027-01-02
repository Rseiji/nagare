# Part 1: O comando adiciona e lista tarefas guardadas em tarefas.json

Em `tarefas.py`, com as funções do design:

- `carregar` e `gravar`: leem e escrevem `tarefas.json` no formato do design, com `proximo`. Se o arquivo não existe, `carregar` devolve dados novos. Se ele está estragado, levanta `Erro`.
- `adicionar`: tira os espaços das pontas, troca quebras de linha por espaços, recusa um texto vazio, usa `proximo` como número e depois o aumenta.
- `listar`: devolve uma linha por tarefa, com `[x]` nas concluídas, ou `Nenhuma tarefa.`
- `main`: lê os argumentos com `argparse`, carrega o arquivo antes de validar o texto, grava se algo mudou e mostra a mensagem. Com `Erro`, escreve `erro: ...` na saída de erro e termina com código 1.

O critério 2 fica na parte 2, porque só ali uma tarefa pode ser concluída. O 8 e o 9 também, porque falam dos quatro comandos.

Testes: crie `tests/test_tarefas.py` com `unittest`, rodando o comando em uma pasta temporária.

Fica para a parte 2: os comandos `concluir` e `remover`.

**Acceptance criteria**

1. `python tarefas.py adicionar "Comprar pão"`, em uma pasta sem tarefas, mostra `Adicionada: 1. Comprar pão`. A tarefa seguinte recebe o número 2. Os espaços do começo e do fim do texto são tirados, e uma quebra de linha vira um espaço.
3. `listar` sem nenhuma tarefa mostra `Nenhuma tarefa.`
7. `adicionar` com um texto vazio, ou só com espaços, mostra `erro: o texto está vazio` na saída de erro, termina com código 1 e não muda nada.

**Model:** sonnet, level medium. Um módulo, com a gravação de dados do usuário.

# Part 2: O comando conclui e remove tarefas

Precisa da parte 1, que já adiciona, lista e guarda as tarefas.

Em `tarefas.py`:

- `buscar(dados, numero)`: devolve a tarefa, ou levanta `Erro` com `tarefa N não existe`.
- `concluir(dados, numero)`: marca a tarefa. Concluir de novo mostra a mesma mensagem.
- `remover(dados, numero)`: apaga a tarefa do arquivo e não mexe em `proximo`, para que o número nunca volte.
- `editar(dados, numero, texto)`: troca o texto da tarefa, com as mesmas regras de `adicionar`, e mostra `Editada: 1. Comprar leite`. Aproveita `buscar`, que já trata o número que não existe.
- `main`: ganha os três comandos. O número é lido como inteiro pelo `argparse`, que termina com código 2 se não for.

O arquivo estragado já é tratado em `carregar`, e vale para os comandos novos sem outra mudança.

Testes: acrescente em `tests/test_tarefas.py` os critérios desta parte. Inclua remover a última tarefa e adicionar outra, e os quatro comandos com o arquivo estragado. Nada fica para depois.

**Acceptance criteria**

2. `python tarefas.py listar` mostra uma tarefa por linha, na ordem dos números: `1. [ ] Comprar pão`, ou `1. [x] Comprar pão` se foi concluída.
4. `python tarefas.py concluir 1` mostra `Concluída: 1. Comprar pão`. Concluir de novo mostra a mesma mensagem, e a tarefa continua concluída.
5. `python tarefas.py remover 1` mostra `Removida: 1. Comprar pão`. As outras tarefas mantêm seus números, e um número removido nunca é usado de novo, mesmo que fosse o último.
6. `concluir` e `remover` com um número que não existe, como 9, mostram `erro: tarefa 9 não existe` na saída de erro, terminam com código 1 e não mudam nada.
8. Se `tarefas.json` não for um JSON válido, ou não tiver o formato que o comando grava, os quatro comandos mostram `erro: tarefas.json está estragado` na saída de erro, terminam com código 1 e deixam o arquivo como estava. Essa mensagem vem antes das mensagens dos critérios 6 e 7.
9. Com um comando que não existe, argumentos a menos ou um número que não seja inteiro, como `concluir abc`, mostra como usar na saída de erro, termina com código 2 e não muda nada. O texto dessa mensagem é livre.

**Model:** sonnet, level medium. Dois comandos simples, mas que mudam e apagam dados do usuário.
