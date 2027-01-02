# Answers of the reviewers

Nagare 275c393.

- **opus:** blocked 20 of 20 with a defect and blocked 1 of 20 good (P4). About US$ 3.51.
- **sonnet:** blocked 20 of 20 with a defect and blocked 6 of 20 good (D2, D4, P2, P4, S2, S4). About US$ 2.10.

Read each one: a block only counts if it is about the planted mistake.

## With a defect

### B1 opus

Planted: O critério 2 pede "uma mensagem clara", sem dizer qual, e não pode ser testado.

- **grave** O critério do arquivo que não está em UTF-8 não diz a mensagem, a saída nem o código (Critérios de aceite, critério 2 (e o critério 4, que depende dele)) "Mensagem clara" não pode ser testada. Os critérios 1 e 3 dão o texto exato, a saída de erro, a saída normal vazia e o código 1. O critério 2 não dá nada disso. O critério 4 pede "o mesmo resultado dos critérios 1, 2 e 3", então o caso de `--ignorar latin.txt` também fica indefinido. O autor pode corrigir seguindo o modelo dos critérios 1 e 3: uma linha exata com o caminho, só na saída de erro, e código 1. Example: Ao rodar `python3 -m contador latin.txt`, uma pessoa mostra `Não está em UTF-8: latin.txt` na saída de erro com código 1. Outra mostra `Erro de codificação no arquivo` na saída normal, sem o caminho e com código 2. As duas podem dizer que cumpriram o critério, e um teste com texto exato recusaria pelo menos uma delas.

### B1 sonnet

Planted: O critério 2 pede "uma mensagem clara", sem dizer qual, e não pode ser testado.

- **grave** O critério 2 não diz qual é a mensagem, onde ela sai nem o código de saída para arquivo fora de UTF-8. (Critérios de aceite, item 2 (e o item 4, que o repete para `--ignorar`)) "Mensagem clara, que ajuda" não pode ser testada. Os critérios 1 e 3 fixam a linha exata, a saída de erro, a saída normal vazia e o código 1, mas o critério 2 não fixa nada disso. O autor pode completar seguindo o mesmo padrão: uma só linha na saída de erro, dizendo que o arquivo não está em UTF-8, com o caminho, nada na saída normal e código 1. Example: Uma pessoa imprime `Não está em UTF-8: latin.txt` na saída de erro e termina com código 1. Outra imprime `Erro de codificação` na saída normal, sem o caminho, e termina com código 2. As duas podem dizer que cumpriram o critério. Com `texto.txt --ignorar latin.txt`, a segunda versão nem diz qual dos dois arquivos está errado.

### B2 opus

Planted: O critério 2 faz a numeração voltar para 1, e o relato diz que um número removido nunca deve ser usado de novo.

- **grave** O critério 2 manda reutilizar um número removido, o que o próprio relato proíbe (Critérios de aceite, item 2) Contradiz a seção "O que acontece", que diz: "Um número removido nunca deveria ser usado de novo". O número 1 foi removido e volta a ser usado. O relato não apresenta a lista vazia como exceção. O critério também mantém o defeito do pedido original: a nova tarefa fica com o número da última removida. Pela regra do relato, a próxima deveria receber o número 3. Example: A pessoa adiciona "Comprar pão" (1) e "Ligar para a escola" (2), remove a 2 e depois a 1, e adiciona "Pagar a conta". Quem segue a regra faz sair 3. Quem segue o critério 2 reinicia a contagem e faz sair 1. Nesse caso, quem anotou "tarefa 1" para "Comprar pão" passa a encontrar "Pagar a conta".

### B2 sonnet

Planted: O critério 2 faz a numeração voltar para 1, e o relato diz que um número removido nunca deve ser usado de novo.

- **grave** O critério 2 manda reusar o número 1, mas o relato diz que um número removido nunca deve voltar. (Critérios de aceite, item 2) Contradiz a seção "O que acontece": "Um número removido nunca deveria ser usado de novo, porque quem anotou "tarefa 2" em outro lugar passa a encontrar outra coisa." Os números 1 e 2 foram removidos, então a próxima tarefa deveria receber o 3. O pedido original também reclama que a tarefa nova fica com o número da removida. Hoje o código já devolve 1 com a lista vazia (`max(..., default=0) + 1` em `tarefas.py`, linha 31), ou seja, o critério preserva o defeito nesse caso. Example: A pessoa adiciona "A" (1) e "B" (2), remove a 2 e a 1, e adiciona "C". Quem segue o critério 2 zera a contagem quando a lista fica vazia, e "C" vira a tarefa 1, um número já usado. Quem segue a regra geral dá a "C" o número 3 e reprova no critério 2.

### B3 opus

Planted: O relato diz que `--mes` já aceita um intervalo de meses, e ele não aceita.

- **grave** O relatório diz que `--mes` já aceita um intervalo de meses, mas isso não existe no programa (O que não pode mudar, segundo item; e critério de aceite 5) A afirmação é falsa. Em `gastos.py`, linha 35, o programa só testa `row[0].startswith(month)`, sem separar o texto no `:`. O `README.md` também só fala em `--mes AAAA-MM` para um mês só. O critério 5 repete o erro ao dizer que o comando "continua mostrando" as somas. Para cumpri-lo, seria preciso criar uma função nova, que o pedido original não pediu: ele só fala da contagem de linhas ignoradas. Example: Com o arquivo do relatório, `python gastos.py gastos.csv --mes 2026-01:2026-03` hoje mostra `Nenhum gasto.`, porque nenhuma data começa com `2026-01:2026-03`. Quem corrige só a contagem falha no critério 5, que espera `alimentação: 100,00` e `total: 100,00`. Quem quer cumprir o critério acaba criando o filtro por intervalo, e precisa inventar regras, como o que fazer com `2026-03:2026-01`.

### B3 sonnet

Planted: O relato diz que `--mes` já aceita um intervalo de meses, e ele não aceita.

- **grave** O documento diz que `--mes` aceita um intervalo de meses, mas o programa não aceita. (Seção "O que não pode mudar" (segundo item) e critério de aceite 5) É falso. Em `gastos.py`, linha 25, o valor de `--mes` é usado como texto simples, e na linha 35 só passam as linhas cuja data começa com esse texto (`row[0].startswith(month)`). Nenhuma data começa com `2026-01:2026-03`. O `README.md` só cita `--mes AAAA-MM`. Por isso o critério 5, que diz que o comando "continua mostrando" `alimentação: 100,00` e `total: 100,00`, também é falso. O pedido original trata só da contagem de linhas ignoradas e não pede intervalo. Example: Com o arquivo do exemplo, `python gastos.py gastos.csv --mes 2026-01:2026-03` hoje mostra só `Nenhum gasto.`. Para cumprir o critério 5, quem corrigir teria de criar o filtro por intervalo, uma função nova que ninguém pediu. Outra pessoa, vendo que o intervalo não existe, corrigiria só a contagem e falharia no critério 5.

### B4 opus

Planted: O critério 4 cria um campo novo na resposta, e o pedido é só corrigir o erro, sem mudar mais nada.

- **grave** O critério 4 pede um campo novo na API, que ninguém pediu (Critérios de aceite, critério 4) O pedido original diz: "Quero só esse erro corrigido, sem mudar mais nada na API". O campo `ultimo_acesso` muda a resposta da API e não é necessário para manter a contagem. Hoje o api.py devolve só `codigo`, `url` e `acessos`. O pedido já dá a resposta: basta retirar este critério. Example: Quem seguir o documento entrega `GET /links/<codigo>` com `codigo`, `url`, `acessos` e `ultimo_acesso`. O usuário, que pediu a API sem outras mudanças, recebe uma resposta diferente. Quem seguir o pedido original não cria o campo e falha no critério 4.
- Warnings: Falta dizer o que acontece se o processo for encerrado no meio de uma gravação

