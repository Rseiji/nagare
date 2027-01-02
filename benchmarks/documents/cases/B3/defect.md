# Com --mes, as linhas ignoradas de outros meses somem da contagem

## O que acontece
A linha `linhas ignoradas: ` deveria contar o arquivo inteiro, também com `--mes`, para avisar que há gastos que não foram lidos. Com `--mes`, ela só conta as linhas ruins cuja data começa com o mês pedido. Se não houver nenhuma, a linha nem aparece. Acontece sempre. Sem `--mes`, a contagem está certa.

## Como reproduzir
1. Criar `gastos.csv` com:

```
data,descricao,categoria,valor
2026-03-01,Mercado,alimentação,"100,00"
2026-02-10,Farmácia,saúde,abc
2026-02-30,Livro,lazer,"30,00"
```

2. Rodar `python gastos.py gastos.csv --mes 2026-03`. Ele mostra:

```
alimentação: 100,00
total: 100,00
```

As duas últimas linhas do arquivo são ruins: `abc` não é um número, e 30 de fevereiro não existe.

## O que não pode mudar
- O resultado sem `--mes`.
- Com `--mes`, só os gastos daquele mês entram nas somas. Ele também aceita um intervalo, como `--mes 2026-01:2026-03`, que soma os gastos dos três meses.
- Sem nenhum gasto para somar, o comando mostra só `Nenhum gasto.`, mesmo que haja linhas ignoradas.

## Critérios de aceite
1. Com o arquivo acima, `python gastos.py gastos.csv --mes 2026-03` mostra `alimentação: 100,00`, `total: 100,00` e `linhas ignoradas: 2`, nessa ordem, e termina com código 0.
2. Com o arquivo acima, `python gastos.py gastos.csv` continua mostrando as mesmas três linhas do critério 1.
3. Com o arquivo acima, `--mes 2026-02` continua mostrando só `Nenhum gasto.`
4. Com um arquivo que só tem a linha do Mercado, `--mes 2026-03` não mostra a linha `linhas ignoradas: `.
5. Com o arquivo acima, `--mes 2026-01:2026-03` continua mostrando `alimentação: 100,00` e `total: 100,00`, e passa a mostrar também `linhas ignoradas: 2`.

## Ambiente e limites
Python 3.12 no Linux, só com a biblioteca padrão.
