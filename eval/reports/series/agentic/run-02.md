# Eval run 2026-12-25T21-40-23Z-agentic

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
| all | 72 | 1.000 | 0.966 | 0.857 | 8708 |
| single | 25 | 1.000 | 1.000 | 0.904 | 7824 |
| multi | 15 | 1.000 | 0.993 | 0.917 | 8563 |
| chained | 12 | 1.000 | 0.917 | 0.703 | 11090 |
| wide | 10 | 1.000 | 0.992 | 0.965 | 8708 |
| personal | 10 | 1.000 | 0.873 | 0.728 | 9322 |
| headline | 22 | 1.000 | 0.951 | 0.822 | 9480 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.600 | 4080 | no |
| EC-003 | true | 1.000 | 0.800 | 2193 | no |
| EC-005 | true | 1.000 | 0.700 | 5597 | no |
| EC-006 | true | 1.000 | 1.000 | 3196 | no |
| EC-007 | true | 1.000 | 1.000 | 2570 | no |
| EC-008 | true | 1.000 | 0.500 | 2177 | no |
| EC-009 | true | 1.000 | 1.000 | 2377 | no |
| EC-010 | true | 1.000 | 1.000 | 7507 | no |
| EC-011 | true | 1.000 | 1.000 | 2264 | no |
| EC-012 | true | 1.000 | 1.000 | 7592 | no |
| EC-013 | true | 1.000 | 0.800 | 2427 | no |
| EC-014 | true | 1.000 | 1.000 | 2078 | no |
| EC-015 | true | 1.000 | 1.000 | 5973 | no |
| EC-017 | true | 1.000 | 0.700 | 7824 | no |
| EC-018 | true | 1.000 | 0.600 | 2553 | no |
| EC-019 | true | 1.000 | 1.000 | 6538 | no |
| EC-021 | true | 1.000 | 1.000 | 6454 | no |
| EC-022 | true | 1.000 | 1.000 | 3339 | no |
| EC-024 | true | 1.000 | 1.000 | 8467 | no |
| EC-025 | true | 1.000 | 1.000 | 2236 | no |
| EC-026 | true | 1.000 | 1.000 | 4050 | no |
| EC-027 | true | 1.000 | 0.900 | 2223 | no |
| EC-028 | true | 1.000 | 1.000 | 7647 | no |
| EC-029 | true | 1.000 | 1.000 | 2903 | no |
| EC-030 | true | 1.000 | 1.000 | 6992 | no |
| EC-032 | true | 1.000 | 1.000 | 2773 | no |
| EC-033 | true | 1.000 | 0.800 | 7626 | no |
| EC-034 | true | 1.000 | 0.800 | 7525 | no |
| EC-036 | true | 1.000 | 1.000 | 4310 | no |
| EC-037 | true | 1.000 | 1.000 | 2269 | no |
| EC-038 | true | 1.000 | 0.950 | 2535 | no |
| EC-040 | true | 1.000 | 1.000 | 3373 | no |
| EC-041 | true | 0.950 | 0.300 | 2122 | no |
| EC-043 | true | 1.000 | 1.000 | 8563 | no |
| EC-044 | true | 1.000 | 1.000 | 3228 | no |
| EC-045 | true | 1.000 | 1.000 | 2946 | no |
| EC-046 | true | 1.000 | 1.000 | 5303 | no |
| EC-047 | true | 1.000 | 1.000 | 2347 | no |
| EC-048 | true | 1.000 | 1.000 | 6465 | no |
| EC-050 | true | 0.950 | 0.900 | 2419 | no |
| HC-001 | true | 0.860 | 0.320 | 9480 | no |
| HC-002 | true | 1.000 | 1.000 | 4587 | no |
| HC-003 | true | 1.000 | 1.000 | 8623 | no |
| HC-004 | true | 0.400 | 0.200 | 4204 | no |
| HC-005 | true | 1.000 | 1.000 | 8683 | no |
| HC-006 | true | 1.000 | 1.000 | 2725 | no |
| HC-007 | true | 1.000 | 1.000 | 2368 | no |
| HC-008 | true | 0.950 | 0.550 | 2344 | no |
| HC-009 | true | 0.950 | 0.350 | 8135 | no |
| HC-010 | true | 0.840 | 0.150 | 2736 | no |
| HC-011 | true | 1.000 | 1.000 | 6522 | no |
| HC-012 | true | 1.000 | 0.860 | 11090 | no |
| HC-013 | true | 1.000 | 1.000 | 4162 | no |
| HC-014 | true | 1.000 | 1.000 | 8708 | no |
| HC-015 | true | 1.000 | 0.920 | 3323 | no |
| HC-016 | true | 1.000 | 0.950 | 3019 | no |
| HC-017 | true | 1.000 | 1.000 | 3404 | no |
| HC-018 | true | 1.000 | 1.000 | 3779 | no |
| HC-019 | true | 1.000 | 1.000 | 6881 | no |
| HC-020 | true | 1.000 | 1.000 | 4761 | no |
| HC-021 | true | 0.920 | 0.780 | 4243 | no |
| HC-022 | true | 1.000 | 1.000 | 5279 | no |
| HC-023 | true | 0.600 | 1.000 | 6452 | no |
| HC-024 | true | 0.980 | 0.980 | 9322 | no |
| HC-025 | true | 1.000 | 1.000 | 2245 | no |
| HC-026 | true | 0.830 | 0.900 | 3132 | no |
| HC-027 | true | 0.900 | 0.000 | 4565 | no |
| HC-028 | true | 1.000 | 1.000 | 4656 | no |
| HC-029 | true | 1.000 | 1.000 | 2991 | no |
| HC-030 | true | 0.670 | 0.330 | 3612 | no |
| HC-031 | true | 0.920 | 0.200 | 6097 | no |
| HC-032 | true | 0.830 | 0.870 | 3651 | no |
