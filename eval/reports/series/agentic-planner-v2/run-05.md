# Eval run 2026-12-26T21-30-38Z-agentic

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
| all | 72 | 0.986 | 0.965 | 0.814 | 9553 |
| single | 25 | 1.000 | 1.000 | 0.898 | 8918 |
| multi | 15 | 1.000 | 1.000 | 0.927 | 9406 |
| chained | 12 | 1.000 | 0.947 | 0.708 | 8625 |
| wide | 10 | 1.000 | 0.955 | 0.915 | 12532 |
| personal | 10 | 0.900 | 0.858 | 0.460 | 10157 |
| headline | 22 | 1.000 | 0.951 | 0.802 | 9821 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.700 | 7088 | no |
| EC-003 | true | 1.000 | 0.900 | 2577 | no |
| EC-005 | true | 1.000 | 0.800 | 2456 | no |
| EC-006 | true | 1.000 | 1.000 | 2308 | no |
| EC-007 | true | 1.000 | 0.900 | 2753 | no |
| EC-008 | true | 1.000 | 0.500 | 2150 | no |
| EC-009 | true | 1.000 | 1.000 | 9139 | no |
| EC-010 | true | 1.000 | 1.000 | 3411 | no |
| EC-011 | true | 1.000 | 1.000 | 2255 | no |
| EC-012 | true | 1.000 | 1.000 | 2315 | no |
| EC-013 | true | 1.000 | 0.500 | 7477 | no |
| EC-014 | true | 1.000 | 1.000 | 2265 | no |
| EC-015 | true | 1.000 | 1.000 | 6113 | no |
| EC-017 | true | 1.000 | 0.900 | 2523 | no |
| EC-018 | true | 1.000 | 0.800 | 2802 | no |
| EC-019 | true | 1.000 | 1.000 | 8918 | no |
| EC-021 | true | 1.000 | 1.000 | 2472 | no |
| EC-022 | true | 1.000 | 0.750 | 3996 | no |
| EC-024 | true | 1.000 | 1.000 | 2522 | no |
| EC-025 | true | 1.000 | 1.000 | 8333 | no |
| EC-026 | true | 1.000 | 1.000 | 2237 | no |
| EC-027 | true | 1.000 | 0.900 | 6766 | no |
| EC-028 | true | 1.000 | 0.800 | 2253 | no |
| EC-029 | true | 1.000 | 1.000 | 7931 | no |
| EC-030 | true | 1.000 | 1.000 | 2729 | no |
| EC-032 | true | 1.000 | 1.000 | 3046 | no |
| EC-033 | true | 1.000 | 0.800 | 7604 | no |
| EC-034 | true | 1.000 | 0.600 | 2502 | no |
| EC-036 | true | 1.000 | 1.000 | 6981 | no |
| EC-037 | true | 1.000 | 1.000 | 2324 | no |
| EC-038 | true | 1.000 | 0.900 | 3136 | no |
| EC-040 | true | 1.000 | 1.000 | 2619 | no |
| EC-041 | true | 1.000 | 0.600 | 2374 | no |
| EC-043 | true | 1.000 | 1.000 | 9406 | no |
| EC-044 | true | 1.000 | 1.000 | 3682 | no |
| EC-045 | true | 1.000 | 1.000 | 8864 | no |
| EC-046 | true | 1.000 | 1.000 | 2231 | no |
| EC-047 | true | 1.000 | 1.000 | 2346 | no |
| EC-048 | true | 1.000 | 1.000 | 2785 | no |
| EC-050 | true | 1.000 | 1.000 | 8430 | no |
| HC-001 | true | 0.500 | 0.400 | 8314 | no |
| HC-002 | true | 1.000 | 0.200 | 2145 | no |
| HC-003 | true | 1.000 | 1.000 | 2492 | no |
| HC-004 | true | 1.000 | 1.000 | 3790 | no |
| HC-005 | true | 1.000 | 0.860 | 2342 | no |
| HC-006 | true | 1.000 | 1.000 | 2874 | no |
| HC-007 | true | 1.000 | 1.000 | 7254 | no |
| HC-008 | true | 0.980 | 0.780 | 2454 | no |
| HC-009 | true | 0.960 | 0.280 | 8625 | no |
| HC-010 | true | 0.930 | 0.080 | 2563 | no |
| HC-011 | true | 1.000 | 1.000 | 7251 | no |
| HC-012 | true | 1.000 | 0.900 | 7048 | no |
| HC-013 | true | 1.000 | 1.000 | 3164 | no |
| HC-014 | true | 1.000 | 1.000 | 9821 | no |
| HC-015 | true | 0.880 | 0.840 | 5814 | no |
| HC-016 | true | 0.670 | 0.330 | 3427 | no |
| HC-017 | true | 1.000 | 1.000 | 3432 | no |
| HC-018 | true | 1.000 | 1.000 | 3218 | no |
| HC-019 | true | 1.000 | 1.000 | 4167 | no |
| HC-020 | true | 1.000 | 0.980 | 9553 | no |
| HC-021 | true | 1.000 | 1.000 | 4104 | no |
| HC-022 | true | 1.000 | 1.000 | 12532 | no |
| HC-023 | true | 1.000 | 0.200 | 2537 | no |
| HC-024 | false | 0.000 | 0.800 | 8500 | no |
| HC-025 | true | 1.000 | 0.400 | 2892 | no |
| HC-026 | true | 1.000 | 0.000 | 2505 | no |
| HC-027 | true | 0.600 | 0.000 | 10157 | no |
| HC-028 | true | 0.980 | 0.000 | 3360 | no |
| HC-029 | true | 1.000 | 1.000 | 4380 | no |
| HC-030 | true | 1.000 | 0.700 | 3484 | no |
| HC-031 | true | 1.000 | 1.000 | 2432 | no |
| HC-032 | true | 1.000 | 0.500 | 6288 | no |
