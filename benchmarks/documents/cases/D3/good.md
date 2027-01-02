## Option 1: Um arquivo, com contador gravado

Tudo fica em tarefas.py. Cada execução segue o mesmo caminho: ler os argumentos, carregar o arquivo, aplicar um comando, gravar se algo mudou e mostrar a mensagem. Os comandos só mexem nos dados em memória. Só main lê, grava e imprime. O arquivo é carregado antes de validar o texto ou o número, para que um JSON estragado sempre dê a mensagem do critério 8. Qualquer erro previsto interrompe o comando antes da gravação, então nada muda no disco.

**Modules**

- `tarefas.py`: O programa inteiro. carregar() devolve o dicionário de dados: um novo se o arquivo não existe, ou o erro 'tarefas.json está estragado' se não for JSON válido ou não tiver o formato esperado. gravar(dados) escreve o arquivo. adicionar(dados, texto) tira os espaços das pontas e recusa um texto vazio. adicionar, concluir(dados, numero) e remover(dados, numero) alteram os dados e devolvem a mensagem a mostrar. listar(dados) devolve o texto da lista ou 'Nenhuma tarefa.'. buscar(dados, numero) devolve a tarefa ou o erro 'tarefa N não existe'; concluir e remover usam essa função. Erro é a exceção única para falhas previstas. main() lê os argumentos com argparse, chama o comando, grava (exceto em listar) e imprime. Se receber Erro, escreve 'erro: ...' na saída de erro e termina com código 1.
- `test_tarefas.py`: Testes com unittest, pelo menos um para cada critério. Cada teste executa o comando de verdade em uma pasta temporária e confere a saída, a saída de erro, o código de término e o conteúdo de tarefas.json.

**Data:** tarefas.json, na pasta onde o comando é executado, em UTF-8. Formato: {"proximo": 3, "tarefas": [{"numero": 1, "texto": "Comprar pão", "concluida": false}]}. 'proximo' é a única fonte de números novos. Ele só aumenta, por isso um número removido nunca volta. As tarefas são acrescentadas no fim, então a lista já fica na ordem dos números. Remover apaga a tarefa do arquivo. Quebras de linha no texto viram espaços ao adicionar, para manter uma tarefa por linha.

**Libraries**

- none

**Good at:** É o que tem menos código e cabe em uma leitura. O arquivo é fácil de entender ao ser aberto, porque cada tarefa mostra o próprio número. O que foi removido some de fato. A regra de não repetir números está em um só lugar. Os comandos não conhecem o disco nem o terminal.

**Weak at:** O formato dos dados é conhecido por todas as funções; mudar o formato obriga a rever várias delas. Se alguém editar o arquivo à mão e diminuir 'proximo', um número pode se repetir. Dois comandos executados ao mesmo tempo podem perder uma alteração. Uma queda de energia durante a gravação pode estragar o arquivo. Um texto que começa com hífen precisa de '--' antes dele. Um número que não é inteiro, como 'abc', dá a mensagem padrão do argparse, em inglês e com código 2, o que o spec aceita.

## Option 2: Dois módulos, com número pela posição

O terminal e os dados ficam separados. tarefas.py cuida só de argumentos e mensagens. lista.py tem uma classe que é a única a conhecer o arquivo e o formato. Não há contador: o número da tarefa é a posição dela na lista. Remover troca a tarefa por um espaço vazio, que continua ocupando o número. Cada método que altera algo grava por conta própria, e o terminal nunca precisa pedir a gravação.

**Modules**

- `tarefas.py`: Entrada do programa. main() lê os argumentos com argparse, abre a Lista, chama um método e monta a mensagem com o que ele devolve. Mostra a lista no formato '1. [ ] Comprar pão', com [x] se a tarefa foi concluída, ou 'Nenhuma tarefa.'. Se receber ErroLista, escreve 'erro: ...' na saída de erro e termina com código 1.
- `lista.py`: Dona das tarefas e do arquivo. Lista(caminho) carrega o arquivo ao ser criada, começa vazia se ele não existe, ou lança ErroLista se ele não é um JSON válido ou não tem o formato esperado. adicionar(texto) tira os espaços das pontas, recusa um texto vazio com ErroLista e devolve o número novo e o texto. concluir(numero) e remover(numero) devolvem o texto da tarefa, ou lançam ErroLista se ela não existe. tarefas() devolve número, texto e situação das tarefas não removidas, em ordem. A gravação é um detalhe interno da classe.
- `test_tarefas.py`: Testes com unittest, pelo menos um para cada critério. Executam o comando em uma pasta temporária e conferem a saída, a saída de erro, o código de término e o arquivo.

**Data:** tarefas.json, na pasta onde o comando é executado, em UTF-8. Formato: uma lista, como [{"texto": "Comprar pão", "concluida": false}, null]. A primeira posição é a tarefa 1. null marca uma tarefa removida. O próximo número é o tamanho da lista mais 1. Como a lista nunca encolhe, nenhum número volta a ser usado. Quebras de linha no texto viram espaços ao adicionar, para manter uma tarefa por linha.

**Libraries**

- none

**Good at:** Quem usa a Lista não precisa saber como ela é gravada. O formato pode mudar sem mexer no terminal. O número não é guardado em dois lugares, então não existe contador que possa discordar das tarefas. As regras podem ser testadas sem executar o comando.

**Weak at:** Tem mais código e mais um arquivo para um programa de quatro comandos. tarefas.py deixa de funcionar se for copiado sem lista.py. O arquivo cresce para sempre, porque cada remoção deixa um null. O número não aparece no arquivo: apagar uma linha à mão muda o número de todas as tarefas seguintes. Também tem os riscos de dois comandos ao mesmo tempo e de queda durante a gravação. O texto com hífen no começo e o número que não é inteiro se comportam como no primeiro desenho.

Recommended: 1. Os dois atendem a todos os critérios, mas o primeiro faz isso com menos código e um só arquivo de programa. O contador resolve a regra dos números com um único campo, e o arquivo continua legível e sem restos de tarefas removidas. A separação do segundo só compensaria se o programa fosse crescer, e o spec não prevê isso.
