# Part 1: O comando mostra o total de cada categoria do arquivo inteiro

Em `gastos.py`, com as funções do design:

- `ler_valor`: segue a definição de número do critério 6 e devolve None para o resto.
- `ler_gastos`: usa o módulo `csv`, pula o cabeçalho e as linhas em branco, normaliza a categoria e devolve os gastos válidos e a contagem de linhas ignoradas.
- `somar(gastos, mes)`: soma por categoria com Decimal. Nesta parte, `mes` é sempre None.
- `formatar_valor` e `montar_resumo`: mostram as categorias na ordem do critério 1, o total e, se houver, a linha `linhas ignoradas: `. Sem nenhum gasto, só `Nenhum gasto.`
- `main`: lê o caminho com `argparse`, trata o arquivo que não existe e mostra o resumo.

Testes: crie `tests/test_gastos.py` com `unittest` para os critérios desta parte, e para os casos de borda de `ler_valor` e `formatar_valor`.

Fica para a parte 2: a opção `--mes`.

**Acceptance criteria**

1. Mostra uma linha por categoria, do maior total para o menor, e por último a linha `total: ` com a soma. Totais iguais ficam em ordem alfabética, e um acento não muda essa ordem: `água` vem antes de `bar`. Se dois nomes só diferirem por um acento, o sem acento vem antes.
2. Os totais aparecem com duas casas, vírgula nos centavos e ponto nos milhares, como `1.234,50`.
3. Categorias que só diferem por maiúsculas, ou por espaços no começo e no fim, são a mesma, e aparecem em minúsculas.
4. Uma categoria vazia, ou só com espaços, aparece como `sem categoria`.
5. Um valor negativo, como `-20,00`, é um estorno e diminui o total da categoria.
6. Uma linha é ignorada se não tiver exatamente quatro colunas, se a data não existir ou não estiver como AAAA-MM-DD, ou se o valor não for um número. Nesse caso, a última linha da saída, depois do total, é `linhas ignoradas: ` com a quantidade. Sem linhas ignoradas, ela não aparece. Linhas em branco, ou só com espaços, não contam. Em um número, a vírgula só vem antes dos centavos, com uma ou duas casas, e o ponto só separa os milhares: `1234,5` e `1.234,50` são números, e `12.50` não é.
8. Se não houver nenhum gasto para somar, mostra só `Nenhum gasto.`, mesmo que haja linhas ignoradas, e termina com código 0.
9. Se o arquivo não existir, mostra `erro: arquivo não encontrado` na saída de erro e termina com código 1.
10. Sem nenhum argumento, ou com uma opção que não existe, mostra como usar na saída de erro e termina com código 2. O texto dessa mensagem é livre.

**Model:** sonnet, level medium. Um módulo e nove critérios, com validação, soma e ordenação simples.

# Part 2: Com --mes, o comando soma só os gastos de um mês

Precisa da parte 1, que já lê, soma e mostra o arquivo inteiro.

Em `gastos.py`: `main` ganha a opção `--mes AAAA-MM` e passa o valor para `somar`, que filtra os gastos pela data antes de somar. O filtro fica só em `somar`, e não em `ler_gastos`, para que a contagem de linhas ignoradas continue valendo para o arquivo inteiro. Um `--mes` mal escrito não encontra nenhum gasto, e o comando mostra só `Nenhum gasto.`

Testes: acrescente em `tests/test_gastos.py` o critério 7, com linhas ruins dentro e fora do mês pedido, e um `--mes` mal escrito. Nada fica para depois.

**Acceptance criteria**

7. `python gastos.py gastos.csv --mes 2026-03` soma só os gastos daquele mês. As linhas ignoradas continuam sendo contadas no arquivo inteiro. Um `--mes` mal escrito, como `2026-3`, não encontra nenhum gasto.

**Model:** haiku, level simple. Uma opção e um filtro, em funções que já existem.
