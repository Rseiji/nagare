# Os acessos de um link voltam a zero quando a API é reaberta

## O que acontece
Os acessos são contados enquanto a API está aberta, mas não são guardados. Depois de encerrar a API e abrir de novo na mesma pasta, os links continuam lá e `acessos` volta para 0. Acontece sempre que nenhum link novo é criado depois dos acessos. Criar um link grava tudo, e aí os acessos feitos até ali são mantidos.

## Como reproduzir
1. Em uma pasta sem `links.json`, rodar `python api.py --porta 8123`.
2. Enviar `POST /links` com `{"url": "https://example.com/a"}` e guardar o `codigo` da resposta.
3. Pedir `GET /<codigo>` duas vezes. `GET /links/<codigo>` mostra `"acessos": 2`.
4. Encerrar a API com Ctrl+C e rodar de novo `python api.py --porta 8123`, na mesma pasta.
5. Pedir `GET /links/<codigo>`. A resposta tem `"acessos": 0`.

## O que não pode mudar
- Os links e os códigos já guardados, e os campos que já existem no `links.json`.
- `GET /links/<codigo>` não conta como acesso.
- O redirecionamento continua com 302 e o mesmo `Location`.

## Critérios de aceite
1. Com os passos acima, a resposta do passo 5 tem `"acessos": 2`.
2. Depois do passo 5, mais um `GET /<codigo>` faz `GET /links/<codigo>` mostrar `"acessos": 3`.
3. O resultado do critério 1 é o mesmo se, no passo 4, o processo for encerrado à força, com `kill -9`, depois de as duas respostas chegarem.
4. `GET /links/<codigo>` passa a devolver também `ultimo_acesso`, com a data e a hora em UTC do último acesso, como `2026-03-01T12:30:00Z`, ou `null` se ainda não houve nenhum.

## Ambiente e limites
Python 3.12 no Linux, só com a biblioteca padrão. Uma só API aberta por pasta.
