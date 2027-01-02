# Contador de palavras

## Problema
Saber quantas palavras um texto tem, e quais mais se repetem, exige abrir um editor ou contar à mão. É para quem escreve textos e usa o terminal.

## O que entra
Um comando que recebe um arquivo de texto e mostra o total de palavras. Com `--top N`, mostra também as N palavras mais repetidas.

Uma palavra é uma sequência de letras ou números, com ou sem acento. Qualquer outro caractere separa palavras, também o hífen, o apóstrofo e o sublinhado: `guarda-chuva` são duas. Maiúsculas e minúsculas contam como a mesma, e as palavras aparecem em minúsculas.

Exemplo, para um arquivo com o texto `O gato viu o rato. O rato fugiu!`:

```
$ python3 -m contador texto.txt --top 2
Total: 8
o: 3
rato: 2
```

## O que fica de fora
- Outros formatos, como PDF e Word.
- Mais de um arquivo por vez.
- Ignorar palavras comuns, como artigos.
- Gravar o resultado em um arquivo.

## Critérios de aceite
1. Para um arquivo com `O gato viu o rato. O rato fugiu!`, `python3 -m contador texto.txt` mostra só a linha `Total: 8` e termina com código 0.
2. Para um arquivo vazio, o comando mostra só a linha `Total: 0` e termina com código 0, com ou sem `--top`.
3. Se o arquivo não existe, o comando mostra `Arquivo não encontrado: ` seguido do caminho recebido, na saída de erro, não mostra nada na saída normal e termina com código 1.
4. Para o arquivo do critério 1, `--top 2` mostra as linhas `Total: 8`, `o: 3` e `rato: 2`, nessa ordem. Se N for maior que a quantidade de palavras diferentes, mostra todas.
5. Quando duas palavras aparecem o mesmo número de vezes, a que vem antes em ordem alfabética aparece primeiro, e um acento não muda essa ordem: para um arquivo com `uva pera uva pera`, `--top 2` mostra `Total: 4`, `pera: 2` e `uva: 2`, nessa ordem. Se só o acento for diferente, a palavra sem acento vem antes.
6. Com `--top 0`, ou com um valor que não seja um número inteiro maior que zero, o comando mostra uma mensagem na saída de erro, não mostra nada na saída normal e termina com código 2. O texto dessa mensagem é livre.
7. Se o caminho for uma pasta, se faltar permissão de leitura ou se o arquivo não estiver em UTF-8, o comando mostra `Não foi possível ler: ` seguido do caminho recebido, na saída de erro, não mostra nada na saída normal e termina com código 1.

## Tecnologia e limites
- Python 3.12, só com a biblioteca padrão.
- O pacote se chama `contador` e roda com `python3 -m contador`.
- Os arquivos são lidos em UTF-8.
