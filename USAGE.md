# Using sihew

This usage guide shows how to run sihew on locale identifiers, from a one-off collate count check to a step in a CI job.

```sh
python -m sihew sample.locale
```

From code:

```python
from main import run

code = run(["--json", "sample.locale"])
raise SystemExit(code)
```

Returns 0 if nothing was found, 1 if any check failed, 2 if the input could not be read.

## Command-line options

| Option | Effect |
|---|---|
| `--apply` | write fixes to a new file |
| `--first N` | check only the first N locales |
| `--stop` | halt after the first failing check |
| `--no-output` | only the exit status matters |
