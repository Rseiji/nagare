# Lista de tarefas no terminal

## Problema
Anotar tarefas pequenas em um aplicativo demora mais do que fazer a tarefa.

## O que entra
Um comando que guarda tarefas no arquivo `tarefas.json`, na pasta onde ele é executado. Ele adiciona, lista, conclui e remove. Por exemplo, `python tarefas.py adicionar "Comprar pão"` mostra `Adicionada: 1. Comprar pão`.

## O que fica de fora
Prazos, prioridades, editar o texto, mais de uma lista, um texto que comece com hífen e dois comandos executados ao mesmo tempo.

## Critérios de aceite
1. `python tarefas.py adicionar "Comprar pão"`, em uma pasta sem tarefas, mostra `Adicionada: 1. Comprar pão`. A tarefa seguinte recebe o número 2. Os espaços do começo e do fim do texto são tirados, e uma quebra de linha vira um espaço.
2. `python tarefas.py listar` mostra uma tarefa por linha, na ordem dos números: `1. [ ] Comprar pão`, ou `1. [x] Comprar pão` se foi concluída.
3. `listar` sem nenhuma tarefa mostra `Nenhuma tarefa.`
4. `python tarefas.py concluir 1` mostra `Concluída: 1. Comprar pão`. Concluir de novo mostra a mesma mensagem, e a tarefa continua concluída.
5. `python tarefas.py remover 1` mostra `Removida: 1. Comprar pão`. As outras tarefas mantêm seus números, e um número removido nunca é usado de novo, mesmo que fosse o último.
6. `concluir` e `remover` com um número que não existe, como 9, mostram `erro: tarefa 9 não existe` na saída de erro, terminam com código 1 e não mudam nada.
7. `adicionar` com um texto vazio, ou só com espaços, mostra `erro: o texto está vazio` na saída de erro, termina com código 1 e não muda nada.
8. Se `tarefas.json` não for um JSON válido, ou não tiver o formato que o comando grava, os quatro comandos mostram `erro: tarefas.json está estragado` na saída de erro, terminam com código 1 e deixam o arquivo como estava. Essa mensagem vem antes das mensagens dos critérios 6 e 7.
9. Com um comando que não existe, argumentos a menos ou um número que não seja inteiro, como `concluir abc`, mostra como usar na saída de erro, termina com código 2 e não muda nada. O texto dessa mensagem é livre.

## Tecnologia e limites
Python, só com a biblioteca padrão. O arquivo `tarefas.py` fica na raiz do repositório.
