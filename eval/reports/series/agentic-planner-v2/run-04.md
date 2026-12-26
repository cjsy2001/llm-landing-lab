# Eval run 2026-12-26T21-22-56Z-agentic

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
| all | 72 | 1.000 | 0.958 | 0.838 | 10745 |
| single | 25 | 1.000 | 1.000 | 0.929 | 8656 |
| multi | 15 | 1.000 | 0.979 | 0.887 | 12683 |
| chained | 12 | 1.000 | 0.947 | 0.746 | 5585 |
| wide | 10 | 1.000 | 0.960 | 0.826 | 11537 |
| personal | 10 | 1.000 | 0.832 | 0.660 | 8358 |
| headline | 22 | 1.000 | 0.953 | 0.782 | 8517 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.500 | 4524 | no |
| EC-003 | true | 1.000 | 0.900 | 1859 | no |
| EC-005 | true | 1.000 | 0.720 | 6256 | no |
| EC-006 | true | 1.000 | 1.000 | 3570 | no |
| EC-007 | true | 1.000 | 1.000 | 7232 | no |
| EC-008 | true | 1.000 | 1.000 | 2668 | no |
| EC-009 | true | 1.000 | 1.000 | 5756 | no |
| EC-010 | true | 1.000 | 1.000 | 7925 | no |
| EC-011 | true | 1.000 | 1.000 | 2442 | no |
| EC-012 | true | 1.000 | 1.000 | 2307 | no |
| EC-013 | true | 1.000 | 0.800 | 2530 | no |
| EC-014 | true | 1.000 | 1.000 | 7033 | no |
| EC-015 | true | 1.000 | 1.000 | 7968 | no |
| EC-017 | true | 1.000 | 0.800 | 3361 | no |
| EC-018 | true | 1.000 | 1.000 | 2744 | no |
| EC-019 | true | 1.000 | 1.000 | 2279 | no |
| EC-021 | true | 1.000 | 1.000 | 2393 | no |
| EC-022 | true | 1.000 | 1.000 | 2539 | no |
| EC-024 | true | 1.000 | 1.000 | 8656 | no |
| EC-025 | true | 1.000 | 1.000 | 2565 | no |
| EC-026 | true | 1.000 | 1.000 | 2409 | no |
| EC-027 | true | 1.000 | 0.900 | 3237 | no |
| EC-028 | true | 1.000 | 0.600 | 2868 | no |
| EC-029 | true | 1.000 | 1.000 | 11059 | no |
| EC-030 | true | 1.000 | 1.000 | 3189 | no |
| EC-032 | true | 1.000 | 1.000 | 2633 | no |
| EC-033 | true | 1.000 | 0.700 | 2289 | no |
| EC-034 | true | 0.900 | 0.100 | 6238 | no |
| EC-036 | true | 1.000 | 1.000 | 2805 | no |
| EC-037 | true | 1.000 | 1.000 | 3326 | no |
| EC-038 | true | 1.000 | 1.000 | 3605 | no |
| EC-040 | true | 1.000 | 1.000 | 2841 | no |
| EC-041 | true | 0.870 | 0.720 | 2221 | no |
| EC-043 | true | 1.000 | 1.000 | 8754 | no |
| EC-044 | true | 1.000 | 1.000 | 3469 | no |
| EC-045 | true | 1.000 | 1.000 | 2769 | no |
| EC-046 | true | 1.000 | 1.000 | 6228 | no |
| EC-047 | true | 1.000 | 1.000 | 2509 | no |
| EC-048 | true | 1.000 | 1.000 | 12683 | no |
| EC-050 | true | 0.920 | 0.780 | 10745 | no |
| HC-001 | true | 1.000 | 0.900 | 5316 | no |
| HC-002 | true | 1.000 | 1.000 | 5585 | no |
| HC-003 | true | 1.000 | 1.000 | 3758 | no |
| HC-004 | true | 0.600 | 0.200 | 5408 | no |
| HC-005 | true | 1.000 | 0.880 | 3227 | no |
| HC-006 | true | 1.000 | 1.000 | 3969 | no |
| HC-007 | true | 1.000 | 1.000 | 2285 | no |
| HC-008 | true | 1.000 | 0.700 | 2312 | no |
| HC-009 | true | 0.920 | 0.550 | 2592 | no |
| HC-010 | true | 0.840 | 0.120 | 3478 | no |
| HC-011 | true | 1.000 | 1.000 | 3145 | no |
| HC-012 | true | 1.000 | 0.600 | 3054 | no |
| HC-013 | true | 0.900 | 0.000 | 11537 | no |
| HC-014 | true | 1.000 | 1.000 | 3978 | no |
| HC-015 | true | 0.920 | 0.840 | 3910 | no |
| HC-016 | true | 0.950 | 0.920 | 8517 | no |
| HC-017 | true | 1.000 | 1.000 | 3463 | no |
| HC-018 | true | 1.000 | 1.000 | 3852 | no |
| HC-019 | true | 1.000 | 1.000 | 8428 | no |
| HC-020 | true | 1.000 | 1.000 | 7708 | no |
| HC-021 | true | 0.830 | 0.500 | 4398 | no |
| HC-022 | true | 1.000 | 1.000 | 3229 | no |
| HC-023 | true | 1.000 | 0.200 | 8358 | no |
| HC-024 | true | 1.000 | 1.000 | 3660 | no |
| HC-025 | true | 1.000 | 1.000 | 7671 | no |
| HC-026 | true | 1.000 | 1.000 | 2143 | no |
| HC-027 | true | 0.300 | 0.000 | 7132 | no |
| HC-028 | true | 0.950 | 0.950 | 4280 | no |
| HC-029 | true | 0.500 | 0.500 | 8328 | no |
| HC-030 | true | 1.000 | 0.750 | 3114 | no |
| HC-031 | true | 0.670 | 0.200 | 2901 | no |
| HC-032 | true | 0.900 | 1.000 | 8281 | no |
