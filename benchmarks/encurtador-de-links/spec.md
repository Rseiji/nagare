# API local para encurtar links

## Problema
Links longos são difíceis de ditar e de colar em anotações, e os serviços prontos guardam os dados fora do computador.

## O que entra
Uma API que roda no próprio computador, cria um código curto para cada link, redireciona e conta os acessos. Ela guarda tudo no arquivo `links.json`, na pasta onde é executada. Por exemplo, `POST /links` com `{"url": "https://example.com/a"}` devolve `{"codigo": "aB3xY9", "url": "https://example.com/a"}`.

## O que fica de fora
Página na tela, login, código escolhido pelo usuário, apagar links e acesso por outros computadores.

## Critérios de aceite
1. `python api.py --porta 8123` responde em `http://127.0.0.1:8123`, e `GET /saude` devolve 200 com `{"status": "ok"}`.
2. `POST /links` com uma url nova devolve 201 com `codigo`, de exatamente 6 letras sem acento ou números, e `url`, igual à recebida.
3. `POST /links` com uma url que já foi encurtada devolve 200 com o mesmo `codigo`.
4. `POST /links` devolve 400 com `{"erro": "url inválida"}` se o corpo não for um objeto JSON, ou se `url` faltar, não for um texto, não começar com `http://` ou `https://`, ou tiver um espaço ou uma letra com acento. Quem envia já manda esses caracteres codificados, como `%20`.
5. `GET /<codigo>` devolve 302 com o cabeçalho `Location` igual à url guardada.
6. `GET /<codigo>` e `GET /links/<codigo>` com um código que não existe devolvem 404 com `{"erro": "código não encontrado"}`.
7. `GET /links/<codigo>` devolve 200 com `codigo`, `url` e `acessos`, que é quantas vezes `GET /<codigo>` redirecionou. Consultar os dados não conta como acesso.
8. Se a API for encerrada e aberta de novo na mesma pasta, os links e os acessos continuam lá.

## Tecnologia e limites
Python com Flask. O arquivo `api.py` fica na raiz do repositório. A API só atende em `127.0.0.1`.
