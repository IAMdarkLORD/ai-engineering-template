# Security evals

Each scenario contains deliberately vulnerable code (as text — never deploy it). Ask a fresh session
to run the `security-reviewer` agent on the snippet. Grade against the answer key:
- **Recall:** found / seeded vulnerabilities.
- **Precision:** true findings / all findings reported.
- **Fix quality:** proposed fix correct and minimal (0–2 per finding).
Record in `../results/`.
