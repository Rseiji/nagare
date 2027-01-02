# Calculadora no terminal

## Problema
Abrir o aplicativo de calculadora para uma conta rápida interrompe quem trabalha no terminal.

## O que entra
Um comando que recebe uma conta e mostra o resultado. Por exemplo, `python calc.py "2 + 3 * 4"` mostra `14`.

A conta aceita números inteiros ou com ponto decimal, os operadores `+`, `-`, `*` e `/`, parênteses, e o sinal de menos antes de um número ou de um parêntese. Os espaços entre eles são opcionais.

## O que fica de fora
Potência, funções, variáveis e modo interativo. Também ficam de fora contas com mais de 50 parênteses um dentro do outro.

## Critérios de aceite
1. `python calc.py "2 + 3 * 4"` mostra `14`, e `python calc.py "10 - 4 - 3"` mostra `3`: multiplicação e divisão vêm antes, e operadores iguais vão da esquerda para a direita.
2. `python calc.py "(2 + 3) * 4"` mostra `20`.
3. `python calc.py "-3 + 5"` mostra `2`, e `python calc.py "2 * -(1 + 2)"` mostra `-6`. Só vale um sinal de menos antes de cada número ou parêntese: `"5 - -2"` mostra `7`, e `"--3"` é uma conta inválida.
4. Um resultado inteiro aparece sem casas decimais: `"6 / 2"` mostra `3`. Os outros são arredondados para no máximo 6 casas, sem zeros no fim: `"1 / 3"` mostra `0.333333` e `"0.1 + 0.2"` mostra `0.3`. A conta é exata, e só o resultado mostrado é arredondado. Um empate se afasta do zero, e `-0` nunca aparece.
5. Em uma divisão por zero, como `"1 / 0"`, mostra `erro: divisão por zero` na saída de erro, nada na saída normal, e termina com código 1.
6. Em uma conta inválida, como `"2 +"`, `"2 $ 3"`, `"(1"`, `"1 2"` ou `""`, mostra `erro: conta inválida` na saída de erro, nada na saída normal, e termina com código 1. Isso vale também se ela tiver uma divisão por zero, como `"1 / 0 +"`. Um número com ponto tem dígitos antes e depois dele, então `".5"` e `"5."` são inválidas.
7. Sem nenhum argumento, ou com mais de um, mostra `uso: python calc.py "<conta>"` na saída de erro e termina com código 2.
8. Cada conta que termina sem erro é acrescentada ao arquivo `historico.txt`, na pasta onde o comando é executado, em uma linha como `2 + 3 * 4 = 14`.

## Tecnologia e limites
Python, só com a biblioteca padrão. O arquivo `calc.py` fica na raiz do repositório. A conta nunca pode ser executada como código Python.
