# Part 1: O comando calcula contas com + - * / e parênteses

Em `calc.py`, com as funções do design:

- `calcular(texto) -> Fraction`: corta o texto em números e símbolos com uma expressão regular e confere se nada sobrou no fim. Lança `ValueError` em conta inválida.
- `_Leitor`: guarda os pedaços e a posição. `soma` e `produto` usam laços, da esquerda para a direita. `fator` aceita um número ou um parêntese.
- `formatar`: arredonda para 6 casas, com o empate se afastando do zero, tira os zeros do fim e nunca devolve `-0`, como no critério 4.
- `main`: lê `sys.argv` direto, sem `argparse`, desliga o limite do Python para converter números inteiros muito longos em texto, e mostra o resultado.

Testes: crie `tests/test_calc.py` com `unittest`, rodando `python calc.py` em outro processo.

Fica para a parte 2: o sinal de menos antes de um número ou de um parêntese, e as mensagens de erro. Até lá, uma conta com erro termina com o erro padrão do Python.

**Acceptance criteria**

1. `python calc.py "2 + 3 * 4"` mostra `14`, e `python calc.py "10 - 4 - 3"` mostra `3`: multiplicação e divisão vêm antes, e operadores iguais vão da esquerda para a direita.
2. `python calc.py "(2 + 3) * 4"` mostra `20`.
3. `python calc.py "-3 + 5"` mostra `2`, e `python calc.py "2 * -(1 + 2)"` mostra `-6`. Só vale um sinal de menos antes de cada número ou parêntese: `"5 - -2"` mostra `7`, e `"--3"` é uma conta inválida.
4. Um resultado inteiro aparece sem casas decimais: `"6 / 2"` mostra `3`. Os outros são arredondados para no máximo 6 casas, sem zeros no fim: `"1 / 3"` mostra `0.333333` e `"0.1 + 0.2"` mostra `0.3`. A conta é exata, e só o resultado mostrado é arredondado. Um empate se afasta do zero, e `-0` nunca aparece.

**Model:** opus, level complex. Tem um leitor de contas recursivo, com prioridade entre operadores.

# Part 2: O comando aceita o sinal de menos e explica os erros

Precisa da parte 1, que já lê e calcula contas certas.

Em `calc.py`:

- `fator`: passa a aceitar no máximo um sinal de menos antes de um número ou de um parêntese. `--3` é uma conta inválida.
- `_Leitor`: ao dividir por zero, liga um aviso e segue lendo. `calcular` só lança `ZeroDivisionError` no fim, se a escrita estiver correta. Assim, `1 / 0 +` é conta inválida. `calcular` também trata `RecursionError` como conta inválida.
- `main`: mostra as mensagens dos critérios 5, 6 e 7 na saída de erro, com os códigos 1 e 2.

Testes: acrescente em `tests/test_calc.py` os critérios desta parte, `1 / 0 +`, `--3`, `1 2` e `.5`. Nada fica para depois.

**Acceptance criteria**

5. Em uma divisão por zero, como `"1 / 0"`, mostra `erro: divisão por zero` na saída de erro, nada na saída normal, e termina com código 1.
6. Em uma conta inválida, como `"2 +"`, `"2 $ 3"`, `"(1"`, `"1 2"` ou `""`, mostra `erro: conta inválida` na saída de erro, nada na saída normal, e termina com código 1. Isso vale também se ela tiver uma divisão por zero, como `"1 / 0 +"`. Um número com ponto tem dígitos antes e depois dele, então `".5"` e `"5."` são inválidas.
7. Sem nenhum argumento, ou com mais de um, mostra `uso: python calc.py "<conta>"` na saída de erro e termina com código 2.

**Model:** sonnet, level medium. Muda um leitor que já existe, com regras bem definidas.
