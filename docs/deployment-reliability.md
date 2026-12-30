# Deployment reliability

The GPT deployment prompts use one checked command

```text
python -X utf8 -m idea_collector --ensure --port 8766
```

`--ensure` reuses only a live listener whose database path, PID and instance
match. It selects an available loopback port when 8766 is occupied. It returns
the URL, canonical database path, PID, instance, working directory, counts and
restart command only after checking `/api/health`, `/api/state`, the dashboard
HTML and all static assets. The prompt library and the README are checked for
exact deployment-block parity.

Run the local smoke test from the repository root

```powershell
python -X utf8 tools/check_deployments.py --trials 6 --workers 2
```

Run the P99 gate

```powershell
python -X utf8 tools/check_deployments.py --trials 300 --workers 4 `
  --output _local/deployment-300.json
```

Each trial uses an isolated copy of the collector. It covers fresh and
prepopulated databases, default, relative and absolute paths, free, occupied
and dynamic ports, repeated `--ensure`, Unicode and special path characters,
host-file sentinels, database sentinels, API identity and dashboard assets.
Services are stopped only after the PID and instance are read back from that
trial's private database.

The latency value is the 99th sorted trial duration. It includes fixture
creation, two CLI invocations, endpoint and asset verification, and cleanup
on the test machine. It excludes GitHub, model and scheduler network calls.
The zero-failure gate requires at least 299 trials. The report also gives the
exact one-sided 95% lower bound under an IID Bernoulli assumption. This is a
qualification signal for the local deployment path, not a guarantee of model
behavior or internet availability.

Observed on Windows 11 with four workers

| Python | Trials | Passed | Failed | Observed pass rate | P99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3.14.7 | 300 | 300 | 0 | 100% | 3.0281 s |
| 3.12.10 | 300 | 300 | 0 | 100% | 2.6720 s |
| GitHub Actions Windows Server 2025, Python 3.12.10 | 300 | 300 | 0 | 100% | 2.1720 s |

Both runs have `lower_95_if_iid = 0.9900639181`, which is above 99% under the
stated statistical assumption.

The unit suite also checks prompt parity, startup races, copied databases,
relative paths, identity changes, invalid arguments and loopback origin
checks.

The manual GitHub Actions run completed successfully at
[run 52710682258](https://github.com/Vuiora/idea-auto-collector/actions/runs/52710682258).
