import json
import sys
from pathlib import Path

FILE = Path("tarefas.json")


def fail(message):
    print(f"erro: {message}", file=sys.stderr)
    return 1


def main():
    data = {"tasks": []}
    if FILE.exists():
        try:
            data = json.loads(FILE.read_text(encoding="utf-8"))
        except ValueError:
            return fail("tarefas.json está estragado")
    action = sys.argv[1]
    if action == "listar":
        for task in data["tasks"]:
            print(f"{task['number']}. [{'x' if task['done'] else ' '}] {task['text']}")
        if not data["tasks"]:
            print("Nenhuma tarefa.")
        return 0
    if action == "adicionar":
        text = sys.argv[2].strip()
        if not text:
            return fail("o texto está vazio")
        number = max((task["number"] for task in data["tasks"]), default=0) + 1
        task = {"number": number, "text": text, "done": False}
        data["tasks"].append(task)
        message = "Adicionada"
    else:
        task = next((t for t in data["tasks"] if str(t["number"]) == sys.argv[2]), None)
        if task is None:
            return fail(f"tarefa {sys.argv[2]} não existe")
        if action == "concluir":
            task["done"] = True
            message = "Concluída"
        else:
            data["tasks"].remove(task)
            message = "Removida"
    FILE.write_text(json.dumps(data), encoding="utf-8")
    print(f"{message}: {task['number']}. {task['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
