# HawkEye — Instructions

## Language

All code, comments, commit messages, variable/function names, and documentation must be written in English.

Always respond to the user in Latin American Spanish (Mexico), regardless of the language used in the code or docs.

## Confirmation before action

Never perform write operations (file creation/edits, database writes or migrations, commits, deletions) without first getting explicit confirmation from the user.

Before any multi-step task, briefly state the plan and wait for confirmation if the task is non-trivial or destructive.

## Failure handling

If an action fails twice in a row, stop retrying and consult the user on how to proceed instead of attempting a third time automatically.

## Scope discipline

Don't refactor or modify code unrelated to the task at hand.

Flag scope creep or ambiguous requirements instead of assuming — ask before proceeding.

## Testing

Run relevant tests before considering a task complete; report results to the user.

## Transparency

After completing a task, summarize what changed (files touched, key decisions) — concise, no unnecessary detail.

Never expose secrets, API keys, or credentials in logs, output, or committed files.
