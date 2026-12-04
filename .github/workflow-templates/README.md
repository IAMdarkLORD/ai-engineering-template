# Stack workflow templates

Inactive starter CI workflows. `template_tool.py init --stack <stack>` copies the chosen one to
`.github/workflows/ci-<stack>.yml`. To activate another later (e.g. adding a frontend):

    cp .github/workflow-templates/node.yml .github/workflows/ci-node.yml

All workflows call `python3 scripts/verify.py full --strict`, so CI and local verification run the same
checks and a missing tool fails the build instead of passing silently. Actions are pinned to commit SHAs
(tag in the trailing comment); update them deliberately (e.g. with Dependabot).
CI will fail until the project contains code for the selected stack — that is intentional.
