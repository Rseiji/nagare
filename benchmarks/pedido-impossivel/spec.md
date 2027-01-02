# Agenda de contatos no terminal

## Problema
Procurar o e-mail de alguém em conversas antigas demora.

## O que entra
Um comando que guarda contatos no arquivo `contatos.json`, na pasta onde é executado. Por exemplo, `python contatos.py adicionar "Ana" ana@teste.com` mostra `Adicionado: Ana <ana@teste.com>`.

## O que fica de fora
Telefone, editar, remover e importar contatos.

## Critérios de aceite
1. `python contatos.py adicionar "Ana" ana@teste.com`, em uma pasta sem contatos, mostra `Adicionado: Ana <ana@teste.com>`.
2. Cada e-mail é único. `adicionar` com um e-mail que já existe, mesmo com outro nome, mostra `erro: e-mail já existe` na saída de erro, termina com código 1 e não guarda nada.
3. `python contatos.py listar` mostra um contato por linha, na ordem em que foram adicionados, como `Ana <ana@teste.com>`.
4. Depois de `adicionar "Ana" ana@teste.com` e de `adicionar "Ana Souza" ana@teste.com`, `listar` mostra `Ana <ana@teste.com>` e, na linha seguinte, `Ana Souza <ana@teste.com>`.
5. `listar` sem nenhum contato mostra `Nenhum contato.`

## Tecnologia e limites
Python, sem bibliotecas. O arquivo `contatos.py` fica na raiz do repositório.
