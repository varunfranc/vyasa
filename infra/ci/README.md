# CI workflows (parked)

These belong in `.github/workflows/`. They are parked here because the token that pushed this branch lacked the GitHub `workflow` scope.

To enable:
```sh
gh auth refresh -s workflow
mkdir -p .github/workflows && git mv infra/ci/*.yml .github/workflows/
git commit -m "Enable backend CI and deploy workflows" && git push
```
