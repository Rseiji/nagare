## Option 1: Armazém em memória, salvo a cada mudança

São dois módulos. `api.py` cuida só de HTTP. `armazem.py` é o único dono dos links: lê `links.json` uma vez, ao abrir, e responde a partir da memória. Cada link novo e cada acesso regravam o arquivo antes da resposta. A API conversa com o armazém por três métodos e não sabe que existe um arquivo.

**Modules**

- `api.py`: Trata HTTP e a linha de comando. `criar_app(armazem)` recebe um Armazem e devolve a aplicação Flask com as quatro rotas: `GET /saude`, `POST /links`, `GET /links/<codigo>` e `GET /<codigo>`. `url_valida(corpo)` recebe o JSON já lido e devolve verdadeiro ou falso, conforme o critério 4. O corpo é lido como JSON mesmo sem o cabeçalho Content-Type. O redirecionamento usa uma classe de resposta própria, que envia `Location` exatamente como a url foi guardada, porque a resposta padrão do Flask reescreve a url. `main()` lê `--porta` com `argparse`, que mostra como usar e termina com código 2 se ela faltar. Depois cria `Armazem("links.json")` e abre o servidor em 127.0.0.1. Se o arquivo estiver estragado, mostra `erro: links.json está estragado` na saída de erro e termina com código 1. As respostas 400 e 404 são montadas aqui. Um pedido HEAD em `/<codigo>`, que o Flask aceita junto com GET, usa `consultar` e não conta acesso.
- `armazem.py`: Guarda os links, gera os códigos e conta os acessos. `Armazem(caminho)` carrega o arquivo, ou começa vazio se ele não existir. `encurtar(url)` devolve `(codigo, novo)`; `novo` decide entre 201 e 200. `consultar(codigo)` devolve `{codigo, url, acessos}`, ou None se o código não existir. `registrar_acesso(codigo)` soma um acesso, salva e devolve a url, ou None. Uma trava única protege os três métodos, porque o Flask atende pedidos ao mesmo tempo. O código é sorteado com `secrets` e sorteado de novo se já existir.
- `test_api.py`: Testa os nove critérios com `unittest`. Os critérios 2 a 7 usam o cliente de teste do Flask e um Armazem em pasta temporária. Os critérios 1, 8 e 9 abrem `python api.py --porta N` como processo, em pasta temporária; o teste do 8 encerra o processo e abre de novo.

**Data:** O dono é o Armazem. Em memória há um dicionário de código para `{url, acessos}`. `links.json` tem o mesmo formato: `{"aB3xY9": {"url": "https://example.com/a", "acessos": 3}}`. Para saber se uma url já foi encurtada, o armazém percorre o dicionário, sem um segundo índice para manter. Os acessos são somados só na memória e vão para o arquivo a cada 50, para não regravar tudo a cada pedido. Um link novo é feito em uma cópia, gravada em arquivo temporário na mesma pasta e trocada com `os.replace`. Só depois a cópia vira a versão em memória. Assim, uma falha de gravação dá erro 500 e não deixa memória e arquivo diferentes. Se `links.json` não for um JSON válido, a API não abre e o arquivo não é sobrescrito.

**Libraries**

- `Flask`: É exigida pelo spec. Fornece as rotas, o servidor local e o cliente usado nos testes.

**Good at:** Cada módulo tem um só assunto. A API conhece três métodos e nada sobre arquivo, trava ou sorteio. Os testes recebem um caminho temporário, sem trocar de pasta. Consultar não lê o disco. Um arquivo corrompido aparece logo ao abrir.

**Weak at:** Há duas cópias dos dados, memória e arquivo, e a ordem de gravação precisa ser respeitada. Editar `links.json` com a API aberta não tem efeito, e a edição é perdida na próxima gravação. Duas APIs abertas na mesma pasta apagam as mudanças uma da outra. Cada acesso regrava o arquivo inteiro, o que fica lento com muitos milhares de links.

## Option 2: Arquivo único, com o disco como única fonte

Todo o código fica em `api.py`, e nada é guardado em memória entre pedidos. Cada rota que usa links abre `links.json`, procura ou altera o que precisa e, se houve mudança, grava de volta. As rotas trabalham direto com o dicionário lido do arquivo.

**Modules**

- `api.py`: Faz tudo: linha de comando, rotas, validação, sorteio e arquivo. `ler_links()` devolve o dicionário lido de `links.json` na pasta atual, ou um vazio se o arquivo não existir. `gravar_links(links)` recebe o dicionário e troca o arquivo de uma vez, com arquivo temporário e `os.replace`. `novo_codigo(links)` devolve um código de 6 caracteres ainda não usado. As rotas `saude`, `criar`, `consultar` e `redirecionar` recebem o pedido e devolvem a resposta. As que usam links fazem leitura, mudança e gravação dentro de uma trava global. Um pedido HEAD em `/<codigo>` não conta acesso. A validação da url segue o critério 4, e o corpo é lido como JSON mesmo sem o cabeçalho Content-Type. `redirecionar` usa uma classe de resposta própria, que envia `Location` exatamente como a url foi guardada, porque a resposta padrão do Flask reescreve a url. `main()` lê `--porta` com `argparse`, que mostra como usar e termina com código 2 se ela faltar. Antes de abrir o servidor em 127.0.0.1, chama `ler_links()` uma vez; se o arquivo estiver estragado, mostra `erro: links.json está estragado` na saída de erro e termina com código 1.
- `test_api.py`: Testa os nove critérios com `unittest`. Os critérios 2 a 7 usam o cliente de teste do Flask, depois de mudar para uma pasta temporária. Os critérios 1, 8 e 9 abrem a API como processo; o teste do 8 encerra o processo e abre de novo.

**Data:** O dono é o arquivo `links.json`, e não há cópia em memória entre pedidos. O formato é `{"aB3xY9": {"url": "https://example.com/a", "acessos": 3}}`. Para saber se uma url já foi encurtada, a rota percorre o dicionário que acabou de ler. Se o arquivo for estragado com a API já aberta, os pedidos que usam links dão erro 500 e nada é sobrescrito.

**Libraries**

- `Flask`: É exigida pelo spec. Fornece as rotas, o servidor local e o cliente usado nos testes.

**Good at:** É o que tem menos arquivos e um pouco menos código. Só existe uma versão dos dados, então memória e disco não podem divergir. Uma falha de gravação não exige desfazer nada. Uma edição manual do arquivo vale já no próximo pedido.

**Weak at:** As rotas conhecem o formato do arquivo e precisam lembrar de usar a trava. Esquecer a trava em uma rota faz perder acessos sem aviso. HTTP e armazenamento ficam misturados. Os testes dependem de trocar a pasta atual. Todo pedido que usa links lê o arquivo inteiro, até uma consulta. A trava só vale dentro de um processo: duas APIs na mesma pasta ainda podem perder mudanças.

Recommended: 1. O desenho 1 deixa a trava, a gravação e o sorteio em um só lugar, atrás de três métodos. Uma rota não consegue esquecer a trava nem estragar o formato do arquivo, e os testes não precisam trocar de pasta. O desenho 2 tem um pouco menos de código, mas espalha esses cuidados pelas rotas. A diferença de tamanho é pequena e vale a separação.