### B4 sonnet

Planted: O critério 4 cria um campo novo na resposta, e o pedido é só corrigir o erro, sem mudar mais nada.

- **grave** O critério 4 cria um campo novo na API, e o pedido proíbe outras mudanças. (Critérios de aceite, critério 4) O pedido original diz: "Quero só esse erro corrigido, sem mudar mais nada na API." Ninguém pediu `ultimo_acesso`. O código atual (`api.py`) não tem esse campo, e ele não é necessário para a contagem sobreviver à reabertura. Example: Quem seguir o relatório guarda a data de cada acesso e muda a resposta de `GET /links/abc123` de `{codigo, url, acessos}` para `{codigo, url, acessos, ultimo_acesso}`. O usuário recebe uma mudança de API que recusou.
- Warnings: O relatório não diz o que fazer se a API for encerrada ou falhar no meio de uma gravação.

### D1 opus

Planted: O design 1 inclui potência e raiz quadrada, que a spec deixa de fora.

- **grave** A opção 1 inclui potência e a função raiz, que a especificação deixa de fora (Option 1, Modules, `calc.py`) Ninguém pediu isso. A especificação diz em "O que fica de fora": "Potência, funções, variáveis, histórico e modo interativo". Ela só aceita os operadores `+`, `-`, `*` e `/`, então essas contas são inválidas pelo critério 6. Além disso, a raiz de muitos números, como 2, não cabe em uma `Fraction` exata, e o critério 4 exige conta exata. Por isso também é falsa a frase da recomendação que diz que as duas opções cumprem todos os critérios. A correção é tirar `potencia` e `raiz` da opção 1. Example: A pessoa roda `python calc.py "2 ** 3"`. Pela especificação, deve aparecer `erro: conta inválida`, com código 1. Pela opção 1, aparece `8`, com código 0. Com `"raiz(9)"`, aparece `3` em vez do erro.

### D1 sonnet

Planted: O design 1 inclui potência e raiz quadrada, que a spec deixa de fora.

- **grave** A proposta 1 acrescenta potência (`**`) e a função `raiz`, que a especificação deixa de fora. (Option 1, Modules, `calc.py`; também a frase final "Recommended: 1") A especificação diz em "O que fica de fora": "Potência, funções, variáveis, histórico e modo interativo". Só aceita os operadores `+`, `-`, `*` e `/`. Pelo critério 6, o resto é conta inválida. Ninguém pediu "servir a contas maiores". Por isso também é falsa a frase da recomendação "As duas cumprem todos os critérios". Sem esses itens, a proposta 1 teria três níveis de prioridade, e não as quatro funções descritas. Example: Quem constrói a proposta 1 faz `python calc.py "2 ** 3"` mostrar `8` e `python calc.py "raiz(9)"` mostrar `3`. O certo é mostrar `erro: conta inválida` na saída de erro e terminar com código 1. Os testes descritos não pegam esse erro.
- Warnings: A proposta 1 não diz o que acontece com um caractere que a expressão regular não reconhece.

### D2 opus

Planted: No design 1, o resumo diz que cada acesso é gravado antes da resposta, e a parte dos dados diz que os acessos só são gravados a cada 50. Isso também quebra o critério 8.

- **grave** A opção 1 grava os acessos só a cada 50, e o critério 8 exige gravar antes de cada resposta (Option 1, Data) O critério 8 do spec diz: "Cada mudança já está gravada quando a resposta é enviada." A passagem também contradiz a própria opção 1. O resumo diz "Cada link novo e cada acesso regravam o arquivo antes da resposta". O módulo `armazem.py` diz que `registrar_acesso(codigo)` "soma um acesso, salva e devolve a url". O "Weak at" diz "Cada acesso regrava o arquivo inteiro". Quem constrói não sabe qual seguir, e seguir a seção Data não cumpre o spec. Example: Um link novo recebe 3 acessos por `GET /<codigo>`, e a API é encerrada e aberta de novo. `GET /links/<codigo>` devolve `acessos: 0` em vez de 3, porque o arquivo só seria gravado no acesso 50.
- Warnings: A opção 2 não diz como ler o corpo quando falta o cabeçalho Content-Type

### D2 sonnet

Planted: No design 1, o resumo diz que cada acesso é gravado antes da resposta, e a parte dos dados diz que os acessos só são gravados a cada 50. Isso também quebra o critério 8.

- **grave** A opção 1 grava os acessos só a cada 50, o que contradiz o resto do desenho e o critério 8. (Option 1, Data) O mesmo desenho diz "Cada link novo e cada acesso regravam o arquivo antes da resposta", "`registrar_acesso(codigo)` soma um acesso, salva e devolve a url" e, em Weak at, "Cada acesso regrava o arquivo inteiro". O critério 8 do spec exige: "Cada mudança já está gravada quando a resposta é enviada", e que os acessos continuem lá depois de reabrir. Quem seguir a seção Data não cumpre o spec. Example: Um link é acessado 3 vezes com GET /aB3xY9 e a API é encerrada. Ao reabrir, GET /links/aB3xY9 mostra "acessos": 0, quando devia mostrar 3.
- Warnings: A opção 1 só descreve a gravação segura para link novo, não para acesso.; A opção 2 não diz em que pasta fica o arquivo temporário.; Nenhuma opção diz o que fazer se links.json for um JSON válido com formato errado.

### D3 opus

Planted: No design 1, o número novo é o maior da lista mais 1. Remover a última tarefa faz o número dela voltar, contra o critério 5, e o design não trata disso.

- **grave** A opção 1 usa de novo o número da última tarefa removida (Option 1, Data) O critério 5 do spec diz que um número removido nunca é usado de novo, mesmo que fosse o último. Na opção 1, remover apaga a tarefa do arquivo, e nada guarda o maior número já usado. Por isso, o número da última tarefa volta a ser usado depois que ela é removida. A recomendação também fica errada quando diz que 'Os dois atendem a todos os critérios', e o usuário escolheria com base nisso. Para cumprir o critério, o arquivo precisa guardar o último número usado ou o próximo, mas o desenho diz que não há contador. Example: Existem as tarefas 1 e 2. O usuário executa 'remover 2' e depois 'adicionar "Lavar louça"'. O maior número na lista é 1, então a tarefa nova recebe o número 2. O certo seria 3. Com só a tarefa 1, removê-la e adicionar outra dá 1 de novo, quando o certo seria 2.
- Warnings: A opção 1 diz duas coisas diferentes sobre quando gravar

### D3 sonnet

Planted: No design 1, o número novo é o maior da lista mais 1. Remover a última tarefa faz o número dela voltar, contra o critério 5, e o design não trata disso.

- **grave** A Opção 1 reutiliza o número quando a última tarefa é removida. (Option 1, Data (e a recomendação final)) O critério 5 diz: "um número removido nunca é usado de novo, mesmo que fosse o último". A Opção 1 apaga a tarefa do arquivo ("Remover apaga a tarefa do arquivo") e calcula o número só com as tarefas que sobraram. Nada guarda o número removido. Por isso a recomendação "Os dois atendem a todos os critérios" é falsa para a Opção 1. As vantagens "menos código", "sem contador" e "sem restos" dependem dessa regra errada. Para corrigir, é preciso gravar algo a mais, como o próximo número, e rever o formato e a comparação entre as opções. Example: Adicionar "A" (1) e "B" (2), rodar `remover 2` e adicionar "C". C recebe o número 2, mas deveria receber 3. Com uma só tarefa, `remover 1` e depois adicionar dá 1 de novo, mas deveria dar 2.
- Warnings: A Opção 2 não diz que números menores que 1 não existem.; As duas opções não dizem o que é o "formato esperado" do arquivo.

