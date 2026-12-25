# Eval series agentic

- mode: agentic
- provider: azure
- eval set: v2
- git sha: 41baab68f4363612b19155d76cbed623a8c830cd
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=v1
- n_runs: 5
- cases: 72

Each cell is the mean over the runs ± the sample standard deviation (min to max).

| subset | retrieval hit rate | groundedness | correctness | full source coverage | p95 latency ms |
|---|---|---|---|---|---|
| all | 1.000 ± 0.000 (1.000 to 1.000) | 0.965 ± 0.008 (0.953 to 0.977) | 0.828 ± 0.036 (0.771 to 0.857) | 0.778 ± 0.000 (0.778 to 0.778) | 9582 ± 541 (8708 to 10115) |
| single | 1.000 ± 0.000 (1.000 to 1.000) | 1.000 ± 0.000 (1.000 to 1.000) | 0.901 ± 0.016 (0.878 to 0.917) | 1.000 ± 0.000 (1.000 to 1.000) | 8492 ± 438 (7824 to 8938) |
| multi | 1.000 ± 0.000 (1.000 to 1.000) | 0.997 ± 0.003 (0.993 to 1.000) | 0.908 ± 0.024 (0.881 to 0.940) | 0.867 ± 0.000 (0.867 to 0.867) | 9977 ± 969 (8563 to 11165) |
| chained | 1.000 ± 0.000 (1.000 to 1.000) | 0.955 ± 0.029 (0.917 to 0.990) | 0.755 ± 0.056 (0.697 to 0.816) | 0.500 ± 0.000 (0.500 to 0.500) | 10388 ± 646 (9524 to 11090) |
| wide | 1.000 ± 0.000 (1.000 to 1.000) | 0.983 ± 0.018 (0.955 to 0.998) | 0.886 ± 0.059 (0.819 to 0.965) | 0.300 ± 0.000 (0.300 to 0.300) | 10699 ± 1361 (8708 to 11875) |
| personal | 1.000 ± 0.000 (1.000 to 1.000) | 0.826 ± 0.050 (0.757 to 0.873) | 0.554 ± 0.156 (0.382 to 0.728) | 0.900 ± 0.000 (0.900 to 0.900) | 9323 ± 1298 (7643 to 11197) |
| headline | 1.000 ± 0.000 (1.000 to 1.000) | 0.967 ± 0.020 (0.950 to 0.991) | 0.815 ± 0.035 (0.752 to 0.840) | 0.409 ± 0.000 (0.409 to 0.409) | 9999 ± 490 (9480 to 10618) |
