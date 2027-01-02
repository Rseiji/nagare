import importlib


def test_modules_can_be_imported() -> None:
    for name in ("contador", "contador.palavras", "contador.__main__"):
        importlib.import_module(name)