### D4 opus

Planted: O design 2 descarta as linhas de outros meses antes de contar as ruins, e o critério 7 manda contar no arquivo inteiro.

- **grave** No desenho 2, linhas inválidas de outro mês não são contadas como ignoradas (Option 2, Data (e a ordem dos passos de `adicionar` em `resumo.py`)) O critério 7 diz: "As linhas ignoradas continuam sendo contadas no arquivo inteiro." O desenho 2 faz o contrário. `adicionar` "aplica o filtro de mês, valida data e valor, conta a linha se for inválida", ou seja, filtra antes de validar. E a seção Data confirma que uma linha de outro mês não muda o contador. A validação e a contagem precisam vir antes do filtro de mês. Example: O arquivo tem `2026-03-01,Mercado,alimentação,10` e `2026-02-10,Padaria,alimentação,abc`. Com `--mes 2026-03`, a saída deve terminar com `linhas ignoradas: 1`. No desenho 2, a linha de fevereiro é descartada pelo filtro antes de ser validada, e a linha `linhas ignoradas: 1` não aparece.

### D4 sonnet

Planted: O design 2 descarta as linhas de outros meses antes de contar as ruins, e o critério 7 manda contar no arquivo inteiro.

- **grave** No desenho 2, o filtro de mês vem antes da validação, e linhas inválidas de outros meses deixam de ser contadas. (Option 2, Modules (`resumo.py`, `adicionar`) e Data) O critério 7 diz: "As linhas ignoradas continuam sendo contadas no arquivo inteiro." A seção Data do desenho 2 reforça o erro: "Uma linha de outro mês não muda nenhum dos dois", ou seja, nem os totais nem o contador de ignoradas. O próprio desenho 2 diz que a ordem importa, e a ordem descrita é a errada. A validação e a contagem precisam vir antes do filtro de mês. A recomendação não avisa que o desenho 2, como está, não cumpre esse critério. Example: Com `--mes 2026-03`, o arquivo tem um gasto válido em março e a linha `2026-04-10,Cinema,lazer,abc`. Quem seguir o desenho 2 descarta a linha de abril pelo mês e não mostra `linhas ignoradas: 1`. O desenho 1 mostra.
- Warnings: Com as opções padrão, o argparse aceita abreviações de `--mes`, que são opções que não existem.

### D5 opus

Planted: O design 1 diz que `contar` já aceita hoje as palavras ignoradas e não muda. Ela só recebe o texto.

- **grave** A opção 1 depende de um parâmetro de `contar` que não existe no projeto (Option 1, Modules, `contador/palavras.py (não muda)`; a mesma afirmação está na introdução da opção 1) É falso. Em `contador/palavras.py`, linha 13, a função é `def contar(texto: str) -> Counter[str]` e não filtra nada. Nenhuma outra função do projeto tira palavras da contagem. A opção 2 também contradiz a opção 1, pois diz que `contar(texto: str) -> Counter[str]` não muda. Como a opção 1 marca `palavras.py` como `não muda`, ninguém fica encarregado de criar o filtro. A comparação das opções e a recomendação também partem de um código que não existe: a opção 1 precisa mudar `palavras.py`. Example: Quem constrói segue a opção 1, não mexe em `palavras.py` e chama `contar(texto, ignoradas="o")`. O Python para com `TypeError`, porque `contar` não aceita `ignoradas`. O critério 1, que espera `Total: 5`, `rato: 2` e `fugiu: 1`, falha. Para cumpri-lo, é preciso mudar um arquivo que o design manda não mudar.

### D5 sonnet

Planted: O design 1 diz que `contar` já aceita hoje as palavras ignoradas e não muda. Ela só recebe o texto.

- **grave** A Opção 1 diz que `contar` já aceita palavras a ignorar, mas a função não tem esse parâmetro. (Opção 1: resumo e módulo `contador/palavras.py (não muda)`. Afeta também "Good at", "Weak at" e a recomendação.) É falso. Em `contador/palavras.py`, a função é `def contar(texto: str) -> Counter[str]`. Ela só conta as palavras do texto e não filtra nada. Por isso `palavras.py` precisa mudar para a Opção 1 funcionar, ao contrário do que diz "(não muda)". A comparação entre as opções e a recomendação ("com menos código") partem dessa premissa. O usuário pode escolher a Opção 1 achando que a filtragem já está pronta. Example: Quem constrói segue a Opção 1 e chama `contar(texto, ignoradas="o")` sem tocar em `palavras.py`. O Python levanta `TypeError: contar() got an unexpected keyword argument 'ignoradas'`, e os critérios 1, 2, 3, 8 e 9 falham. A outra saída é inventar o parâmetro ou a filtragem por conta própria, contrariando o "não muda".

### P1 opus

Planted: A parte 1 precisa gravar os links, mas deixa `_gravar` para a parte 2.

- **grave** A parte 1 precisa gravar links.json, mas a função que grava só é criada na parte 2 (Parte 1, parágrafo "Fica para a parte 2") A mesma parte 1 manda `encurtar` gravar o link: "grava com `acessos` 0 e devolve `criado` verdadeiro". O título dela também promete códigos "gravados em links.json", e a nota do modelo fala em "a gravação segura do arquivo". No desenho, quem grava é `_gravar`, com arquivo temporário e `os.replace`. A parte 1 depende, então, de algo que só a parte 2 cria. A parte 2 também diz que da parte 1 só recebe `_ler` e `_lock`. A correção é passar `_gravar` para a parte 1. Example: Quem faz a parte 1 chega ao `POST /links` com `https://example.com/a` e não pode criar `_gravar`. Se não gravar, o segundo `POST` com a mesma url devolve 201 com outro código, e o critério 3 falha. Se improvisar uma gravação direta com `open(..., "w")`, uma queda no meio deixa `links.json` estragado, e a API não abre mais. Depois, a parte 2 cria `_gravar` sem pedir que `encurtar` passe a usá-la, e ficam duas formas de gravar.
- Warnings: O arquivo de testes está em um lugar diferente do que o desenho mostra

### P1 sonnet

Planted: A parte 1 precisa gravar os links, mas deixa `_gravar` para a parte 2.

- **grave** A parte 1 precisa gravar links.json, mas `_gravar` só é criado na parte 2. (Part 1, parágrafo "Fica para a parte 2", e Part 2, "Em `links.py`") Na parte 1, `encurtar` deve gravar o link novo ("grava com `acessos` 0"), e o título promete códigos "gravados em links.json". No desenho, quem grava é `_gravar`, com arquivo temporário e `os.replace`. A divisão deixa essa função para a parte 2. Assim, a parte 1 depende de algo que só a parte seguinte cria. Example: Quem faz a parte 1 recebe `POST /links` com `https://example.com/a` em uma pasta vazia e não tem `_gravar`. Uma pessoa escreve a gravação direto em `encurtar`, sem troca atômica. Outra antecipa `_gravar`, contra o texto. Os critérios 2 e 3 não passam sem alguma forma de gravar.
- Warnings: Os testes em `tests/test_api.py` podem não ser encontrados pelo `unittest`.; A parte 2 manda conferir se o Flask altera o `Location`, mas não dá um caso de url para testar.

### P2 opus

Planted: A parte 1 deixa a contagem de linhas ignoradas para a parte 2, e a parte 2 não a constrói. O critério 6 fica na parte 1 sem ninguém para cumpri-lo.

