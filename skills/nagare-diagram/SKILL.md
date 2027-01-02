---
name: nagare-diagram
description: Draws a diagram as an image, with a file that opens in Excalidraw. Use only when the user asks for a diagram or a drawing of something, such as a design, a flow or how a code works, and not on your own.
---

# Diagram

Show one idea in a drawing that someone understands in less than a minute. You say what the boxes are and what connects them. The command decides the places and makes the files.

## How to do it

1. Settle the question that the diagram answers, such as "what happens after I approve the spec?". If the request could mean two different drawings, ask.
2. Look at the source before you draw: the code, the spec, the design or the run. Draw only what you saw there. If something is a guess, leave it out or say so.
3. Write the description in a file with a clear name, such as `login-flow.json`. Use a temporary folder, or the folder that the user named.
4. Run `{{nagare}} diagram <file>`. If the command starts with `wsl.exe`, write the path the way WSL sees it, such as `/mnt/c/Users/...`. It creates an image, `.svg`, and an editable file, `.excalidraw`, with the same name.
5. Show the image. If you have a tool that sends or shows a file to the user, use it. If not, give the path of the image as a link.
6. In one or two sentences, say what to look at, and where the editable file is. It opens in excalidraw.com, with "Open".

## The description

```json
{
  "title": "How a part is built",
  "boxes": [
    {"id": "tests", "text": "An agent writes the tests", "group": "Agent"},
    {"id": "build", "text": "Another agent builds it", "group": "Agent"},
    {"id": "check", "text": "Check", "group": "Script"},
    {"id": "merge", "text": "Review and merge", "group": "You"}
  ],
  "arrows": [
    {"from": "tests", "to": "build"},
    {"from": "build", "to": "check"},
    {"from": "check", "to": "build", "text": "failed"},
    {"from": "check", "to": "merge", "text": "passed"}
  ]
}
```

- Boxes go from top to bottom, following the arrows. You do not choose places or sizes.
- `group` is optional. It gives a color to who or what the box belongs to, and the legend shows it.
- `text` in an arrow is optional. Use it when the arrow means a condition or carries something.

## Rules

- Use the language of the user, and few words in each box: a noun, or a verb and its object.
- Five to ten boxes are enough for most ideas. The command refuses more than 15. Then join what goes together, or make two diagrams.
- Do not put passwords, keys or personal data in it.
- If the command says that the file already exists, the user may have edited it. Use another name, and only use `--replace` if they agree to lose it.
- If the command fails for another reason, fix the description. Do not write the image or the Excalidraw file by hand.

The diagram is a picture of this moment. If what it shows changes, it does not change with it.
