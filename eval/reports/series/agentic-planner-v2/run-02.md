# Eval run 2026-12-26T21-07-18Z-agentic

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
| all | 72 | 1.000 | 0.978 | 0.829 | 9704 |
| single | 25 | 1.000 | 1.000 | 0.935 | 3384 |
| multi | 15 | 1.000 | 1.000 | 0.927 | 10085 |
| chained | 12 | 1.000 | 0.961 | 0.783 | 9928 |
| wide | 10 | 1.000 | 0.960 | 0.872 | 9704 |
| personal | 10 | 1.000 | 0.930 | 0.430 | 9867 |
| headline | 22 | 1.000 | 0.960 | 0.823 | 9704 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.800 | 5346 | no |
| EC-003 | true | 1.000 | 0.800 | 2366 | no |
| EC-005 | true | 1.000 | 0.750 | 1802 | no |
| EC-006 | true | 1.000 | 1.000 | 2205 | no |
| EC-007 | true | 1.000 | 0.800 | 2343 | no |
| EC-008 | true | 1.000 | 1.000 | 2389 | no |
| EC-009 | true | 1.000 | 1.000 | 2665 | no |
| EC-010 | true | 1.000 | 1.000 | 3384 | no |
| EC-011 | true | 1.000 | 1.000 | 2291 | no |
| EC-012 | true | 1.000 | 1.000 | 3380 | no |
| EC-013 | true | 1.000 | 1.000 | 2657 | no |
| EC-014 | true | 1.000 | 1.000 | 2163 | no |
| EC-015 | true | 1.000 | 1.000 | 2579 | no |
| EC-017 | true | 1.000 | 0.900 | 2207 | no |
| EC-018 | true | 1.000 | 0.900 | 2817 | no |
| EC-019 | true | 1.000 | 1.000 | 1937 | no |
| EC-021 | true | 1.000 | 1.000 | 2239 | no |
| EC-022 | true | 1.000 | 1.000 | 2565 | no |
| EC-024 | true | 1.000 | 1.000 | 2154 | no |
| EC-025 | true | 1.000 | 1.000 | 2506 | no |
| EC-026 | true | 1.000 | 1.000 | 2346 | no |
| EC-027 | true | 1.000 | 0.920 | 2487 | no |
| EC-028 | true | 1.000 | 0.500 | 2279 | no |
| EC-029 | true | 1.000 | 1.000 | 2952 | no |
| EC-030 | true | 1.000 | 1.000 | 2897 | no |
| EC-032 | true | 1.000 | 1.000 | 2151 | no |
| EC-033 | true | 1.000 | 0.600 | 2762 | no |
| EC-034 | true | 1.000 | 0.800 | 2128 | no |
| EC-036 | true | 1.000 | 1.000 | 2158 | no |
| EC-037 | true | 1.000 | 1.000 | 2338 | no |
| EC-038 | true | 1.000 | 1.000 | 3775 | no |
| EC-040 | true | 1.000 | 1.000 | 2679 | no |
| EC-041 | true | 1.000 | 0.500 | 2447 | no |
| EC-043 | true | 1.000 | 1.000 | 2242 | no |
| EC-044 | true | 1.000 | 1.000 | 3033 | no |
| EC-045 | true | 1.000 | 1.000 | 3556 | no |
| EC-046 | true | 1.000 | 1.000 | 3604 | no |
| EC-047 | true | 1.000 | 1.000 | 2507 | no |
| EC-048 | true | 1.000 | 1.000 | 4171 | no |
| EC-050 | true | 1.000 | 1.000 | 10085 | no |
| HC-001 | true | 0.900 | 0.800 | 2433 | no |
| HC-002 | true | 1.000 | 1.000 | 8861 | no |
| HC-003 | true | 1.000 | 1.000 | 2275 | no |
| HC-004 | true | 0.830 | 0.500 | 3856 | no |
| HC-005 | true | 1.000 | 1.000 | 2913 | no |
| HC-006 | true | 1.000 | 1.000 | 7469 | no |
| HC-007 | true | 1.000 | 1.000 | 6057 | no |
| HC-008 | true | 0.950 | 0.400 | 3283 | no |
| HC-009 | true | 0.930 | 0.860 | 9928 | no |
| HC-010 | true | 1.000 | 0.000 | 3305 | no |
| HC-011 | true | 1.000 | 1.000 | 6378 | no |
| HC-012 | true | 0.920 | 0.840 | 3570 | no |
| HC-013 | true | 1.000 | 1.000 | 3732 | no |
| HC-014 | true | 1.000 | 1.000 | 7948 | no |
| HC-015 | true | 1.000 | 0.800 | 4742 | no |
| HC-016 | true | 1.000 | 0.667 | 2991 | no |
| HC-017 | true | 1.000 | 1.000 | 3140 | no |
| HC-018 | true | 1.000 | 1.000 | 9704 | no |
| HC-019 | true | 1.000 | 1.000 | 3658 | no |
| HC-020 | true | 1.000 | 1.000 | 4040 | no |
| HC-021 | true | 0.600 | 0.250 | 3436 | no |
| HC-022 | true | 1.000 | 1.000 | 4813 | no |
| HC-023 | true | 0.950 | 0.000 | 4265 | no |
| HC-024 | true | 0.750 | 0.700 | 9513 | no |
| HC-025 | true | 1.000 | 0.600 | 2674 | no |
| HC-026 | true | 1.000 | 0.500 | 3436 | no |
| HC-027 | true | 0.770 | 0.180 | 3133 | no |
| HC-028 | true | 1.000 | 0.200 | 4680 | no |
| HC-029 | true | 1.000 | 0.500 | 9867 | no |
| HC-030 | true | 0.980 | 0.620 | 3674 | no |
| HC-031 | true | 0.900 | 0.000 | 2815 | no |
| HC-032 | true | 0.950 | 1.000 | 8361 | no |