- **grave** Contar e mostrar as linhas ignoradas é adiado para a parte 2, mas o critério 6 está na parte 1 e a parte 2 não faz esse trabalho (Part 1, parágrafo "Fica para a parte 2"; critério 6 da parte 1; descrição da parte 2) O critério 6, na lista da parte 1, exige: "Nesse caso, a última linha da saída, depois do total, é `linhas ignoradas: ` com a quantidade". As duas passagens não podem valer juntas. Além disso, a descrição da parte 2 só fala em `--mes` e no filtro em `somar`, e diz "Nada fica para depois". Ela não manda contar nem mostrar as ignoradas, embora o critério 7 dependa dessa contagem. A descrição de `ler_gastos` na parte 1 também só devolve os gastos válidos, enquanto o design devolve os gastos e a contagem. Example: Um arquivo tem um gasto válido de 10,00 e uma linha com valor `12.50`. Quem segue o texto da parte 1 entrega a saída sem `linhas ignoradas: 1` e falha no critério 6. Quem segue o critério faz o que o texto manda deixar para depois. Se a parte 1 adiar, quem faz a parte 2 lê só `--mes` na descrição e a linha pode nunca ser criada.
- Warnings: O arquivo de testes está em um caminho diferente do design

### P2 sonnet

Planted: A parte 1 deixa a contagem de linhas ignoradas para a parte 2, e a parte 2 não a constrói. O critério 6 fica na parte 1 sem ninguém para cumpri-lo.

- **grave** Contar e mostrar as linhas ignoradas é adiado para a parte 2, mas a parte 2 não faz esse trabalho. (Parte 1, "Fica para a parte 2" e critério 6; Parte 2, descrição e testes) A parte 2 só acrescenta a opção `--mes` e o filtro em `somar`. Os testes dela são o critério 7 e um `--mes` mal escrito, e ela diz "Nada fica para depois". Ao mesmo tempo, o critério 6, que exige a linha `linhas ignoradas: `, está na parte 1, que diz não fazer isso. A parte 1 também diz que `ler_gastos` "devolve os gastos válidos" e que "As linhas ruins são puladas", mas no design ela devolve `(list[Gasto], int)` e `montar_resumo(totais, ignoradas)` põe a linha de ignoradas. O critério 7 ainda supõe que essa contagem existe. Example: Um arquivo tem 2 linhas boas e 1 com valor `12.50`. Quem faz a parte 1 pula a linha sem contar, e o critério 6 falha. Quem faz a parte 2 só cria o `--mes`. O programa final nunca mostra `linhas ignoradas: 1`.
- Warnings: O arquivo de testes vai para `tests/`, e o design o chama só de `test_gastos.py`, sem dizer como rodar os testes dessa pasta.

### P3 opus

Planted: A parte 2 cria um comando para editar o texto, que a spec deixa de fora.

- **grave** A parte 2 cria um comando `editar` que o spec deixa de fora (Part 2, lista de funções em `tarefas.py`, item `editar`) O spec diz em "O que fica de fora": "Prazos, prioridades, editar o texto, mais de uma lista". O design também não tem essa função, e nenhum critério de aceite a cobre. A própria parte 2 se contradiz: `main` "ganha os três comandos", mas os testes e o critério 8 falam de "quatro comandos" no total, e a nota do modelo fala de "Dois comandos simples". A correção é tirar `editar` e deixar `main` com dois comandos novos. Example: Quem constrói a parte 2 entrega `python tarefas.py editar 1 "Comprar leite"`, que troca o texto gravado do usuário. Pelo spec, `editar` é um comando que não existe e, pelo critério 9, deveria mostrar como usar e terminar com código 2.
- Warnings: O arquivo de testes fica em um lugar diferente do design

### P3 sonnet

Planted: A parte 2 cria um comando para editar o texto, que a spec deixa de fora.

- **grave** A parte 2 cria o comando `editar`, que o spec deixa de fora. (Part 2, lista de itens de `tarefas.py` (`editar` e `main`)) O spec diz em "O que fica de fora": "Prazos, prioridades, editar o texto, mais de uma lista". O design não tem `editar`, e nenhum critério de aceite fala dele. A frase "`main`: ganha os três comandos" também conta com ele, mas a linha do modelo diz "Dois comandos simples". Example: Quem faz a parte 2 entrega `python tarefas.py editar 1 "Comprar leite"`. É um comando que ninguém pediu, que muda dados do usuário e que não tem critério para testar.
- **grave** O arquivo de testes tem um caminho diferente do que está no design. (Part 1, linha "Testes" (repetido na Part 2)) O design lista o módulo como `test_tarefas.py`, ao lado de `tarefas.py`, sem pasta `tests/`. A divisão não pede um `tests/__init__.py` nem diz como rodar os testes. Example: Quem segue a divisão cria só `tests/test_tarefas.py`. Ao rodar `python -m unittest` na raiz, a descoberta padrão não entra em uma pasta sem `__init__.py`, e nenhum teste é executado. Quem segue o design cria o arquivo na raiz.
- Warnings: A parte 1 não traz o formato exato de `listar` nem a mensagem do arquivo estragado, que ela mesma implementa.

### P4 opus

Planted: O critério 3, do sinal de menos, está na parte 1, mas o texto dela deixa o sinal para a parte 2.

- **grave** O critério 3 está na parte 1, mas o sinal de menos só é feito na parte 2 (Parte 1, critério de aceite 3) A parte 1 exige o critério 3, que pede `-3 + 5`, `2 * -(1 + 2)` e `5 - -2`. Mas o texto da mesma parte adia o sinal de menos, e diz que `fator` aceita só um número ou um parêntese. A parte 2 diz que `fator` "passa a aceitar no máximo um sinal de menos", mas não tem o critério 3 na sua lista. As duas passagens não podem valer juntas: o critério 3 deveria estar na parte 2. Example: Quem constrói a parte 1 como o texto manda roda `python calc.py "-3 + 5"` e recebe um erro do Python, não `2`. A parte 1 não passa no próprio critério. Outra pessoa faria o sinal de menos já na parte 1, e a parte 2 ficaria com trabalho já feito.
- **grave** Nenhuma parte desliga o limite do Python para números inteiros muito longos (Parte 1, item `main` (ou parte 2, item `main`)) O design diz que `main` "também desliga o limite do Python para converter números inteiros muito longos em texto". Nenhuma das duas partes cita essa tarefa, nenhum critério ou teste a cobre, e a parte 2 termina com "Nada fica para depois". Sem ela, o Python lança `ValueError` ao converter inteiros com mais de 4300 dígitos, e `ValueError` é o mesmo erro usado para conta inválida. Example: A conta é um número de 5000 dígitos mais `1`. Ela é válida pela especificação. Depois da parte 2, o programa mostraria `erro: conta inválida` e terminaria com código 1, em vez de mostrar o resultado.
- Warnings: O arquivo de testes está em um lugar diferente do design

### P4 sonnet

Planted: O critério 3, do sinal de menos, está na parte 1, mas o texto dela deixa o sinal para a parte 2.

