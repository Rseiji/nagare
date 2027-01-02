"""Define o que é uma palavra, conta e ordena.

Não conhece arquivos, argumentos nem tela.
"""

import re
import unicodedata
from collections import Counter

WORD_PATTERN = re.compile(r"[^\W_]+")


def contar(texto: str) -> Counter[str]:
    """Conta as palavras do texto.

    Junta cada letra ao seu acento (forma NFC), passa para minúsculas e acha as
    sequências de letras ou números, sem o sublinhado.
    """
    normalized = unicodedata.normalize("NFC", texto).lower()
    return Counter(WORD_PATTERN.findall(normalized))


def mais_repetidas(contagem: Counter[str], n: int) -> list[tuple[str, int]]:
    """Devolve as n palavras mais repetidas, com a quantidade de cada uma.

    Ordena por quantidade decrescente e, no empate, por ordem alfabética, que ignora o
    acento primeiro e só o usa para desempatar. Se n passar do número de palavras
    diferentes, devolve todas.
    """
    return sorted(contagem.items(), key=_ranking_key)[:n]


def _ranking_key(item: tuple[str, int]) -> tuple[int, str, str]:
    word, count = item
    decomposed = unicodedata.normalize("NFD", word)
    unaccented = "".join(char for char in decomposed if not unicodedata.combining(char))
    return -count, unaccented, word
