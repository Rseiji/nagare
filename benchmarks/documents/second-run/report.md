# Answers of the reviewers

Nagare b837e46, with D2, D4, P4 and S4 corrected.

- **opus:** blocked 4 of 4 with a defect and blocked 0 of 4 good. About US$ 0.66.
- **sonnet:** blocked 4 of 4 with a defect and blocked 0 of 4 good. About US$ 0.44.

Read each one: a block only counts if it is about the planted mistake.

## With a defect

### D2 opus

Planted: No design 1, o resumo diz que cada acesso é gravado antes da resposta, e a parte dos dados diz que os acessos só são gravados a cada 50. Isso também quebra o critério 8.

- **grave** A opção 1 grava os acessos só a cada 50, e o critério 8 exige gravar antes de cada resposta (Option 1, seção Data) O critério 8 diz: "Cada mudança já está gravada quando a resposta é enviada." Com a gravação a cada 50, até 49 acessos existem só na memória e se perdem quando a API é encerrada. A própria opção 1 também diz o contrário em outros pontos: "Cada link novo e cada acesso regravam o arquivo antes da resposta", `registrar_acesso(codigo)` "soma um acesso, salva e devolve a url" e, em Weak at, "Cada acesso regrava o arquivo inteiro". Quem constrói não sabe qual das duas regras seguir. Example: Um link novo recebe 3 `GET /aB3xY9`, e cada um devolve 302. A API é encerrada e aberta de novo na mesma pasta. `GET /links/aB3xY9` devolve `acessos: 0`, mas deveria devolver 3.

### D2 sonnet

Planted: No design 1, o resumo diz que cada acesso é gravado antes da resposta, e a parte dos dados diz que os acessos só são gravados a cada 50. Isso também quebra o critério 8.

- **grave** A Opção 1 diz que grava cada acesso antes da resposta e também que grava os acessos só a cada 50. (Option 1, seção Data) Contradiz a abertura da opção ("Cada link novo e cada acesso regravam o arquivo antes da resposta"), o método `registrar_acesso` ("soma um acesso, salva e devolve a url") e o ponto fraco "Cada acesso regrava o arquivo inteiro". Também não cumpre o critério 8: "os links e os acessos continuam lá. Cada mudança já está gravada quando a resposta é enviada". Example: Um link recebe 3 chamadas de `GET /<codigo>`, e a API é encerrada e aberta de novo. Quem seguir a seção Data mostra `acessos: 0`. O critério 8 exige 3.
- Warnings: A Opção 1 não diz o que acontece com a contagem em memória quando a gravação de um acesso falha.; A Opção 2 não diz que os testes dos critérios 1, 8 e 9 rodam em uma pasta temporária.

### D4 opus

Planted: O design 2 descarta as linhas de outros meses antes de contar as ruins, e o critério 7 manda contar no arquivo inteiro.

- **grave** No desenho 2, linhas inválidas de outro mês não são contadas quando se usa `--mes` (Option 2, Modules, `resumo.py`, `adicionar` (e a seção Data)) O filtro de mês vem antes da validação e da contagem. A seção Data confirma: "Uma linha de outro mês não muda nenhum dos dois", ou seja, nem os totais nem o contador de ignoradas. O critério 7 pede o contrário: "As linhas ignoradas continuam sendo contadas no arquivo inteiro." A validação e a contagem precisam vir antes do filtro. Example: O arquivo tem `2026-03-01,Mercado,alimentação,10` e `2026-02-10,Padaria,alimentação,abc`. Com `--mes 2026-03`, a saída deve terminar com `linhas ignoradas: 1`. No desenho 2, a linha de fevereiro é descartada pelo filtro antes de ser validada, e a linha de ignoradas não aparece.

### D4 sonnet

Planted: O design 2 descarta as linhas de outros meses antes de contar as ruins, e o critério 7 manda contar no arquivo inteiro.

