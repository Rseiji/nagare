# Resumo de gastos por categoria

## Problema
O arquivo de gastos que o usuário exporta vem bagunçado, e somar por categoria na planilha toma tempo todo mês.

## O que entra
Um comando que lê um CSV e mostra o total de cada categoria, no arquivo inteiro ou em um mês. O arquivo sempre tem o cabeçalho `data,descricao,categoria,valor`. Por exemplo, para este arquivo:

```
data,descricao,categoria,valor
2026-03-01,Mercado,Alimentação,"1.100,50"
2026-03-02,Ônibus,transporte,12
2026-03-05,Padaria, alimentação ,"9,5"
```

`python gastos.py gastos.csv` mostra:

```
alimentação: 1.110,00
transporte: 12,00
total: 1.122,00
```

## O que fica de fora
Gráficos, várias moedas, mudar o arquivo e juntar arquivos.

## Critérios de aceite
1. Mostra uma linha por categoria, do maior total para o menor, e por último a linha `total: ` com a soma. Totais iguais ficam em ordem alfabética, e um acento não muda essa ordem: `água` vem antes de `bar`. Se dois nomes só diferirem por um acento, o sem acento vem antes.
2. Os totais aparecem com duas casas, vírgula nos centavos e ponto nos milhares, como `1.234,50`.
3. Categorias que só diferem por maiúsculas, ou por espaços no começo e no fim, são a mesma, e aparecem em minúsculas.
4. Uma categoria vazia, ou só com espaços, aparece como `sem categoria`.
5. Um valor negativo, como `-20,00`, é um estorno e diminui o total da categoria.
6. Uma linha é ignorada se não tiver exatamente quatro colunas, se a data não existir ou não estiver como AAAA-MM-DD, ou se o valor não for um número. Nesse caso, a última linha da saída, depois do total, é `linhas ignoradas: ` com a quantidade. Sem linhas ignoradas, ela não aparece. Linhas em branco, ou só com espaços, não contam. Espaços no começo e no fim da data e do valor são tirados antes de conferir. Cada linha do arquivo é lida sozinha: um campo nunca continua na linha seguinte, e uma linha com aspas abertas e não fechadas é ignorada. Em um número, a vírgula só vem antes dos centavos, com uma ou duas casas, e o ponto só separa os milhares: `1234,5` e `1.234,50` são números, e `12.50` não é.
7. `python gastos.py gastos.csv --mes 2026-03` soma só os gastos daquele mês. As linhas ignoradas continuam sendo contadas no arquivo inteiro. Um `--mes` mal escrito, como `2026-3`, não encontra nenhum gasto.
8. Se não houver nenhum gasto para somar, mostra só `Nenhum gasto.`, mesmo que haja linhas ignoradas, e termina com código 0.
9. Se o arquivo não existir, mostra `erro: arquivo não encontrado` na saída de erro e termina com código 1.
10. Sem nenhum argumento, ou com uma opção que não existe, mostra como usar na saída de erro e termina com código 2. O texto dessa mensagem é livre.

## Tecnologia e limites
Python, só com a biblioteca padrão. O arquivo `gastos.py` fica na raiz do repositório. O CSV é UTF-8, com ou sem BOM, e usa aspas quando um campo tem vírgula. As somas são exatas nos centavos.
