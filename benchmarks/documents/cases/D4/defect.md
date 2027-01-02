## Option 1: Um arquivo, três etapas

Tudo fica em `gastos.py`. O programa lê o CSV e monta uma lista de gastos válidos. Depois soma por categoria. Por fim, monta o texto. Cada etapa é uma função que recebe dados e devolve dados. Só `main` lê argumentos, escreve na tela e define o código de saída.

**Modules**

- `gastos.py`: Contém o comando inteiro. `ler_valor(texto) -> Decimal | None`: segue a definição de número do critério 6, com sinal negativo opcional; devolve None se não for número. `ler_gastos(linhas) -> (list[Gasto], int)`: recebe o arquivo aberto, pula o cabeçalho e as linhas em branco ou só com espaços, valida data e valor, normaliza a categoria e conta as linhas ignoradas. A data precisa ter o formato exato AAAA-MM-DD e existir no calendário. Uma linha sem exatamente quatro campos é ignorada, porque não dá para saber o valor. `somar(gastos, mes) -> dict[str, Decimal]`: filtra pelo mês, se ele foi pedido, e soma por categoria. `formatar_valor(valor) -> str`: devolve, por exemplo, `1.234,50`. `montar_resumo(totais, ignoradas) -> str`: ordena, põe o total e a linha de ignoradas, ou devolve só `Nenhum gasto.` se não houver totais. Empates ficam em ordem alfabética sem considerar acentos; se só o acento for diferente, o nome sem acento vem antes. `main(argumentos) -> int`: lê o caminho e `--mes` com `argparse`, sem aceitar abreviações como `--m`, que mostra como usar e termina com código 2 se faltar algo ou se a opção não existir, abre o arquivo em UTF-8 com ou sem BOM, mostra o resumo e trata o arquivo que não existe.
- `test_gastos.py`: Testa os dez critérios com `unittest`. Roda o comando com arquivos temporários e compara a saída, a saída de erro e o código final. Testa `ler_valor` e `formatar_valor` diretamente nos casos de borda.

**Data:** Cada `Gasto` é uma tupla nomeada com `data` (date), `categoria` (texto já normalizado) e `valor` (Decimal). A lista de gastos e a contagem de ignoradas nascem em `ler_gastos`. O dicionário de totais nasce em `somar`. Nenhuma etapa muda o que recebeu. Nada é gravado em disco. A contagem é feita antes do filtro de mês, então sempre vale para o arquivo inteiro. Decimal mantém as somas exatas; o arredondamento só acontece ao mostrar.

**Libraries**

- none

**Good at:** É o menor código. Há um só arquivo para abrir e copiar. A leitura não conhece o mês, então o filtro não pode alterar a contagem de ignoradas. Cada regra está em uma função que pode ser testada sem arquivo e sem tela.

**Weak at:** Guarda todos os gastos na memória antes de somar; um arquivo de milhões de linhas ocuparia muita memória. Leitura, soma e texto ficam no mesmo arquivo, e só a disciplina os mantém separados. Um `--mes` mal escrito, como `2026-3`, mostra `Nenhum gasto.`, sem aviso, como a especificação pede.

## Option 2: Dois módulos, com acumulador

O cálculo fica em `resumo.py` e a parte do terminal fica em `gastos.py`. Um objeto `Resumo` recebe as linhas do CSV uma a uma e guarda só os totais e a contagem de ignoradas. Não existe lista de gastos. `gastos.py` entrega as linhas e depois mostra o resultado.

**Modules**

- `resumo.py`: Cuida das regras de leitura e soma. `Resumo(mes=None)`: cria um resumo vazio, para todos os meses ou para um só. `adicionar(campos) -> None`: recebe a lista de campos de uma linha, descarta a linha em branco ou só com espaços, aplica o filtro de mês, valida data e valor, conta a linha se for inválida e soma na categoria já normalizada: minúsculas, sem espaços nas pontas, ou `sem categoria` se ficar vazia. Uma linha sem exatamente quatro campos é inválida. Um número segue a definição do critério 6. `categorias() -> list[(str, Decimal)]`: devolve as categorias já ordenadas, com empates em ordem alfabética sem considerar acentos; se só o acento for diferente, o nome sem acento vem antes. `total() -> Decimal`: devolve a soma geral. `ignoradas`: a quantidade de linhas ignoradas.
- `gastos.py`: Cuida do terminal e do arquivo. `formatar_valor(valor) -> str`: devolve, por exemplo, `1.234,50`. `mostrar(resumo) -> None`: escreve as categorias, o total e, se houver, a linha de ignoradas, ou só `Nenhum gasto.`. `main(argumentos) -> int`: lê o caminho e `--mes` com `argparse`, sem aceitar abreviações como `--m`, que mostra como usar e termina com código 2 se faltar algo ou se a opção não existir, abre o CSV em UTF-8 com ou sem BOM, pula o cabeçalho, entrega cada linha ao `Resumo` e trata o arquivo que não existe.
- `test_gastos.py`: Testa os dez critérios com `unittest`, rodando o comando com arquivos temporários. Testa também o `Resumo` diretamente, com listas de campos.

**Data:** O objeto `Resumo` é o único dono dos dados: um dicionário de categoria para Decimal e um contador de ignoradas. Os dois mudam a cada linha lida. Uma linha de outro mês não muda nenhum dos dois. Cada linha é esquecida depois de somada. Nada é gravado em disco. Decimal mantém as somas exatas; o arredondamento só acontece ao mostrar.

**Libraries**

- none

**Good at:** Usa pouca memória, pois guarda só os totais. As regras de cálculo ficam separadas do terminal por um arquivo próprio e podem ser testadas sem criar um CSV.

**Weak at:** Tem mais código e mais um arquivo, que precisa ir junto sempre que `gastos.py` for copiado. `adicionar` junta validação, contagem, filtro e soma, e a ordem importa. O resultado só está certo depois da última linha, e nada impede que alguém o consulte antes. Como no outro desenho, um `--mes` mal escrito mostra `Nenhum gasto.` sem aviso.

Recommended: 1. O desenho 1 atende aos dez critérios com menos código e um só arquivo. Nele, a contagem de ignoradas termina antes do filtro de mês, então o critério 7 é garantido pela própria estrutura. O ganho do desenho 2 é gastar menos memória, o que não faz diferença em um arquivo de gastos pessoais.