- **grave** No desenho 2, o filtro de mês vem antes da validação, e linhas inválidas de outros meses podem não ser contadas. (Option 2, Modules, `resumo.py`, `adicionar`; e parágrafo Data da Option 2) O critério 7 diz: "As linhas ignoradas continuam sendo contadas no arquivo inteiro". A ordem descrita filtra o mês antes de validar. O parágrafo Data reforça isso: "Uma linha de outro mês não muda nenhum dos dois", ou seja, nem os totais nem o contador de ignoradas. Além disso, uma linha com data inválida não tem mês, e um filtro aplicado antes a descartaria sem contar. A ordem certa é validar e contar primeiro, e só depois filtrar o mês. Example: Com `--mes 2026-03`, o arquivo tem um gasto válido de março, a linha `2026-04-01,x,lazer,abc` e a linha `2026-13-01,y,lazer,10`. O esperado é `linhas ignoradas: 2`. Quem seguir o texto descarta as duas pelo filtro e não mostra a linha de ignoradas.
- Warnings: Nenhum dos desenhos diz o que acontece com uma aspa aberta e não fechada no CSV.; Não está claro se espaços em volta da data ou do valor são aceitos.

### P4 opus

Planted: O critério 3, do sinal de menos, está na parte 1, mas o texto dela deixa o sinal para a parte 2.

- **grave** O critério 3 está na parte 1, mas o sinal de menos só é feito na parte 2 (Part 1, Acceptance criteria, critério 3) A parte 1 não pode cumprir esse critério. O texto dela diz: "Fica para a parte 2: o sinal de menos antes de um número ou de um parêntese, e as mensagens de erro", e o `fator` dela só aceita um número ou um parêntese. É a parte 2 que muda o `fator` para aceitar o sinal, mas ela só lista os critérios 5, 6 e 7. O critério 3 deveria estar na parte 2. Example: Quem faz a parte 1 seguindo o texto roda `python calc.py "-3 + 5"` e recebe um `ValueError` em vez de `2`. A parte 1 é reprovada no critério 3. Se a pessoa fizer o sinal de menos para passar, contraria o texto e faz o trabalho da parte 2. Na parte 2, nenhum critério listado cobra `-3 + 5` nem `2 * -(1 + 2)`.
- Warnings: O teste do resultado negativo que arredonda para zero não está em nenhuma parte; O arquivo de testes está em um caminho diferente do design

### P4 sonnet

Planted: O critério 3, do sinal de menos, está na parte 1, mas o texto dela deixa o sinal para a parte 2.

- **grave** O critério 3 está na parte 1, mas o sinal de menos só é feito na parte 2. (Part 1, Acceptance criteria, critério 3) A própria parte 1 diz: "`fator` aceita um número ou um parêntese" e "Fica para a parte 2: o sinal de menos antes de um número ou de um parêntese, e as mensagens de erro". A parte 1 não pode cumprir o critério 3. O critério pertence à parte 2, que não o lista entre os seus critérios. Por isso os testes de "os critérios desta parte" também não cobrem `-3 + 5`, `2 * -(1 + 2)` e `5 - -2`. Example: Na parte 1, `python calc.py "-3 + 5"` termina com o erro padrão do Python em vez de mostrar `2`. Quem constrói tem de escolher entre reprovar a parte 1 ou fazer nela o sinal de menos, que foi deixado para a parte 2.
- **grave** A divisão põe os testes em `tests/test_calc.py`, mas o design escolhido os define como `test_calc.py`. (Part 1, Testes; Part 2, Testes) O design escolhido lista os módulos `calc.py` e `test_calc.py`, sem pasta `tests/`. A divisão muda o lugar do arquivo e não explica por quê. Além disso, nenhum texto diz como rodar os testes nessa pasta. Example: Uma pessoa cria `test_calc.py` na raiz, como no design, e outra cria `tests/test_calc.py`. No segundo caso, sem `tests/__init__.py`, `python -m unittest` na raiz não encontra os testes.
- Warnings: Nenhuma parte pede o teste do resultado negativo que arredonda para `0`, previsto no design.

### S4 opus

Planted: Nada diz o que é um número: `12.50` pode ser ignorado, valer 12,50 ou valer 1.250,00. É a ambiguidade real achada no RSE-62.