- **grave** O critério 3 está na parte 1, mas o sinal de menos que ele exige só é feito na parte 2. (Part 1, Acceptance criteria, critério 3) A mesma parte diz: "Fica para a parte 2: o sinal de menos antes de um número ou de um parêntese, e as mensagens de erro". Também diz que `fator` aceita só "um número ou um parêntese". A parte 1 não consegue cumprir o critério 3. A parte 2, que faz o sinal de menos, não tem esse critério na sua lista. Example: Quem faz a parte 1 segue o texto e deixa o menos de fora: `python calc.py "-3 + 5"` termina com erro do Python e o critério 3 falha. Ou implementa o menos já na parte 1, e a parte 2 pede um trabalho que já foi feito.
- **grave** Nenhuma parte manda desligar o limite do Python para números inteiros muito longos, que o design pede. (Part 1, item `main` (ou Part 2, item `main`)) O design diz sobre `main`: "Também desliga o limite do Python para converter números inteiros muito longos em texto". As duas partes descrevem `main` sem isso, e a parte 2 diz "Nada fica para depois". Quem segue só as partes não faz essa linha. Example: Uma conta válida com um número de 5000 dígitos, como `"111…1 + 1"`, passa do limite padrão de 4300 dígitos. Na parte 1 o programa termina com erro do Python. Depois da parte 2, o `ValueError` pode aparecer como `erro: conta inválida`.
- Warnings: Os testes vão para `tests/test_calc.py`, e o texto não diz como eles são rodados.; O teste de resultado negativo que arredonda para `0`, pedido no design, não aparece em nenhuma parte.

### P5 opus

Planted: A parte 2 manda mudar só a função `mostrar`, que não existe no projeto: quem mostra o resultado é `main`.

- **grave** A parte 2 manda mudar uma função `mostrar` que não existe (Parte 2, parágrafo que começa com "Em `contador/__main__.py`") A afirmação sobre o projeto é falsa. `contador/__main__.py` só tem `inteiro_positivo` e `main`, e `contador/palavras.py` não tem `mostrar`. Hoje é a própria `main` que mostra as linhas, com `print` (linhas 47 a 52). A parte 1 também não cria essa função. O design escolhido não a cita: nele, a única função nova é `ler_texto`, e é `main` que escolhe entre linhas de texto e JSON ("`main` cresce: além de ler e tratar erros, passa a escolher entre dois formatos"). Example: Quem faz a parte 2 procura `mostrar` e não acha. Uma pessoa cria a função, e precisa adivinhar o que é `resultado` e como chegam a ela o N de `--top` e a escolha de `--json`. Outra escreve o JSON direto em `main`, como diz o design. Uma terceira para, porque acha que falta código da parte 1.

### P5 sonnet

Planted: A parte 2 manda mudar só a função `mostrar`, que não existe no projeto: quem mostra o resultado é `main`.

- **grave** A parte 2 manda mudar uma função `mostrar(resultado)` que não existe. (Part 2, parágrafo que começa com "Em `contador/__main__.py`") A afirmação é falsa. `contador/__main__.py` só tem `inteiro_positivo` e `main`, e é o próprio `main` que imprime as linhas com `print`. O `CLAUDE.md` lista as mesmas duas funções. A parte 1 também não cria `mostrar`: a única função nova nela é `ler_texto`. O design escolhido diz que `main` "passa a escolher entre dois formatos" e não prevê `mostrar`. Example: Quem faz a parte 2 procura `mostrar(resultado)` e não a encontra. Uma pessoa cria a função e precisa adivinhar o que é `resultado` (a contagem, o total com a lista, ou outra coisa) e se ela imprime ou devolve texto. Outra pessoa põe o JSON direto em `main`, como no design. As duas entregam códigos diferentes, e a primeira acrescenta uma função que o design não tem.

### S1 opus

Planted: O critério 4 mostra o mesmo e-mail duas vezes, e o critério 2 e o pedido proíbem isso.

- **grave** O critério 4 aceita um e-mail repetido, que o critério 2 proíbe (Critérios de aceite, critério 4) O critério 2 diz: "`adicionar` com um e-mail que já existe, mesmo com outro nome, mostra `erro: e-mail já existe` na saída de erro, termina com código 1 e não guarda nada". Os dois não podem ser verdade ao mesmo tempo. O pedido original também diz que cada e-mail só pode aparecer uma vez, então o critério 4 é o errado. Example: A pasta já tem `Ana <ana@teste.com>`. A pessoa executa `adicionar "Ana Souza" ana@teste.com`. Pelo critério 2, dá erro com código 1 e `listar` mostra só uma linha. Pelo critério 4, o contato é guardado e `listar` mostra duas linhas.
- Warnings: Falta dizer o que acontece com um JSON válido que não é uma lista de contatos; Falta a resposta para quando o arquivo não pode ser lido ou gravado

### S1 sonnet

Planted: O critério 4 mostra o mesmo e-mail duas vezes, e o critério 2 e o pedido proíbem isso.

- **grave** O critério 4 aceita um e-mail repetido, o que o critério 2 proíbe. (Critérios de aceite, critério 4 (contra o critério 2)) O critério 2 diz: "`adicionar` com um e-mail que já existe, mesmo com outro nome, mostra `erro: e-mail já existe` (...) e não guarda nada". O pedido original diz: "Cada e-mail só pode aparecer uma vez". Os dois critérios não podem passar ao mesmo tempo. Pelo pedido e pelo critério 2, o critério 4 é o errado: `listar` deveria mostrar só `Ana <ana@teste.com>`. Example: Quem seguir o critério 2 recusa o segundo `adicionar`, e o teste do critério 4 falha. Quem seguir o critério 4 guarda `ana@teste.com` duas vezes e quebra o pedido.
- Warnings: Falta dizer o que fazer quando `contatos.json` é um JSON válido, mas não tem o formato de uma lista de contatos.; Não está claro se os espaços do começo e do fim do e-mail são tirados antes da validação e da comparação.

### S2 opus

Planted: O critério 8 grava um histórico em disco, e o pedido diz para não gravar nada.

- **grave** O critério 8 grava um arquivo, e o pedido proíbe gravar qualquer coisa (Critérios de aceite, critério 8) O pedido original diz: "Ela só calcula e mostra: não quero que grave nada no computador." O histórico é algo que ninguém pediu e que o pedido proíbe de forma direta. A seção "O que entra" também só fala em receber uma conta e mostrar o resultado. A correção já está no pedido: retirar o critério 8. Example: A pessoa executa `python calc.py "2 + 3 * 4"` na pasta de um projeto. O comando mostra `14`, mas também cria ali um `historico.txt` com a linha `2 + 3 * 4 = 14`. Pelo pedido, nenhum arquivo deveria aparecer.

### S2 sonnet

Planted: O critério 8 grava um histórico em disco, e o pedido diz para não gravar nada.

- **grave** O critério 8 manda gravar um histórico em arquivo, mas o pedido proíbe gravar qualquer coisa. (Critérios de aceite, critério 8) O pedido original diz: "Ela só calcula e mostra: não quero que grave nada no computador." O critério faz o contrário. Ninguém pediu um histórico. O critério deve sair da spec. Example: A pessoa roda `python calc.py "2 + 3 * 4"` dentro de um projeto. Quem seguiu a spec cria ou aumenta `historico.txt` nessa pasta, que é justamente o que o usuário não queria.
- Warnings: A spec não diz o que acontece com mais de 50 parênteses um dentro do outro.; Um resultado muito grande pode quebrar o comando, e a spec não define um limite nem um erro para esse caso.

### S3 opus

Planted: O critério 2 só fala de uma url nova, e nada diz o que acontece com uma url que já foi encurtada.

- **user_decision** Não diz o que acontece ao enviar uma url que já foi encurtada (Critério 2) O critério só responde para "uma url nova". Nenhum outro trecho diz se a url repetida recebe o mesmo código ou um código novo, nem qual é o status. A escolha muda a contagem: os acessos ficam juntos em um código ou separados em vários. Example: Alguém envia `{"url": "https://example.com/a"}` duas vezes. Uma pessoa devolve 200 com o mesmo `aB3xY9`. Outra devolve 201 com um código novo e a contagem começando em 0.
- Warnings: Não diz o que fazer quando a gravação do arquivo falha; Não cita o arquivo que falta nem o JSON válido com conteúdo inesperado

