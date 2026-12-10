# Submission links

Git repository URL — https://github.com/czppzsf/mini-incident-tracker

Public application URL — Pending verification on a demo host.

After both checks pass, replace the pending lines with the two verified addresses. For a private repository, confirm the instructor has accepted access.

## Publish the Git bundle

On a machine with Git and GitHub CLI, extract the package and run the following from the folder containing the bundle. Finish GitHub sign-in on its own page.

```powershell
git clone .\mini-incident-tracker.bundle incident-git
cd incident-git
gh auth login --hostname github.com --web --git-protocol https
gh repo create mini-incident-tracker --public --source . --remote origin --push
gh repo view --json url -q '.url'
```

The public option makes the synthetic project accessible to the instructor. For a private repository, use `--private` and grant the instructor access in the repository settings.
