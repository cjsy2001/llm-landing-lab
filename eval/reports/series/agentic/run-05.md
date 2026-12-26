# Eval run 2026-12-25T22-03-58Z-agentic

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
| all | 72 | 1.000 | 0.953 | 0.771 | 9922 |
| single | 25 | 1.000 | 1.000 | 0.878 | 8343 |
| multi | 15 | 1.000 | 1.000 | 0.881 | 10228 |
| chained | 12 | 1.000 | 0.943 | 0.697 | 9922 |
| wide | 10 | 1.000 | 0.975 | 0.819 | 11235 |
| personal | 10 | 1.000 | 0.757 | 0.382 | 9667 |
| headline | 22 | 1.000 | 0.957 | 0.752 | 10260 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.800 | 3998 | no |
| EC-003 | true | 1.000 | 0.800 | 2298 | no |
| EC-005 | true | 1.000 | 0.700 | 3854 | no |
| EC-006 | true | 1.000 | 1.000 | 4133 | no |
| EC-007 | true | 1.000 | 1.000 | 3152 | no |
| EC-008 | true | 1.000 | 0.500 | 8343 | no |
| EC-009 | true | 1.000 | 1.000 | 2205 | no |
| EC-010 | true | 1.000 | 1.000 | 8631 | no |
| EC-011 | true | 1.000 | 1.000 | 2383 | no |
| EC-012 | true | 1.000 | 0.950 | 8291 | no |
| EC-013 | true | 1.000 | 0.700 | 2079 | no |
| EC-014 | true | 1.000 | 1.000 | 6256 | no |
| EC-015 | true | 1.000 | 1.000 | 3286 | no |
| EC-017 | true | 1.000 | 0.600 | 2228 | no |
| EC-018 | true | 1.000 | 0.750 | 6407 | no |
| EC-019 | true | 1.000 | 1.000 | 2158 | no |
| EC-021 | true | 1.000 | 1.000 | 2149 | no |
| EC-022 | true | 1.000 | 0.500 | 6974 | no |
| EC-024 | true | 1.000 | 1.000 | 3452 | no |
| EC-025 | true | 1.000 | 1.000 | 2586 | no |
| EC-026 | true | 1.000 | 1.000 | 7572 | no |
| EC-027 | true | 1.000 | 0.900 | 1731 | no |
| EC-028 | true | 1.000 | 0.740 | 2142 | no |
| EC-029 | true | 1.000 | 1.000 | 1813 | no |
| EC-030 | true | 1.000 | 1.000 | 2352 | no |
| EC-032 | true | 1.000 | 0.920 | 6968 | no |
| EC-033 | true | 1.000 | 0.500 | 2152 | no |
| EC-034 | true | 1.000 | 0.800 | 1698 | no |
| EC-036 | true | 1.000 | 1.000 | 5688 | no |
| EC-037 | true | 1.000 | 1.000 | 2435 | no |
| EC-038 | true | 1.000 | 1.000 | 7429 | no |
| EC-040 | true | 1.000 | 1.000 | 3142 | no |
| EC-041 | true | 1.000 | 0.500 | 5124 | no |
| EC-043 | true | 1.000 | 1.000 | 10228 | no |
| EC-044 | true | 1.000 | 1.000 | 9910 | no |
| EC-045 | true | 1.000 | 1.000 | 4389 | no |
| EC-046 | true | 1.000 | 1.000 | 5196 | no |
| EC-047 | true | 1.000 | 1.000 | 3197 | no |
| EC-048 | true | 1.000 | 1.000 | 4344 | no |
| EC-050 | true | 1.000 | 0.500 | 3911 | no |
| HC-001 | true | 0.750 | 0.800 | 2033 | no |
| HC-002 | true | 0.960 | 0.200 | 2531 | no |
| HC-003 | true | 1.000 | 1.000 | 1826 | no |
| HC-004 | true | 0.950 | 0.200 | 8619 | no |
| HC-005 | true | 1.000 | 1.000 | 2300 | no |
| HC-006 | true | 1.000 | 1.000 | 9922 | no |
| HC-007 | true | 1.000 | 1.000 | 2747 | no |
| HC-008 | true | 0.950 | 0.600 | 6463 | no |
| HC-009 | true | 0.950 | 0.840 | 8331 | no |
| HC-010 | true | 0.950 | 0.100 | 2702 | no |
| HC-011 | true | 1.000 | 1.000 | 6954 | no |
| HC-012 | true | 0.800 | 0.620 | 2632 | no |
| HC-013 | true | 1.000 | 0.750 | 7288 | no |
| HC-014 | true | 1.000 | 0.500 | 9043 | no |
| HC-015 | true | 1.000 | 0.780 | 3650 | no |
| HC-016 | true | 1.000 | 0.660 | 8655 | no |
| HC-017 | true | 1.000 | 1.000 | 3464 | no |
| HC-018 | true | 1.000 | 1.000 | 4058 | no |
| HC-019 | true | 1.000 | 1.000 | 3758 | no |
| HC-020 | true | 1.000 | 1.000 | 9122 | no |
| HC-021 | true | 0.750 | 0.500 | 11235 | no |
| HC-022 | true | 1.000 | 1.000 | 10260 | no |
| HC-023 | true | 0.900 | 0.000 | 2162 | no |
| HC-024 | true | 0.800 | 1.000 | 8419 | no |
| HC-025 | true | 1.000 | 0.200 | 2628 | no |
| HC-026 | true | 1.000 | 0.500 | 7778 | no |
| HC-027 | true | 0.400 | 0.200 | 3860 | no |
| HC-028 | true | 0.950 | 0.600 | 8172 | no |
| HC-029 | true | 1.000 | 0.500 | 9667 | no |
| HC-030 | true | 0.920 | 0.620 | 2838 | no |
| HC-031 | true | 0.600 | 0.200 | 7359 | no |
| HC-032 | true | 0.000 | 0.000 | 1699 | no |