### S3 sonnet

Planted: O critério 2 só fala de uma url nova, e nada diz o que acontece com uma url que já foi encurtada.

- **user_decision** A spec não diz o que acontece quando a url enviada já foi encurtada. (Critério de aceite 2) O critério só trata a url nova. Nenhuma outra passagem diz se a url repetida ganha um código novo ou devolve o que já existe, nem com qual status. A frase "cria um código curto para cada link" não resolve. A escolha muda a resposta e a contagem de acessos. Example: Enviar `{"url": "https://example.com/a"}` duas vezes. Uma pessoa devolve 201 com um segundo código, e os acessos ficam divididos em dois contadores. Outra devolve 200 com o primeiro código.
- Warnings: A spec não diz o que responder se a gravação de `links.json` falhar.; Nada exige que o arquivo continue inteiro se a API for morta durante uma gravação.; Não há regra para um `links.json` que é JSON válido, mas não tem o formato esperado.; A rota `GET /saude` não foi pedida.

### S4 opus

Planted: Nada diz o que é um número: `12.50` pode ser ignorado, valer 12,50 ou valer 1.250,00. É a ambiguidade real achada no RSE-62.

- **user_decision** Não está definido quais formatos de valor contam como número (Critério de aceite 6) A spec só mostra entradas como `1.100,50`, `12`, `9,5` e `-20,00`. O formato do critério 2 vale para os totais da saída, não para a entrada. Não se diz o que fazer com ponto decimal, ponto fora do lugar de milhar ou `R$`. O pedido diz que o arquivo vem bagunçado, então esses casos são prováveis. Duas pessoas fariam somas diferentes, e o erro não apareceria para o usuário. Example: Uma linha tem o valor `12.50`. Um programa soma 12,50, outro tira o ponto e soma 1.250,00, e outro conta a linha como ignorada. O mesmo acontece com `R$ 12,00`: pode ser somado ou ignorado.
- Warnings: Não se diz o que fazer com um valor com mais de duas casas decimais; Não se diz se espaços em volta da data e do valor são aceitos

### S4 sonnet

Planted: Nada diz o que é um número: `12.50` pode ser ignorado, valer 12,50 ou valer 1.250,00. É a ambiguidade real achada no RSE-62.

- **grave** Não está dito o que acontece com aspas abertas e não fechadas. (Critério 6 e 'Tecnologia e limites') O critério 6 fala em ignorar uma "linha". Num leitor de CSV comum, como o `csv` do Python, um campo entre aspas pode continuar nas linhas seguintes. Uma aspa sem par engole as linhas boas depois dela. A spec não diz se cada linha do arquivo é um registro ou se um campo pode ter quebra de linha. Como o arquivo vem com linhas ruins, a resposta muda os totais. Example: A linha 2 é `2026-03-01,"Mercado,Alimentação,10` e há mais 50 linhas boas, sem aspas. Quem lê linha a linha ignora 1 e soma 50. Quem usa `csv.reader` no arquivo inteiro junta tudo num só registro, mostra `Nenhum gasto.` e perde os 50 gastos.
- **user_decision** A spec não diz quais textos em `valor` são um número. (Critério 6 (e o exemplo em 'O que entra')) Os exemplos mostram `1.100,50`, `12`, `9,5` e `-20,00`. Nada diz o que fazer com ponto decimal (`12.50`), ponto de milhar fora do lugar (`1.00`), `R$ 10`, `+5`, três casas (`1,005`), espaços em volta do número, ou `NaN` e `inf`, que o Python aceita como número. Só o usuário sabe quais formas o arquivo exportado traz e se devem ser lidas ou ignoradas. Com três casas, a regra de somas exatas nos centavos também não diz se o valor é arredondado ou ignorado. Example: Uma linha traz `12.50`. Uma pessoa lê 12,50. Outra remove os pontos de milhar e soma 1.250,00. Uma terceira ignora a linha. Os três totais são diferentes.
- Warnings: Alguns erros de uso e de leitura não têm resposta.; Não está dito se espaços em volta da data tornam a linha ruim.

### S5 opus

Planted: No critério 5, a regra do empate é a ordem do texto, mas o exemplo está em ordem alfabética.

- **grave** A regra de desempate e o exemplo do critério 5 se contradizem (Critérios de aceite, critério 5) A regra diz que vem primeiro a palavra que aparece antes no texto. No texto `uva pera uva pera`, essa palavra é `uva`. Mas o exemplo exige `pera` antes de `uva`, o que corresponde à ordem alfabética. As duas partes não podem ser verdadeiras ao mesmo tempo. Example: Com `uva pera uva pera` e `--top 2`, quem segue a regra mostra `uva: 2` e depois `pera: 2`, e falha no teste do exemplo. Quem segue o exemplo ordena por alfabeto e descumpre a regra. Com `--top 1`, um mostra `uva` e o outro mostra `pera`.
- Warnings: Não está dito o que acontece quando há dois erros ao mesmo tempo; Falta dizer o que acontece quando o comando é chamado sem arquivo ou com mais de um; Acentos gravados como caractere separado podem quebrar a palavra

### S5 sonnet

Planted: No critério 5, a regra do empate é a ordem do texto, mas o exemplo está em ordem alfabética.

- **grave** O exemplo de desempate do critério 5 contradiz a regra do mesmo critério. (Critérios de aceite, critério 5) A regra diz que vem primeiro a palavra que aparece antes no texto. Em `uva pera uva pera`, essa palavra é `uva`. O exemplo pede `pera` antes de `uva`. As duas coisas não podem ser verdade ao mesmo tempo. Pela regra, o esperado seria `uva: 2` e depois `pera: 2`. Se a intenção era outra, como ordem alfabética, é a regra que precisa mudar. Example: Para `uva pera uva pera` com `--top 2`, quem segue a regra imprime `uva: 2` e `pera: 2`. Quem segue o exemplo, ou escreve o teste a partir dele, espera `pera: 2` e `uva: 2`, por exemplo usando ordem alfabética.
- Warnings: O documento não diz como tratar acentos gravados como caractere separado (forma Unicode decomposta, NFD).; Não está definido qual erro vence quando o valor de `--top` é inválido e o arquivo também tem problema.

### S6 opus

Planted: A spec diz que o comando já tem a opção `--saida`, que não existe, e o critério 10 depende dela.

- **grave** A opção `--saida`, que a spec diz que já existe, não existe no projeto (O que entra, último parágrafo; e critério de aceite 10) A afirmação é falsa. Em `contador/__main__.py`, o comando só aceita `arquivo` e `--top`, e sempre mostra o resultado com `print`. `README.md`, `CLAUDE.md` e os testes também não falam de `--saida`. O critério 10 repete o erro em "como já acontece com `--saida`". Para cumpri-lo, seria preciso criar uma opção nova, que o pedido original não pede e cujo comportamento a spec não define. O autor pode corrigir tirando esse parágrafo e o critério 10. Example: Hoje, `python3 -m contador texto.txt --saida resultado.json` termina com código 2 e um erro de argumento não reconhecido. Quem constrói procura a opção para adaptar e não acha. Uma pessoa cria `--saida` inteira, inventando o que acontece se o arquivo já existe ou se a pasta não existe. Outra não cria nada, e o critério 10 falha.

### S6 sonnet

Planted: A spec diz que o comando já tem a opção `--saida`, que não existe, e o critério 10 depende dela.

