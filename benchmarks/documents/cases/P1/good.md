# Part 1: A API abre na porta pedida e cria códigos curtos gravados em links.json

Em `links.py`: implemente `_ler`, `_gravar` e `encurtar`. `_ler` devolve vazio se o arquivo não existir. `_gravar` escreve em um arquivo temporário na mesma pasta e troca com `os.replace`. `encurtar` procura a url entre os links. Se ela já existir, devolve o mesmo código e `criado` falso. Se não, sorteia com `secrets` um código de 6 caracteres entre A-Z, a-z e 0-9, sorteia de novo se ele já existir, grava com `acessos` 0 e devolve `criado` verdadeiro. A trava `_lock` cobre a leitura e a gravação juntas. O caminho de `links.json` vem da pasta atual a cada operação, sem cópia dos dados na memória.

Em `api.py`: implemente `main`, `GET /saude`, `url_valida` e `POST /links`. `main` exige `--porta`, confere se `links.json` pode ser lido e atende só em 127.0.0.1. Se o arquivo estiver estragado, mostra a mensagem do critério 9 e termina com código 1. O corpo é lido como JSON seja qual for o Content-Type. Link novo devolve 201 e link repetido devolve 200, os dois com `codigo` e `url`. Corpo ou url inválidos devolvem 400 com `{"erro": "url inválida"}`, inclusive JSON malformado, corpo vazio e corpo que não é objeto.

Testes: crie `tests/test_api.py` com `unittest` para os critérios desta parte. As rotas usam o cliente de teste do Flask em uma pasta temporária. Os critérios 1 e 9 abrem `python api.py` em outro processo.

Fica para a parte 2: `consultar`, `registrar_acesso`, `GET /links/<codigo>` e `GET /<codigo>`.

**Acceptance criteria**

1. `python api.py --porta 8123` responde em `http://127.0.0.1:8123`, e `GET /saude` devolve 200 com `{"status": "ok"}`. Sem `--porta`, mostra como usar na saída de erro e termina com código 2.
2. `POST /links` com uma url nova devolve 201 com `codigo`, de exatamente 6 letras sem acento ou números, e `url`, igual à recebida.
3. `POST /links` com uma url que já foi encurtada devolve 200 com o mesmo `codigo` e a mesma `url`. Duas urls são a mesma só se forem iguais letra por letra.
4. `POST /links` devolve 400 com `{"erro": "url inválida"}` se o corpo não for um objeto JSON, ou se `url` faltar, não for um texto, não começar com `http://` ou `https://`, ou tiver algum caractere que não seja ASCII visível, como um espaço, uma quebra de linha ou uma letra com acento. Quem envia já manda esses caracteres codificados, como `%20`. Nada mais é conferido na url.
9. Se `links.json` não for um JSON válido, a API não abre: mostra `erro: links.json está estragado` na saída de erro, termina com código 1 e deixa o arquivo como estava.

**Model:** sonnet, level medium. Envolve dois módulos, a gravação segura do arquivo e vários casos de corpo inválido, mas o desenho já tomou as decisões.

# Part 2: O código curto redireciona, conta os acessos e mostra os dados do link

Precisa da parte 1, que já cria os links e os grava com `_ler`, `_gravar` e `_lock`.

Em `links.py`: implemente `consultar` e `registrar_acesso`. `consultar` devolve `codigo`, `url` e `acessos`, ou None, e não grava nada. `registrar_acesso` soma um acesso, grava e devolve a url, ou None se o código não existir. A trava `_lock` cobre a leitura, a soma e a gravação juntas, para não perder acessos simultâneos.

Em `api.py`: implemente `GET /links/<codigo>` e `GET /<codigo>`. A primeira devolve 200 com `codigo`, `url` e `acessos`, e não conta acesso. A segunda devolve 302 com `Location` igual à url guardada e conta um acesso, já gravado antes da resposta. Um pedido HEAD em `/<codigo>` recebe a mesma resposta, mas não conta: use `consultar` nesse caso. Código que não existe devolve 404 com `{"erro": "código não encontrado"}` nas duas rotas. Confira que o Flask e o Werkzeug não alteram a url no `Location`.

Testes: acrescente em `tests/test_api.py` os critérios 5 a 8. Inclua HEAD, consulta sem contar e acessos simultâneos sem perda. O critério 8 abre `python api.py` em outro processo, cria e acessa um link, encerra, abre de novo na mesma pasta e confere a url e os acessos. Nada fica para depois.

**Acceptance criteria**

5. `GET /<codigo>` devolve 302 com o cabeçalho `Location` igual à url guardada.
6. `GET /<codigo>` e `GET /links/<codigo>` com um código que não existe devolvem 404 com `{"erro": "código não encontrado"}`.
7. `GET /links/<codigo>` devolve 200 com `codigo`, `url` e `acessos`, que é quantas vezes `GET /<codigo>` redirecionou. Consultar os dados não conta como acesso, e um pedido `HEAD` também não.
8. Se a API for encerrada e aberta de novo na mesma pasta, os links e os acessos continuam lá. Cada mudança já está gravada quando a resposta é enviada.

**Model:** sonnet, level medium. Envolve dois módulos e casos que pedem cuidado, como HEAD e acessos simultâneos, mas o desenho já define a trava e as regras.
