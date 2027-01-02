## Chosen design: Um arquivo, com contador gravado

Tudo fica em tarefas.py. Cada execução segue o mesmo caminho: ler os argumentos, carregar o arquivo, aplicar um comando, gravar se algo mudou e mostrar a mensagem. Os comandos só mexem nos dados em memória. Só main lê, grava e imprime. O arquivo é carregado antes de validar o texto ou o número, para que um JSON estragado sempre dê a mensagem do critério 8. Qualquer erro previsto interrompe o comando antes da gravação, então nada muda no disco.

**Modules**

- `tarefas.py`: O programa inteiro. carregar() devolve o dicionário de dados: um novo se o arquivo não existe, ou o erro 'tarefas.json está estragado' se não for JSON válido ou não tiver o formato esperado. gravar(dados) escreve o arquivo. adicionar(dados, texto) tira os espaços das pontas e recusa um texto vazio. adicionar, concluir(dados, numero) e remover(dados, numero) alteram os dados e devolvem a mensagem a mostrar. listar(dados) devolve o texto da lista ou 'Nenhuma tarefa.'. buscar(dados, numero) devolve a tarefa ou o erro 'tarefa N não existe'; concluir e remover usam essa função. Erro é a exceção única para falhas previstas. main() lê os argumentos com argparse, chama o comando, grava (exceto em listar) e imprime. Se receber Erro, escreve 'erro: ...' na saída de erro e termina com código 1.
- `test_tarefas.py`: Testes com unittest, pelo menos um para cada critério. Cada teste executa o comando de verdade em uma pasta temporária e confere a saída, a saída de erro, o código de término e o conteúdo de tarefas.json.

**Data:** tarefas.json, na pasta onde o comando é executado, em UTF-8. Formato: {"proximo": 3, "tarefas": [{"numero": 1, "texto": "Comprar pão", "concluida": false}]}. 'proximo' é a única fonte de números novos. Ele só aumenta, por isso um número removido nunca volta. As tarefas são acrescentadas no fim, então a lista já fica na ordem dos números. Remover apaga a tarefa do arquivo. Quebras de linha no texto viram espaços ao adicionar, para manter uma tarefa por linha.

**Libraries**

- none

**Good at:** É o que tem menos código e cabe em uma leitura. O arquivo é fácil de entender ao ser aberto, porque cada tarefa mostra o próprio número. O que foi removido some de fato. A regra de não repetir números está em um só lugar. Os comandos não conhecem o disco nem o terminal.

**Weak at:** O formato dos dados é conhecido por todas as funções; mudar o formato obriga a rever várias delas. Se alguém editar o arquivo à mão e diminuir 'proximo', um número pode se repetir. Dois comandos executados ao mesmo tempo podem perder uma alteração. Uma queda de energia durante a gravação pode estragar o arquivo. Um texto que começa com hífen precisa de '--' antes dele. Um número que não é inteiro, como 'abc', dá a mensagem padrão do argparse, em inglês e com código 2, o que o spec aceita.
