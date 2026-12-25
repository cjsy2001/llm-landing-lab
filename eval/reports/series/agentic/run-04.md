# Eval run 2026-12-25T21-55-56Z-agentic

- mode: agentic
- provider: azure
- eval set: v2
- git sha: 41baab68f4363612b19155d76cbed623a8c830cd
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=v1
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 72 | 1.000 | 0.967 | 0.836 | 9524 |
| single | 25 | 1.000 | 1.000 | 0.892 | 8938 |
| multi | 15 | 1.000 | 1.000 | 0.940 | 9590 |
| chained | 12 | 1.000 | 0.978 | 0.806 | 9524 |
| wide | 10 | 1.000 | 0.998 | 0.882 | 11769 |
| personal | 10 | 1.000 | 0.790 | 0.530 | 7643 |
| headline | 22 | 1.000 | 0.987 | 0.840 | 9524 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.750 | 4300 | no |
| EC-003 | true | 1.000 | 0.900 | 1970 | no |
| EC-005 | true | 1.000 | 0.700 | 1838 | no |
| EC-006 | true | 1.000 | 1.000 | 6015 | no |
| EC-007 | true | 1.000 | 1.000 | 6952 | no |
| EC-008 | true | 1.000 | 0.500 | 2207 | no |
| EC-009 | true | 1.000 | 1.000 | 2267 | no |
| EC-010 | true | 1.000 | 1.000 | 2571 | no |
| EC-011 | true | 1.000 | 1.000 | 8938 | no |
| EC-012 | true | 1.000 | 1.000 | 1965 | no |
| EC-013 | true | 1.000 | 0.800 | 8809 | no |
| EC-014 | true | 1.000 | 1.000 | 2302 | no |
| EC-015 | true | 1.000 | 1.000 | 8707 | no |
| EC-017 | true | 1.000 | 0.860 | 2233 | no |
| EC-018 | true | 1.000 | 1.000 | 7614 | no |
| EC-019 | true | 1.000 | 1.000 | 1986 | no |
| EC-021 | true | 1.000 | 1.000 | 1817 | no |
| EC-022 | true | 1.000 | 0.500 | 5849 | no |
| EC-024 | true | 1.000 | 1.000 | 7171 | no |
| EC-025 | true | 1.000 | 1.000 | 2558 | no |
| EC-026 | true | 1.000 | 1.000 | 5892 | no |
| EC-027 | true | 1.000 | 0.800 | 6591 | no |
| EC-028 | true | 1.000 | 0.500 | 2143 | no |
| EC-029 | true | 1.000 | 1.000 | 2174 | no |
| EC-030 | true | 1.000 | 1.000 | 9848 | no |
| EC-032 | true | 1.000 | 1.000 | 3022 | no |
| EC-033 | true | 1.000 | 0.700 | 3910 | no |
| EC-034 | true | 1.000 | 0.800 | 7222 | no |
| EC-036 | true | 1.000 | 1.000 | 2923 | no |
| EC-037 | true | 1.000 | 1.000 | 2463 | no |
| EC-038 | true | 1.000 | 1.000 | 7170 | no |
| EC-040 | true | 1.000 | 1.000 | 6392 | no |
| EC-041 | true | 1.000 | 0.600 | 2384 | no |
| EC-043 | true | 1.000 | 1.000 | 8225 | no |
| EC-044 | true | 1.000 | 1.000 | 2479 | no |
| EC-045 | true | 1.000 | 1.000 | 8010 | no |
| EC-046 | true | 1.000 | 1.000 | 2712 | no |
| EC-047 | true | 1.000 | 1.000 | 6291 | no |
| EC-048 | true | 1.000 | 1.000 | 9590 | no |
| EC-050 | true | 1.000 | 1.000 | 3911 | no |
| HC-001 | true | 1.000 | 1.000 | 7489 | no |
| HC-002 | true | 1.000 | 1.000 | 9524 | no |
| HC-003 | true | 1.000 | 1.000 | 2723 | no |
| HC-004 | true | 1.000 | 1.000 | 5688 | no |
| HC-005 | true | 1.000 | 0.900 | 2519 | no |
| HC-006 | true | 1.000 | 1.000 | 2022 | no |
| HC-007 | true | 1.000 | 1.000 | 6372 | no |
| HC-008 | true | 1.000 | 0.500 | 2375 | no |
| HC-009 | true | 1.000 | 0.550 | 4240 | no |
| HC-010 | true | 0.900 | 0.100 | 9046 | no |
| HC-011 | true | 1.000 | 1.000 | 3607 | no |
| HC-012 | true | 0.830 | 0.620 | 3443 | no |
| HC-013 | true | 1.000 | 1.000 | 6906 | no |
| HC-014 | true | 1.000 | 0.500 | 3403 | no |
| HC-015 | true | 0.980 | 0.900 | 3767 | no |
| HC-016 | true | 1.000 | 0.667 | 11769 | no |
| HC-017 | true | 1.000 | 1.000 | 3332 | no |
| HC-018 | true | 1.000 | 1.000 | 4035 | no |
| HC-019 | true | 1.000 | 1.000 | 3648 | no |
| HC-020 | true | 1.000 | 1.000 | 7633 | no |
| HC-021 | true | 1.000 | 0.750 | 3593 | no |
| HC-022 | true | 1.000 | 1.000 | 8360 | no |
| HC-023 | true | 0.200 | 0.000 | 2347 | no |
| HC-024 | true | 1.000 | 1.000 | 2682 | no |
| HC-025 | true | 1.000 | 1.000 | 3187 | no |
| HC-026 | true | 0.900 | 1.000 | 7643 | no |
| HC-027 | true | 0.400 | 0.000 | 2428 | no |
| HC-028 | true | 1.000 | 0.500 | 3320 | no |
| HC-029 | true | 1.000 | 0.200 | 5601 | no |
| HC-030 | true | 1.000 | 0.600 | 6899 | no |
| HC-031 | true | 0.400 | 0.000 | 2363 | no |
| HC-032 | true | 1.000 | 1.000 | 3431 | no |
