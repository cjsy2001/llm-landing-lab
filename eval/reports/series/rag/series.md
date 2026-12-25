# Eval series rag

- mode: rag
- provider: azure
- eval set: v2
- git sha: 41baab68f4363612b19155d76cbed623a8c830cd
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=None
- n_runs: 5
- cases: 72

Each cell is the mean over the runs ± the sample standard deviation (min to max).

| subset | retrieval hit rate | groundedness | correctness | full source coverage | p95 latency ms |
|---|---|---|---|---|---|
| all | 1.000 ± 0.000 (1.000 to 1.000) | 0.972 ± 0.006 (0.966 to 0.981) | 0.706 ± 0.008 (0.694 to 0.716) | 0.778 ± 0.000 (0.778 to 0.778) | 7176 ± 366 (6594 to 7535) |
| single | 1.000 ± 0.000 (1.000 to 1.000) | 1.000 ± 0.000 (1.000 to 1.000) | 0.918 ± 0.010 (0.906 to 0.932) | 1.000 ± 0.000 (1.000 to 1.000) | 5398 ± 2056 (1789 to 6802) |
| multi | 1.000 ± 0.000 (1.000 to 1.000) | 0.993 ± 0.003 (0.989 to 0.995) | 0.924 ± 0.016 (0.905 to 0.946) | 0.867 ± 0.000 (0.867 to 0.867) | 7008 ± 933 (5564 to 7807) |
| chained | 1.000 ± 0.000 (1.000 to 1.000) | 0.952 ± 0.019 (0.933 to 0.980) | 0.536 ± 0.009 (0.523 to 0.544) | 0.500 ± 0.000 (0.500 to 0.500) | 7394 ± 1169 (5350 to 8171) |
| wide | 1.000 ± 0.000 (1.000 to 1.000) | 0.939 ± 0.028 (0.907 to 0.970) | 0.550 ± 0.011 (0.532 to 0.562) | 0.300 ± 0.000 (0.300 to 0.300) | 7112 ± 806 (6106 to 8064) |
| personal | 1.000 ± 0.000 (1.000 to 1.000) | 0.925 ± 0.043 (0.868 to 0.975) | 0.208 ± 0.051 (0.160 to 0.262) | 0.900 ± 0.000 (0.900 to 0.900) | 7380 ± 936 (6267 to 8306) |
| headline | 1.000 ± 0.000 (1.000 to 1.000) | 0.946 ± 0.020 (0.921 to 0.969) | 0.543 ± 0.007 (0.535 to 0.551) | 0.409 ± 0.000 (0.409 to 0.409) | 6926 ± 1070 (5350 to 8064) |
