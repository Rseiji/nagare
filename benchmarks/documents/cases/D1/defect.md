## Option 1: Um arquivo que lê e calcula ao mesmo tempo

Tudo fica em `calc.py`. O texto é cortado em pedaços (números e símbolos). Quatro funções, uma para cada nível de prioridade, consomem os pedaços e já devolvem o valor. A ordem das contas vem de qual função chama qual. Nenhuma representação da conta fica guardada.

**Modules**

- `calc.py`: Contém o programa inteiro. `calcular(texto: str) -> Fraction` é a única entrada para o cálculo: corta o texto com uma expressão regular e confere se nada sobrou no fim. Lança `ValueError` em conta inválida e `ZeroDivisionError` em divisão por zero. Por dentro, uma pequena classe `_Leitor` guarda os pedaços, a posição e um aviso de divisão por zero. Seus métodos `soma()`, `produto()`, `potencia()` e `fator()` não recebem nada e devolvem `Fraction`. `soma` e `produto` usam laços, da esquerda para a direita. `fator` aceita no máximo um sinal de menos, seguido de número ou parêntese. Um número com ponto precisa de dígitos antes e depois dele. `potencia` resolve `2 ** 3`, e `fator` também aceita `raiz(9)`, para a calculadora já servir a contas maiores. Ao dividir por zero, o leitor liga o aviso e segue lendo; `calcular` só lança o erro no fim, se a escrita estiver correta. `formatar(valor: Fraction) -> str` arredonda para 6 casas, com o empate se afastando do zero, tira os zeros do fim e nunca devolve `-0`. `main(argv: list[str]) -> int` lê o argumento direto de `sys.argv`, sem `argparse`, para que `-3 + 5` não seja confundido com uma opção. Ela escreve o resultado, o erro ou o modo de usar, que aparece sem argumentos ou com mais de um, e devolve o código 0, 1 ou 2. Também desliga o limite do Python para converter números inteiros muito longos em texto.
- `test_calc.py`: Testes com `unittest`. Roda `python calc.py` como processo separado para cada exemplo dos critérios 1 a 7 e confere a saída normal, a saída de erro e o código de término. Também cobre `1 / 0 +`, `--3`, `1 2` e um resultado negativo que arredonda para `0`.

**Data:** Entra um texto em `sys.argv`. Os pedaços, a posição e o aviso de divisão por zero pertencem ao `_Leitor` e existem só durante uma conta. Os valores são `Fraction`, que é exata: `0.1 + 0.2` dá exatamente `0.3`. O arredondamento acontece uma única vez, em `formatar`. Nada é gravado em disco. Só `main` escreve nas saídas e escolhe o código de término.

**Libraries**

- none

**Good at:** É a proposta com menos código e um só arquivo para abrir. As regras da conta aparecem no código quase como estão na especificação. Quem chama só precisa conhecer `calcular` e `formatar`. Nenhum texto é executado como Python. Usa apenas `re`, `sys` e `fractions`, da biblioteca padrão.

**Weak at:** Leitura e cálculo ficam misturados: não dá para testar a leitura sem calcular. Por isso a divisão por zero precisa do aviso guardado até o fim, um detalhe fácil de quebrar em uma mudança futura. Cada parêntese aberto gera novas chamadas de função. Com centenas de parênteses um dentro do outro, o Python atinge seu limite; `calcular` captura esse `RecursionError` e o programa mostra `erro: conta inválida`. A especificação deixa de fora as contas com mais de 50.

## Option 2: Três arquivos: converter a conta em lista e depois calcular

O trabalho é dividido em duas etapas. A primeira confere a escrita e converte a conta em uma lista na ordem de execução. Por exemplo, `2 + 3 * 4` vira `2, 3, 4, *, +`. A segunda percorre a lista e calcula. A lista é o único contato entre as duas etapas.

**Modules**

- `calc.py`: É o comando. `main(argv: list[str]) -> int` chama `converter`, depois `avaliar`, depois `formatar`. Escreve o resultado, o erro ou o modo de usar, que aparece sem argumentos ou com mais de um, e devolve o código 0, 1 ou 2. Lê `sys.argv` direto, sem `argparse`, e desliga o limite do Python para converter números inteiros muito longos em texto. `formatar(valor: Fraction) -> str` arredonda para 6 casas, com o empate se afastando do zero, tira os zeros do fim e nunca devolve `-0`.
- `leitura.py`: `converter(texto: str) -> list[Fraction | str]` corta o texto em pedaços e devolve a lista na ordem de execução. Usa uma pilha de operadores com uma tabela de prioridades. Um indicador diz se o próximo pedaço deve ser um número ou um operador; com ele, separa o menos de sinal (`neg`) do menos de subtração. Um número com ponto precisa de dígitos antes e depois dele. Aceita no máximo um sinal de menos antes de cada número ou parêntese. Lança `ValueError` em qualquer conta inválida.
- `calculo.py`: `avaliar(itens: list[Fraction | str]) -> Fraction` percorre a lista com uma pilha de valores e devolve o resultado. Lança `ZeroDivisionError` em divisão por zero. Confia que a lista veio correta de `converter`.
- `test_calc.py`: Testes com `unittest`. Roda `python calc.py` como processo separado para os critérios 1 a 7. Também testa `converter` e `avaliar` isoladamente, e uma conta com milhares de parênteses.

**Data:** Entra um texto em `sys.argv`. A pilha de operadores pertence a `converter`, e a pilha de valores pertence a `avaliar`. A lista é criada por `converter` e só lida por `avaliar`. Os valores são `Fraction`, exatos até o arredondamento único em `formatar`. Nada é gravado em disco.

**Libraries**

- none

**Good at:** A escrita é conferida inteira antes de qualquer cálculo. Assim, `1 / 0 +` é conta inválida sem nenhum cuidado extra. Cada etapa pode ser testada sozinha. Não há limite de parênteses um dentro do outro, porque usa pilhas em vez de chamadas de função. Nenhum texto é executado como Python.

**Weak at:** Tem mais código e mais arquivos para um problema pequeno. A prioridade dos operadores fica em uma tabela e em regras de pilha, mais difíceis de entender do que funções que seguem a regra da conta. O sinal de menos e as contas inválidas dependem do indicador, onde um erro passa despercebido com facilidade. As duas etapas precisam concordar sobre o formato da lista e o nome dos operadores: mudar um operador exige mexer em dois arquivos.

Recommended: 1. As duas cumprem todos os critérios, mas a proposta 1 faz isso com menos código, um só arquivo e regras mais fáceis de ler. Sua principal limitação só aparece com centenas de parênteses um dentro do outro, o que não ocorre em uma conta rápida no terminal. A proposta 2 só compensa se esse caso extremo importar.