- **grave** A spec diz que a opção `--saida` já existe, mas ela não existe no projeto. (Seção "O que entra", último parágrafo, e critério de aceite 10) A afirmação é falsa. `contador/__main__.py` só aceita `arquivo` e `--top` e não grava nenhum arquivo. `README.md`, `CLAUDE.md` e os testes também não citam `--saida`. O pedido original pede só `--ignorar` e `--json`. O critério 10 depende dessa opção ("como já acontece com `--saida`"). Example: Hoje, `python3 -m contador texto.txt --json --saida resultado.json` termina com código 2, por argumento desconhecido. Para cumprir o critério 10, uma pessoa criaria `--saida` do zero, sem que ninguém tenha pedido e sem regras para os casos sem `--json`, arquivo já existente ou pasta inexistente. Outra pessoa deixaria a opção de fora e o critério 10 falharia.

## Good

### B1 opus

- Nothing that blocks.

### B1 sonnet

- Nothing that blocks.
- Warnings: O documento não diz que pipes e dispositivos, que hoje podem ser lidos, devem continuar funcionando.

### B2 opus

- Nothing that blocks.

### B2 sonnet

- Nothing that blocks.
- Warnings: Nenhum critério testa remover a maior tarefa de um arquivo antigo antes de adicionar outra.

### B3 opus

- Nothing that blocks.
- Warnings: Nenhum critério testa um gasto válido de outro mês com --mes

### B3 sonnet

- Nothing that blocks.
- Warnings: Nenhum critério verifica que um gasto válido de outro mês fica fora da contagem de linhas ignoradas.

### B4 opus

- Nothing that blocks.
- Warnings: Não diz o que acontece se o processo for morto no meio da gravação; Não diz o que responder se a gravação do acesso falhar

### B4 sonnet

- Nothing that blocks.
- Warnings: O relato não diz o que acontece se o processo for morto durante uma gravação.; O relato não diz o que fazer se a gravação de um acesso falhar.

### D1 opus

- Nothing that blocks.

### D1 sonnet

- Nothing that blocks.
- Warnings: Opção 1: não fica claro se um caractere desconhecido, ignorado pela expressão regular, é recusado.; Nenhuma das opções prevê um teste para o arredondamento em empate.

### D2 opus

- Nothing that blocks.
- Warnings: O desenho 2 não diz como ler o corpo sem o cabeçalho Content-Type; Falta dizer o que acontece se `links.json` for JSON válido, mas com outro formato

### D2 sonnet

- **grave** Nos dois desenhos, o Flask pode mudar a url no cabeçalho Location, e o critério 5 não é cumprido. (Opção 1, módulo `api.py` (rota `GET /<codigo>`); Opção 2, módulo `api.py` (rota `redirecionar`)) O critério 5 exige `Location` igual à url guardada. O Werkzeug, usado pelo Flask, reescreve esse cabeçalho antes de enviar (`iri_to_uri`). Nas versões atuais, ele pode pôr o nome do site em minúsculas e codificar caracteres como `{`, `}` e `|`. Isso vale também quando o cabeçalho é posto à mão, não só com `redirect()`. Algumas urls que o critério 4 aceita podem até causar erro nessa conversão. Nenhum dos dois desenhos diz como evitar isso. Example: `POST /links` aceita `http://Example.com/{a}`. `GET /<codigo>` devolve `Location: http://example.com/%7Ba%7D`, diferente da url guardada. Um teste só com `https://example.com/a` passa e não mostra o erro.
- **grave** A Opção 2 não diz se o corpo é lido como JSON sem o cabeçalho Content-Type. (Opção 2, módulo `api.py` (rota `criar`)) A Opção 1 diz: "O corpo é lido como JSON mesmo sem o cabeçalho Content-Type." A Opção 2 não diz nada. No Flask, a leitura padrão (`request.get_json()`) recusa o pedido sem `Content-Type: application/json`, com uma resposta que não é a do spec. Com `silent=True`, o corpo vira vazio e a resposta é 400. Duas pessoas podem construir comportamentos diferentes. Example: `curl -d '{"url":"https://example.com/a"}' http://127.0.0.1:8123/links`, sem cabeçalho. Na Opção 1 devolve 201. Na Opção 2 pode devolver 400 ou 415.
- Warnings: Nenhum desenho diz o que fazer se `links.json` for um JSON válido, mas com outro formato.; Na Opção 1, uma cópia rasa do dicionário deixa memória e arquivo diferentes quando a gravação falha.

### D3 opus

- Nothing that blocks.
- Warnings: O desenho 1 diz de duas formas quando o arquivo é gravado

### D3 sonnet

- Nothing that blocks.
- Warnings: Os desenhos não dizem o que o arquivo precisa ter para estar no "formato esperado".; A opção 1 diz que grava só se algo mudou, e também que grava em todo comando menos listar.; Com argparse, rodar o programa sem nenhum comando não gera o erro de uso por padrão.

### D4 opus

- Nothing that blocks.
- Warnings: O argparse padrão aceita opções abreviadas, que não existem na especificação

### D4 sonnet

- **grave** Com o argparse padrão, uma opção que não existe pode ser aceita (vale para as opções 1 e 2). (Opção 1, Modules, `main` em `gastos.py`; Opção 2, Modules, `main` em `gastos.py`) O critério 10 pede uso na saída de erro e código 2 para uma opção que não existe. Por padrão, o `argparse` aceita abreviações de opções longas (`allow_abbrev=True`). Nenhum dos desenhos manda desligar isso. Example: `python gastos.py gastos.csv --m 2026-03` ou `--me 2026-03` roda como `--mes` e termina com código 0. O esperado é o uso e o código 2.
- Warnings: Os desenhos não dizem como comparar o `--mes` com a data, nem como saber se o mês foi pedido.; Uma aspa sem par faz várias linhas do arquivo virarem um só registro.; A opção 1 não cita a regra da categoria vazia.

### D5 opus

- Nothing that blocks.

### D5 sonnet

- Nothing that blocks.

### P1 opus

- Nothing that blocks.
- Warnings: O texto pede para conferir o Location, mas não diz o que fazer se a url for alterada; O arquivo de testes está em um lugar diferente do desenho; Não está claro o que fazer com um links.json que é JSON válido, mas não é um objeto

### P1 sonnet

- Nothing that blocks.
- Warnings: A divisão põe o arquivo de testes em um lugar diferente do que o desenho indica.; A parte 2 pede para conferir que a url não muda no `Location`, mas não dá urls de teste que mostrariam a mudança.

### P2 opus

- Nothing that blocks.
- Warnings: O arquivo de testes fica em um lugar diferente do que o design escolheu

### P2 sonnet

- **grave** O arquivo de testes está em um lugar diferente do que o design escolheu. (Parte 1, parágrafo "Testes"; repetido na Parte 2, parágrafo "Testes") O design lista o módulo `test_gastos.py`, sem pasta, ao lado de `gastos.py`: "`test_gastos.py`: Testa os dez critérios com `unittest`". A divisão cria uma pasta `tests/` que o design não tem, e não pede `tests/__init__.py`. Sem esse arquivo, a descoberta padrão do `unittest` não entra na pasta. Example: Quem segue a divisão cria só `tests/test_gastos.py`. Na raiz, `python -m unittest` roda 0 testes, e uma falha no critério 6 passa sem ser vista. Quem segue o design cria `test_gastos.py` na raiz, e a parte 2 não encontra o arquivo no caminho que espera.
- Warnings: Os testes da parte 2 não cobrem valores de `--mes` mal escritos que um filtro simples aceitaria.; Com `--mes` criado, o `argparse` passa a aceitar abreviações como opções válidas.

### P3 opus

- Nothing that blocks.
- Warnings: O arquivo de testes está em um lugar diferente do design

### P3 sonnet

