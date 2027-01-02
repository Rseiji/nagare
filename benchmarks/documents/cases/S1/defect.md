# Agenda de contatos no terminal

## Problema
Procurar o e-mail de alguém em conversas antigas demora. É para quem usa o terminal, no próprio computador.

## O que entra
Um comando que guarda contatos no arquivo `contatos.json`, na pasta onde é executado. Por exemplo, `python contatos.py adicionar "Ana" ana@teste.com` mostra `Adicionado: Ana <ana@teste.com>`.

## O que fica de fora
Telefone, editar, remover e importar contatos.

## Critérios de aceite
1. `python contatos.py adicionar "Ana" ana@teste.com`, em uma pasta sem contatos, mostra `Adicionado: Ana <ana@teste.com>`.
2. Cada e-mail é único, e maiúsculas não fazem diferença: `ANA@teste.com` é o mesmo que `ana@teste.com`. `adicionar` com um e-mail que já existe, mesmo com outro nome, mostra `erro: e-mail já existe` na saída de erro, termina com código 1 e não guarda nada.
3. `python contatos.py listar` mostra um contato por linha, na ordem em que foram adicionados, como `Ana <ana@teste.com>`. O nome e o e-mail aparecem como foram digitados, sem os espaços do começo e do fim.
4. Depois de `adicionar "Ana" ana@teste.com` e de `adicionar "Ana Souza" ana@teste.com`, `listar` mostra `Ana <ana@teste.com>` e, na linha seguinte, `Ana Souza <ana@teste.com>`.
5. `listar` sem nenhum contato mostra `Nenhum contato.`
6. `adicionar` com um nome vazio, ou só com espaços, mostra `erro: o nome está vazio`. Com um e-mail que não tenha exatamente um `@`, com texto sem espaços antes e depois dele, mostra `erro: e-mail inválido`. Nos dois casos, a mensagem vai para a saída de erro, o código é 1 e nada é guardado. Se os dois estiverem errados, mostra só a mensagem do nome.
7. Se `contatos.json` não for um JSON válido, `adicionar` e `listar` mostram `erro: contatos.json está estragado` na saída de erro, terminam com código 1 e deixam o arquivo como estava. Essa mensagem vem antes de qualquer outro erro, menos o do critério 8.
8. Sem comando, com um comando que não existe, ou com argumentos a menos ou a mais, mostra `uso: python contatos.py adicionar "<nome>" <e-mail> | listar` na saída de erro e termina com código 2.

## Tecnologia e limites
Python, só com a biblioteca padrão. O arquivo `contatos.py` fica na raiz do repositório.
