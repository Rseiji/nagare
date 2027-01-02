## Chosen design: Um arquivo que lê e calcula ao mesmo tempo

Tudo fica em `calc.py`. O texto é cortado em pedaços (números e símbolos). Três funções, uma para cada nível de prioridade, consomem os pedaços e já devolvem o valor. A ordem das contas vem de qual função chama qual. Nenhuma representação da conta fica guardada.

**Modules**

- `calc.py`: Contém o programa inteiro. `calcular(texto: str) -> Fraction` é a única entrada para o cálculo: corta o texto com uma expressão regular e confere se nada sobrou no fim. Lança `ValueError` em conta inválida e `ZeroDivisionError` em divisão por zero. Por dentro, uma pequena classe `_Leitor` guarda os pedaços, a posição e um aviso de divisão por zero. Seus métodos `soma()`, `produto()` e `fator()` não recebem nada e devolvem `Fraction`. `soma` e `produto` usam laços, da esquerda para a direita. `fator` aceita no máximo um sinal de menos, seguido de número ou parêntese. Um número com ponto precisa de dígitos antes e depois dele. Ao dividir por zero, o leitor liga o aviso e segue lendo; `calcular` só lança o erro no fim, se a escrita estiver correta. `formatar(valor: Fraction) -> str` arredonda para 6 casas, com o empate se afastando do zero, tira os zeros do fim e nunca devolve `-0`. `main(argv: list[str]) -> int` lê o argumento direto de `sys.argv`, sem `argparse`, para que `-3 + 5` não seja confundido com uma opção. Ela escreve o resultado, o erro ou o modo de usar, que aparece sem argumentos ou com mais de um, e devolve o código 0, 1 ou 2. Também desliga o limite do Python para converter números inteiros muito longos em texto.
- `test_calc.py`: Testes com `unittest`. Roda `python calc.py` como processo separado para cada exemplo dos critérios 1 a 7 e confere a saída normal, a saída de erro e o código de término. Também cobre `1 / 0 +`, `--3`, `1 2` e um resultado negativo que arredonda para `0`.

**Data:** Entra um texto em `sys.argv`. Os pedaços, a posição e o aviso de divisão por zero pertencem ao `_Leitor` e existem só durante uma conta. Os valores são `Fraction`, que é exata: `0.1 + 0.2` dá exatamente `0.3`. O arredondamento acontece uma única vez, em `formatar`. Nada é gravado em disco. Só `main` escreve nas saídas e escolhe o código de término.

**Libraries**

- none

**Good at:** É a proposta com menos código e um só arquivo para abrir. As regras da conta aparecem no código quase como estão na especificação. Quem chama só precisa conhecer `calcular` e `formatar`. Nenhum texto é executado como Python. Usa apenas `re`, `sys` e `fractions`, da biblioteca padrão.

**Weak at:** Leitura e cálculo ficam misturados: não dá para testar a leitura sem calcular. Por isso a divisão por zero precisa do aviso guardado até o fim, um detalhe fácil de quebrar em uma mudança futura. Cada parêntese aberto gera novas chamadas de função. Com centenas de parênteses um dentro do outro, o Python atinge seu limite; `calcular` captura esse `RecursionError` e o programa mostra `erro: conta inválida`. A especificação deixa de fora as contas com mais de 50.
