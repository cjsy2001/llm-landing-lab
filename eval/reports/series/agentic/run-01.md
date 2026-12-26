# Eval run 2026-12-25T21-32-52Z-agentic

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
| all | 72 | 1.000 | 0.977 | 0.817 | 10115 |
| single | 25 | 1.000 | 1.000 | 0.917 | 8555 |
| multi | 15 | 1.000 | 0.993 | 0.887 | 11165 |
| chained | 12 | 1.000 | 0.990 | 0.757 | 10786 |
| wide | 10 | 1.000 | 0.993 | 0.920 | 9908 |
| personal | 10 | 1.000 | 0.861 | 0.430 | 11197 |
| headline | 22 | 1.000 | 0.991 | 0.831 | 10115 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.800 | 4497 | no |
| EC-003 | true | 1.000 | 0.800 | 7879 | no |
| EC-005 | true | 1.000 | 0.800 | 2718 | no |
| EC-006 | true | 1.000 | 1.000 | 7075 | no |
| EC-007 | true | 1.000 | 1.000 | 2215 | no |
| EC-008 | true | 1.000 | 0.500 | 6399 | no |
| EC-009 | true | 1.000 | 1.000 | 7186 | no |
| EC-010 | true | 1.000 | 1.000 | 7475 | no |
| EC-011 | true | 1.000 | 1.000 | 2353 | no |
| EC-012 | true | 1.000 | 1.000 | 8697 | no |
| EC-013 | true | 1.000 | 0.700 | 2514 | no |
| EC-014 | true | 1.000 | 1.000 | 7776 | no |
| EC-015 | true | 1.000 | 1.000 | 1857 | no |
| EC-017 | true | 1.000 | 0.830 | 2042 | no |
| EC-018 | true | 1.000 | 1.000 | 2757 | no |
| EC-019 | true | 1.000 | 1.000 | 2440 | no |
| EC-021 | true | 1.000 | 1.000 | 2597 | no |
| EC-022 | true | 1.000 | 1.000 | 2338 | no |
| EC-024 | true | 1.000 | 1.000 | 1908 | no |
| EC-025 | true | 1.000 | 1.000 | 2221 | no |
| EC-026 | true | 1.000 | 1.000 | 8464 | no |
| EC-027 | true | 1.000 | 0.900 | 2101 | no |
| EC-028 | true | 1.000 | 0.600 | 8555 | no |
| EC-029 | true | 1.000 | 1.000 | 2124 | no |
| EC-030 | true | 1.000 | 1.000 | 8310 | no |
| EC-032 | true | 1.000 | 1.000 | 2889 | no |
| EC-033 | true | 1.000 | 0.500 | 6928 | no |
| EC-034 | true | 1.000 | 0.700 | 2648 | no |
| EC-036 | true | 1.000 | 1.000 | 8703 | no |
| EC-037 | true | 1.000 | 1.000 | 2110 | no |
| EC-038 | true | 1.000 | 1.000 | 6021 | no |
| EC-040 | true | 1.000 | 1.000 | 8514 | no |
| EC-041 | true | 0.900 | 0.200 | 2179 | no |
| EC-043 | true | 1.000 | 1.000 | 2408 | no |
| EC-044 | true | 1.000 | 1.000 | 2244 | no |
| EC-045 | true | 1.000 | 1.000 | 6512 | no |
| EC-046 | true | 1.000 | 1.000 | 6761 | no |
| EC-047 | true | 1.000 | 1.000 | 2491 | no |
| EC-048 | true | 1.000 | 1.000 | 5865 | no |
| EC-050 | true | 1.000 | 0.900 | 11165 | no |
| HC-001 | true | 0.960 | 0.820 | 1952 | no |
| HC-002 | true | 1.000 | 1.000 | 9465 | no |
| HC-003 | true | 1.000 | 1.000 | 2205 | no |
| HC-004 | true | 1.000 | 0.600 | 10786 | no |
| HC-005 | true | 1.000 | 0.500 | 2964 | no |
| HC-006 | true | 1.000 | 1.000 | 10115 | no |
| HC-007 | true | 1.000 | 1.000 | 2383 | no |
| HC-008 | true | 1.000 | 0.700 | 9949 | no |
| HC-009 | true | 0.960 | 0.520 | 2993 | no |
| HC-010 | true | 0.980 | 0.080 | 2589 | no |
| HC-011 | true | 1.000 | 1.000 | 2238 | no |
| HC-012 | true | 0.980 | 0.860 | 9906 | no |
| HC-013 | true | 0.990 | 1.000 | 3321 | no |
| HC-014 | true | 1.000 | 1.000 | 3307 | no |
| HC-015 | true | 0.950 | 0.780 | 3228 | no |
| HC-016 | true | 1.000 | 0.670 | 3303 | no |
| HC-017 | true | 1.000 | 1.000 | 3677 | no |
| HC-018 | true | 1.000 | 1.000 | 3641 | no |
| HC-019 | true | 1.000 | 1.000 | 5553 | no |
| HC-020 | true | 1.000 | 1.000 | 3376 | no |
| HC-021 | true | 0.990 | 0.750 | 3529 | no |
| HC-022 | true | 1.000 | 1.000 | 9908 | no |
| HC-023 | true | 0.960 | 0.000 | 2459 | no |
| HC-024 | true | 1.000 | 1.000 | 7786 | no |
| HC-025 | true | 1.000 | 0.200 | 3964 | no |
| HC-026 | true | 1.000 | 0.000 | 3632 | no |
| HC-027 | true | 0.900 | 0.200 | 11197 | no |
| HC-028 | true | 1.000 | 1.000 | 7701 | no |
| HC-029 | true | 1.000 | 1.000 | 8052 | no |
| HC-030 | true | 0.750 | 0.400 | 2460 | no |
| HC-031 | true | 0.000 | 0.000 | 7068 | no |
| HC-032 | true | 1.000 | 0.500 | 8286 | no |
