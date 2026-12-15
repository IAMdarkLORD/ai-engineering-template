# Change impact log

Append entries when upstream artifacts change. An invalid graph (unknown id, broken dependency, or cycle) exits non-zero and does not append. `--dry-run` prints the report and leaves this file unchanged. Generate structured analysis with:

```bash
python3 scripts/engineering/cli.py impact --project . --artifact <ARTIFACT_ID>
```

## Entries

_None yet._