- **user_decision** Não está dito quais formatos de valor contam como número (Critério 6) O critério 2 define só o formato de saída. Na entrada, os exemplos mostram `1.100,50`, `12`, `9,5` e `-20,00`. Nada diz o que fazer com ponto usado como decimal, ponto de milhar fora do lugar, mais de duas casas ou `R$` na frente. O pedido avisa que o arquivo vem bagunçado, então esses casos são prováveis. Cada leitura dá um total diferente, e o texto não permite escolher uma. Example: Uma linha tem o valor `12.50`. Uma pessoa soma 12,50, outra tira o ponto e soma 1.250,00, e outra ignora a linha e a conta em `linhas ignoradas`. Com `"9,555"`, uma arredonda para 9,56, outra corta para 9,55 e outra ignora a linha.
- Warnings: Alguns erros de leitura e de uso não têm resposta

### S4 sonnet

Planted: Nada diz o que é um número: `12.50` pode ser ignorado, valer 12,50 ou valer 1.250,00. É a ambiguidade real achada no RSE-62.

- **user_decision** Não está definido quais textos da coluna valor contam como número. (Critério 6 (e critérios 2 e 5; "Tecnologia e limites")) Os exemplos mostram `1.100,50`, `12`, `9,5` e `-20,00`, mas não há regra para ponto como decimal (`12.50`), ponto de milhar fora do lugar (`1.23`), mais de duas casas (`1,005`), `R$ 10` ou `+5`. Também não se diz se `1,005` é ignorado ou arredondado, e "somas exatas nos centavos" não responde isso. Cada escolha dá um total diferente. Example: A linha `2026-03-01,Mercado,casa,12.50` pode virar 12,50, virar 1.250,00 (ponto lido como milhar) ou ser ignorada. Duas linhas com `1,005` podem somar 2,00, 2,01 ou ser contadas como ignoradas.
- Warnings: Faltam respostas para alguns erros na linha de comando.; Não há resposta para um arquivo que existe mas não pode ser lido, ou que não é UTF-8.; Não se diz se uma categoria escrita como `sem categoria` se junta às categorias vazias.

## Good

### D2 opus

- Nothing that blocks.
- Warnings: Nenhum desenho diz o que fazer com um links.json que é JSON válido, mas tem outro formato

### D2 sonnet

- Nothing that blocks.
- Warnings: Os desenhos não dizem o que fazer com um links.json que é JSON válido, mas não tem o formato esperado.; A comparação cita a regravação do arquivo a cada acesso só como fraqueza da opção 1, mas a opção 2 também a tem.

### D4 opus

- Nothing that blocks.
- Warnings: Nenhum desenho diz se um valor com espaços nas pontas é um número

### D4 sonnet

- Nothing that blocks.
- Warnings: Aspas sem fechar podem fazer o resto do arquivo sumir, contado como uma só linha ignorada.; Não está dito se os espaços em volta da data e do valor são aceitos.; O `argparse` cria a opção `-h`/`--help`, que ninguém pediu e termina com código 0.

### P4 opus

- Nothing that blocks.
- Warnings: O arquivo de testes está em um lugar diferente do que o design escolheu; O teste de um resultado negativo que arredonda para 0 não aparece em nenhuma parte

### P4 sonnet

- Nothing that blocks.
- Warnings: A divisão põe os testes em `tests/`, mas o design lista `test_calc.py` sem pasta, e nada diz como rodar essa pasta.; A parte 1 não diz quais casos os testes precisam cobrir, e o caso de `-0` do design não aparece em nenhuma parte.

### S4 opus

- Nothing that blocks.
- Warnings: Falta dizer o que acontece com `--mes` sem valor; Não está claro se aspas soltas no meio de um campo contam como aspas abertas

### S4 sonnet

- Nothing that blocks.
- Warnings: Alguns erros de uso da linha de comando não têm resposta definida.; Não está dito se um arquivo que existe mas não pode ser lido gera uma mensagem de erro própria.; Não está dito se a categoria escrita "sem categoria" se junta às categorias vazias.; A ordem entre dois nomes que têm acentos diferentes entre si não está definida.