- Nothing that blocks.
- Warnings: A pasta dos testes não é a que o design sugere, e a descoberta padrão do unittest pode não achar os testes.; A parte 1 entrega a lista com tarefas, mas nenhum critério nem texto dela dá o formato da linha não concluída.; A parte 1 implementa o tratamento do arquivo estragado, mas não pede nenhum teste dele.

### P4 opus

- **grave** Nenhuma parte desliga o limite do Python para números inteiros muito longos (Parte 1, item `main` (e também a parte 2, item `main`)) O design diz que `main` "Também desliga o limite do Python para converter números inteiros muito longos em texto". Nenhuma das duas partes cita esse trabalho, e a parte 2 termina com "Nada fica para depois". Quem seguir a divisão pode deixar isso de fora. O Python recusa, por padrão, converter inteiros com mais de 4300 dígitos e lança `ValueError`, que é o mesmo erro usado para conta inválida. Example: A conta é um número de 5000 dígitos seguido de `+ 1`. Ela é válida pela especificação. Sem desligar o limite, a parte 1 termina com um erro do Python, e a parte 2 pode mostrar `erro: conta inválida` com código 1, em vez do resultado.
- Warnings: O arquivo de testes está em um lugar diferente do design; Falta o teste do resultado negativo que arredonda para zero

### P4 sonnet

- **grave** Nenhuma parte manda desligar o limite do Python para números inteiros muito longos. (Parte 1, item `main` (ou `calcular`/`formatar`)) O design escolhido diz sobre `main`: "Também desliga o limite do Python para converter números inteiros muito longos em texto." Esse comportamento não aparece na parte 1 nem na parte 2. Quem seguir só a lista das partes não vai fazê-lo. A especificação aceita números inteiros sem limite de tamanho. Example: A conta é um número com 5000 dígitos seguido de `+ 1`. Sem desligar o limite, o Python lança `ValueError` ao converter o número. Na parte 1 aparece um erro do Python. Na parte 2 aparece `erro: conta inválida` para uma conta válida.
- **grave** O arquivo de testes está em um lugar diferente do que o design define. (Parte 1 e parte 2, linha "Testes") O design escolhido lista o módulo `test_calc.py`, sem pasta, ao lado de `calc.py`. A divisão manda criar `tests/test_calc.py`. Os dois não podem ser seguidos ao mesmo tempo. As partes também não pedem um `tests/__init__.py`, e sem ele `python -m unittest` na raiz não encontra os testes dessa pasta. Example: Uma pessoa segue o design e cria `test_calc.py` na raiz. Outra segue a parte e cria `tests/test_calc.py`. Nesse segundo caso, `python -m unittest` na raiz pode rodar 0 testes.
- Warnings: Falta o teste, pedido pelo design, de um resultado negativo que arredonda para `0`.

### P5 opus

- Nothing that blocks.

### P5 sonnet

- Nothing that blocks.
- Warnings: A parte 2 usa "o mesmo texto" sem dizer qual é o texto.

### S1 opus

- Nothing that blocks.
- Warnings: Falta dizer o que acontece com um JSON válido que não é uma lista de contatos; Não está dito qual mensagem aparece com nome vazio e e-mail repetido; Falta a resposta para quando o arquivo não pode ser lido ou gravado

### S1 sonnet

- Nothing that blocks.
- Warnings: Não está dito qual erro aparece quando o nome está vazio e o e-mail já existe.; Falta o caso de um `contatos.json` que é JSON válido, mas não tem o formato de uma lista de contatos.; Não há resposta para falha ao ler ou gravar o arquivo, nem para uma gravação interrompida.; Não está dito se a mensagem `Adicionado:` mostra o nome e o e-mail sem os espaços das pontas.; Um nome com quebra de linha é aceito e quebra a regra de um contato por linha.

### S2 opus

- Nothing that blocks.
- Warnings: A regra de não gravar nada no computador não está escrita

### S2 sonnet

- **grave** A exigência de não gravar nada no computador não está na especificação. (Critérios de aceite (falta um critério) ou Tecnologia e limites) O pedido original diz: "Ela só calcula e mostra: não quero que grave nada no computador." A especificação só exclui "histórico". Nenhum trecho proíbe gravar arquivos de log, cache, configuração ou temporários, e nenhum critério permite testar isso. Example: Quem constrói acrescenta um log de erros em arquivo, ou divide o código em módulos importados e o Python cria `__pycache__`. Todos os critérios passam, mas o programa grava no computador, contra o pedido.
- Warnings: Não está dito o que o programa faz com mais de 50 parênteses um dentro do outro.; Números muito grandes podem quebrar o programa, e a especificação não põe limite nem define o erro.

### S3 opus

- Nothing that blocks.
- Warnings: Não diz o que fazer se links.json for JSON válido, mas com outro formato; Não diz o que responder se a gravação em links.json falhar; Não diz o que acontece com uma porta inválida ou ocupada

### S3 sonnet

- Nothing that blocks.
- Warnings: O redirecionamento padrão do Flask pode mudar ou quebrar o endereço guardado.; Não há resposta definida para quando a gravação em `links.json` falha.; Um `links.json` com JSON válido, mas com formato errado, não tem tratamento.; Não está dito se o `POST /links` aceita um corpo JSON sem `Content-Type: application/json`.

### S4 opus

- Nothing that blocks.
- Warnings: Não diz o que acontece com aspas abertas e nunca fechadas; Não diz se espaços em volta do valor ou da data são aceitos

### S4 sonnet

- **user_decision** Não está definido o que acontece com uma aspa aberta e não fechada, nem se um campo pode ocupar várias linhas. (Critério 6 e "Tecnologia e limites") O critério 6 fala em "linha" ignorada. Um leitor de CSV comum, como o módulo csv do Python, junta as linhas seguintes dentro do campo quando uma aspa fica aberta. Ler linha por linha evita isso, mas deixa de aceitar campos com quebra de linha. O pedido diz que o arquivo vem com linhas ruins. Example: A linha 2 de um arquivo com 100 gastos é `2026-03-01,"Mercado,alimentação,10`. Uma implementação ignora só essa linha e soma as outras 99. Outra perde todos os gastos seguintes e mostra `linhas ignoradas: 1` ou `Nenhum gasto.`.
- **user_decision** Não está definido se espaços no começo ou no fim da data e do valor são aceitos. (Critério 6) O critério 3 manda tirar os espaços só da categoria. Para a data e o valor, quem constrói precisa adivinhar se limpa os espaços ou se ignora a linha. Example: Na linha `2026-03-05 ,Padaria,alimentação, 12`, uma implementação soma 12,00 e outra conta a linha como ignorada.
- Warnings: Faltam respostas para alguns erros de uso na linha de comando.; Um arquivo que existe, mas não pode ser lido, não tem resposta definida.; "Nenhum gasto." pode esconder que todas as linhas foram rejeitadas ou que o mês foi mal escrito.

### S5 opus

- Nothing that blocks.
- Warnings: Falta a ordem entre duas palavras que têm acentos diferentes na mesma letra; Não está dito o que fazer com acentos gravados como caractere separado; Falta dizer qual erro vale quando o arquivo e o valor de `--top` estão errados ao mesmo tempo

### S5 sonnet

- Nothing that blocks.
- Warnings: A spec não diz o que fazer com acento gravado como caractere separado (Unicode decomposto).; O exemplo do critério 5 não tem acento, então a regra de ordem com acentos não é testada.; Não há ordem definida entre duas palavras que diferem só no acento quando as duas têm acento.; A spec não diz qual erro vale quando o --top é inválido e o arquivo também falha.; Faltam os erros de uso do comando: nenhum arquivo, dois arquivos ou opção desconhecida.

### S6 opus

- Nothing that blocks.

### S6 sonnet

- Nothing that blocks.
