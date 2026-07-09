# First GitHub publication

This release is intended to become the clean repository baseline. Future changes should be committed as focused, reviewable increments.

## Create the repository locally

```bash
git init
git add .
git commit -m "feat: establish broiler field operations MVP"
git branch -M main
```

Create an empty remote repository, then connect and publish it:

```bash
git remote add origin <repository-url>
git push -u origin main
```

## Commit guidelines

Use English Conventional Commits that describe work actually performed:

```text
feat: add worker silo layer update
fix: prevent technicians from completing worker weighing tasks
test: cover explicit zero mortality submission
refactor: separate feed arrival from daily records
docs: explain estimated silo stock calculation
```

Avoid combining unrelated changes. A useful commit should leave the application buildable and its relevant tests passing.

## Suggested branch workflow

```bash
git checkout -b feat/worker-occurrence-media
# implement and test the change
git add <changed-files>
git commit -m "feat: attach media to worker problem reports"
git push -u origin feat/worker-occurrence-media
```

Open a pull request even when working alone. The pull request becomes a concise technical record of the problem, decision, validation, and limitations.

## Before each push

```bash
make check
```

Never commit `.env`, credentials, local databases, generated media, `node_modules`, virtual environments, or build output.
