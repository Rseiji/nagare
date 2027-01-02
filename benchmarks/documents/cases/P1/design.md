## Chosen design: Arquivo como único dono dos dados

A API não guarda links na memória entre um pedido e outro. Cada operação lê `links.json`, faz o que precisa e, se algo mudou, grava o arquivo antes de responder. Encerrar e abrir de novo não exige nenhum passo especial.

**Modules**

- `api.py`: Cuida só do HTTP e da linha de comando. Tem um app Flask com as rotas `GET /saude`, `POST /links`, `GET /links/<codigo>` e `GET /<codigo>`. `url_valida(corpo)` recebe o corpo já lido como JSON e devolve a url, ou None se ela for inválida. `main()` lê `--porta`, que é obrigatória, recusa abrir com um `links.json` estragado e atende em 127.0.0.1. O corpo é lido como JSON seja qual for o Content-Type. Pedidos HEAD não contam como acesso.
- `links.py`: Único lugar que conhece o arquivo e seu formato. São funções simples, sem objeto para criar. `encurtar(url)` devolve (codigo, criado), em que `criado` diz se o link é novo. `consultar(codigo)` devolve {codigo, url, acessos} ou None. `registrar_acesso(codigo)` soma um acesso, grava e devolve a url, ou None. `_ler()` devolve os links do arquivo, ou vazio se ele não existir. `_gravar(links)` escreve em um arquivo temporário na mesma pasta e troca pelo `links.json` com `os.replace`. Uma trava (`_lock`) cobre a leitura e a gravação de cada operação, para não perder acessos simultâneos.
- `test_api.py`: Testa os 9 critérios com `unittest`, em uma pasta temporária.

**Data:** O dono é o arquivo `links.json`, na pasta onde a API é executada. O formato é um objeto único: `{"aB3xY9": {"url": "https://example.com/a", "acessos": 0}}`. Para saber se uma url já existe, o código percorre os links. O código curto é sorteado com `secrets`, entre A-Z, a-z e 0-9, e sorteado de novo se já existir. As rotas fixas `saude` e `links` têm 5 letras, então nunca coincidem com um código de 6.

**Libraries**

- `Flask`: Exigida pela especificação.

**Good at:** É o desenho com menos código. Os dados têm um só lugar, então não há cópia para ficar diferente.

**Weak at:** Todo pedido sobre links lê o arquivo inteiro, e cada acesso também o regrava. Com muitos milhares de links, vai ficar mais lento.
