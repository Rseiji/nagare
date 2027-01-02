import unicodedata
from collections import Counter

from contador.palavras import contar, mais_repetidas


def test_punctuation_and_spaces_separate_words() -> None:
    assert contar("um,dois.três!\n\tquatro-cinco") == Counter(
        ["um", "dois", "três", "quatro", "cinco"]
    )


def test_case_is_ignored() -> None:
    assert contar("Água ÁGUA água") == Counter({"água": 3})


def test_decomposed_accents_match_composed_ones() -> None:
    decomposed = unicodedata.normalize("NFD", "ação")
    assert contar(f"ação {decomposed}") == Counter({"ação": 2})


def test_numbers_are_words_and_underscore_separates() -> None:
    assert contar("sala_12 b2 12") == Counter({"12": 2, "sala": 1, "b2": 1})


def test_text_without_words() -> None:
    assert contar("") == Counter()
    assert contar(" ... _ !") == Counter()


def test_higher_counts_come_first() -> None:
    assert mais_repetidas(contar("a b b c c c"), 2) == [("c", 3), ("b", 2)]


def test_ties_are_alphabetical_ignoring_accents_first() -> None:
    words = [word for word, _ in mais_repetidas(contar("uva água é e pera"), 5)]
    assert words == ["água", "e", "é", "pera", "uva"]


def test_n_larger_than_distinct_words_returns_all() -> None:
    assert mais_repetidas(contar("b a"), 10) == [("a", 1), ("b", 1)]
