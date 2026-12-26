# Eval run 2026-12-26T21-15-09Z-agentic

- mode: agentic
- provider: azure
- eval set: v2
- git sha: 1965cfa775bf2d226f469fa37c79c053f6d61427
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=v2
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 72 | 1.000 | 0.955 | 0.843 | 9463 |
| single | 25 | 1.000 | 1.000 | 0.922 | 8738 |
| multi | 15 | 1.000 | 1.000 | 0.940 | 8483 |
| chained | 12 | 1.000 | 0.973 | 0.812 | 7957 |
| wide | 10 | 1.000 | 0.900 | 0.826 | 14671 |
| personal | 10 | 1.000 | 0.807 | 0.552 | 10283 |
| headline | 22 | 1.000 | 0.940 | 0.819 | 9463 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.900 | 5007 | no |
| EC-003 | true | 1.000 | 0.900 | 2268 | no |
| EC-005 | true | 1.000 | 0.750 | 8738 | no |
| EC-006 | true | 1.000 | 1.000 | 2513 | no |
| EC-007 | true | 1.000 | 1.000 | 2574 | no |
| EC-008 | true | 1.000 | 0.900 | 2133 | no |
| EC-009 | true | 1.000 | 1.000 | 2301 | no |
| EC-010 | true | 1.000 | 1.000 | 8854 | no |
| EC-011 | true | 1.000 | 1.000 | 2299 | no |
| EC-012 | true | 1.000 | 0.950 | 7749 | no |
| EC-013 | true | 1.000 | 0.600 | 2898 | no |
| EC-014 | true | 1.000 | 1.000 | 2302 | no |
| EC-015 | true | 1.000 | 1.000 | 2392 | no |
| EC-017 | true | 1.000 | 0.800 | 3862 | no |
| EC-018 | true | 1.000 | 0.750 | 3068 | no |
| EC-019 | true | 1.000 | 1.000 | 2633 | no |
| EC-021 | true | 1.000 | 1.000 | 4093 | no |
| EC-022 | true | 1.000 | 1.000 | 2647 | no |
| EC-024 | true | 1.000 | 1.000 | 6486 | no |
| EC-025 | true | 1.000 | 1.000 | 2228 | no |
| EC-026 | true | 1.000 | 1.000 | 8518 | no |
| EC-027 | true | 1.000 | 0.800 | 2924 | no |
| EC-028 | true | 1.000 | 0.700 | 2355 | no |
| EC-029 | true | 1.000 | 1.000 | 2647 | no |
| EC-030 | true | 1.000 | 1.000 | 4154 | no |
| EC-032 | true | 1.000 | 1.000 | 3322 | no |
| EC-033 | true | 1.000 | 0.800 | 2653 | no |
| EC-034 | true | 1.000 | 0.800 | 7606 | no |
| EC-036 | true | 1.000 | 1.000 | 2941 | no |
| EC-037 | true | 1.000 | 1.000 | 7572 | no |
| EC-038 | true | 1.000 | 1.000 | 3493 | no |
| EC-040 | true | 1.000 | 1.000 | 4179 | no |
| EC-041 | true | 1.000 | 0.500 | 3660 | no |
| EC-043 | true | 1.000 | 1.000 | 5420 | no |
| EC-044 | true | 1.000 | 1.000 | 5756 | no |
| EC-045 | true | 1.000 | 1.000 | 2784 | no |
| EC-046 | true | 1.000 | 1.000 | 2970 | no |
| EC-047 | true | 1.000 | 1.000 | 6766 | no |
| EC-048 | true | 1.000 | 1.000 | 4054 | no |
| EC-050 | true | 1.000 | 1.000 | 8483 | no |
| HC-001 | true | 1.000 | 1.000 | 3806 | no |
| HC-002 | true | 1.000 | 1.000 | 3654 | no |
| HC-003 | true | 1.000 | 1.000 | 7769 | no |
| HC-004 | true | 1.000 | 1.000 | 3855 | no |
| HC-005 | true | 1.000 | 1.000 | 2557 | no |
| HC-006 | true | 1.000 | 1.000 | 7281 | no |
| HC-007 | true | 1.000 | 1.000 | 2657 | no |
| HC-008 | true | 1.000 | 0.600 | 3139 | no |
| HC-009 | true | 0.950 | 0.550 | 7957 | no |
| HC-010 | true | 0.860 | 0.080 | 2577 | no |
| HC-011 | true | 1.000 | 1.000 | 6954 | no |
| HC-012 | true | 0.860 | 0.520 | 4199 | no |
| HC-013 | true | 1.000 | 1.000 | 4393 | no |
| HC-014 | true | 1.000 | 1.000 | 7404 | no |
| HC-015 | true | 0.830 | 0.740 | 8991 | no |
| HC-016 | true | 0.670 | 0.330 | 3617 | no |
| HC-017 | true | 1.000 | 1.000 | 3630 | no |
| HC-018 | true | 0.830 | 0.660 | 9463 | no |
| HC-019 | true | 1.000 | 1.000 | 4043 | no |
| HC-020 | true | 0.920 | 0.780 | 2530 | no |
| HC-021 | true | 0.750 | 0.750 | 14671 | no |
| HC-022 | true | 1.000 | 1.000 | 8994 | no |
| HC-023 | true | 0.500 | 0.200 | 3237 | no |
| HC-024 | true | 0.330 | 0.400 | 7225 | no |
| HC-025 | true | 1.000 | 1.000 | 2255 | no |
| HC-026 | true | 1.000 | 0.500 | 10283 | no |
| HC-027 | true | 0.900 | 0.100 | 2353 | no |
| HC-028 | true | 0.990 | 0.200 | 10136 | no |
| HC-029 | true | 0.500 | 1.000 | 6175 | no |
| HC-030 | true | 0.950 | 0.720 | 3216 | no |
| HC-031 | true | 1.000 | 0.500 | 2583 | no |
| HC-032 | true | 0.900 | 0.900 | 7134 | no |
