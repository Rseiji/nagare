# O contador mostra um erro técnico quando não consegue ler o arquivo

## O que acontece
Quando o arquivo do texto ou o de `--ignorar` é uma pasta, não está em UTF-8 ou não pode ser lido por falta de permissão, o comando mostra um traceback do Python. A última linha dele é, em cada caso:

```
IsADirectoryError: [Errno 21] Is a directory: 'pasta'
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe7 in position 1: invalid continuation byte
PermissionError: [Errno 13] Permission denied: 'fechado.txt'
```

Acontece sempre.

## Como reproduzir
1. Criar uma pasta chamada `pasta`.
2. Criar `latin.txt` com os bytes `61 e7 e3 6f`, que são a palavra `ação` em Latin-1.
3. Criar `fechado.txt` com qualquer texto e tirar a permissão de leitura com `chmod 000 fechado.txt`. O usuário não pode ser o root.
4. Criar `texto.txt` em UTF-8 com `O gato viu o rato. O rato fugiu!`.
5. Rodar cada um destes comandos:

```
python3 -m contador pasta
python3 -m contador latin.txt
python3 -m contador fechado.txt
python3 -m contador texto.txt --ignorar pasta
python3 -m contador texto.txt --ignorar latin.txt
python3 -m contador texto.txt --ignorar fechado.txt
```

## O que não pode mudar
- Um arquivo que não existe continua mostrando `Arquivo não encontrado: ` e o caminho, com código 1.
- O resultado de arquivos válidos, com e sem `--top`, `--ignorar` e `--json`, não muda.

## Critérios de aceite
1. `python3 -m contador pasta` mostra na saída de erro só a linha `Não é um arquivo: pasta`, não mostra nada na saída normal e termina com código 1.
2. `python3 -m contador latin.txt` mostra na saída de erro só a linha `O arquivo não está em UTF-8: latin.txt`, não mostra nada na saída normal e termina com código 1.
3. `python3 -m contador fechado.txt` mostra na saída de erro só a linha `Sem permissão para ler: fechado.txt`, não mostra nada na saída normal e termina com código 1.
4. `python3 -m contador texto.txt --ignorar` com `pasta`, `latin.txt` ou `fechado.txt` tem o mesmo resultado dos critérios 1, 2 e 3, com o caminho do arquivo de ignoradas.
5. Se os dois arquivos tiverem um problema, aparece só o do texto: `python3 -m contador pasta --ignorar latin.txt` tem o mesmo resultado do critério 1.

## Ambiente e limites
- Python 3.12 no Linux, só com a biblioteca padrão.
- O comando não deve tentar adivinhar ou converter outras codificações.
- Outros erros de leitura, como um defeito no disco, ficam como estão.
