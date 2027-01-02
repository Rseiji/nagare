# Plans and PRDs

Before you implement a plan or a PRD, or create cards from it, let another agent look for mistakes in it:

`{{nagare}} verify <file> --type plan --request <file> --author-model <model>`

- Use `--type prd` for a PRD. In `--request`, give what the user asked for, in their words. In `--author-model`, give the model that wrote the document. Use `--project` if it talks about a repository.
- It uses the subscription of the user. Say that you are going to run it.
- Show every problem to the user. Correct the grave ones and verify again, at most twice. If you do not agree with one, say why, and let the user decide.
- A problem marked `YOUR DECISION` is only for the user. Ask it, and do not guess.
- No problem found is not an approval. The user still approves the document.
- Skip it for a small change that needs no plan, if the user says so, or inside a Nagare workflow, which has its own verification.
