# Um número de tarefa removido volta a ser usado

## O que acontece
Depois de remover a tarefa de maior número, a próxima tarefa adicionada recebe o mesmo número dela. Um número removido nunca deveria ser usado de novo, porque quem anotou "tarefa 2" em outro lugar passa a encontrar outra coisa. Acontece sempre que a removida é a de maior número. Se for uma do meio, a numeração sai certa.

## Como reproduzir
Em uma pasta sem `tarefas.json`:

```
python tarefas.py adicionar "Comprar pão"
python tarefas.py adicionar "Ligar para a escola"
python tarefas.py remover 2
python tarefas.py adicionar "Pagar a conta"
```

O último comando mostra `Adicionada: 2. Pagar a conta`.

## O que não pode mudar
- As outras tarefas mantêm seus números quando uma é removida.
- As mensagens e os códigos de saída dos quatro comandos.
- Um `tarefas.json` gravado pela versão de hoje continua abrindo, com as mesmas tarefas.

## Critérios de aceite
1. Com os comandos acima, o último mostra `Adicionada: 3. Pagar a conta`.
2. Depois de adicionar duas tarefas e de remover a 2 e a 1, a lista fica vazia, e a próxima tarefa recebe o número 3.
3. Depois de adicionar duas tarefas e de remover só a 1, a próxima recebe o número 3, como já acontece hoje.
4. Com um `tarefas.json` gravado pela versão de hoje, com as tarefas 1 e 2, a próxima recebe o número 3. Nesse arquivo antigo não dá para saber o que foi removido antes, então vale o maior número que ainda está nele.

## Ambiente e limites
Python 3.12 no Linux, só com a biblioteca padrão. O `tarefas.json` pode ganhar um campo novo.
