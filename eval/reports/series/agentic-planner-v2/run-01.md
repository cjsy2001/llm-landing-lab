# Eval run 2026-12-25T22-29-10Z-agentic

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
| all | 72 | 1.000 | 0.969 | 0.829 | 8206 |
| single | 25 | 1.000 | 1.000 | 0.912 | 4405 |
| multi | 15 | 1.000 | 1.000 | 0.903 | 8586 |
| chained | 12 | 1.000 | 0.982 | 0.775 | 8206 |
| wide | 10 | 1.000 | 0.973 | 0.957 | 4929 |
| personal | 10 | 1.000 | 0.828 | 0.445 | 8431 |
| headline | 22 | 1.000 | 0.978 | 0.858 | 7552 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.800 | 5579 | no |
| EC-003 | true | 1.000 | 0.500 | 2639 | no |
| EC-005 | true | 1.000 | 0.600 | 1902 | no |
| EC-006 | true | 1.000 | 1.000 | 2163 | no |
| EC-007 | true | 1.000 | 1.000 | 2292 | no |
| EC-008 | true | 1.000 | 0.900 | 2195 | no |
| EC-009 | true | 1.000 | 1.000 | 3384 | no |
| EC-010 | true | 1.000 | 1.000 | 3553 | no |
| EC-011 | true | 1.000 | 1.000 | 3280 | no |
| EC-012 | true | 1.000 | 0.900 | 2259 | no |
| EC-013 | true | 1.000 | 1.000 | 2275 | no |
| EC-014 | true | 1.000 | 1.000 | 1858 | no |
| EC-015 | true | 1.000 | 1.000 | 2814 | no |
| EC-017 | true | 1.000 | 0.850 | 2261 | no |
| EC-018 | true | 1.000 | 0.900 | 2192 | no |
| EC-019 | true | 1.000 | 1.000 | 3531 | no |
| EC-021 | true | 1.000 | 1.000 | 2004 | no |
| EC-022 | true | 1.000 | 1.000 | 4405 | no |
| EC-024 | true | 1.000 | 1.000 | 2187 | no |
| EC-025 | true | 1.000 | 1.000 | 2434 | no |
| EC-026 | true | 1.000 | 1.000 | 3328 | no |
| EC-027 | true | 1.000 | 0.860 | 1876 | no |
| EC-028 | true | 1.000 | 0.500 | 2098 | no |
| EC-029 | true | 1.000 | 1.000 | 2410 | no |
| EC-030 | true | 1.000 | 1.000 | 2344 | no |
| EC-032 | true | 1.000 | 1.000 | 3106 | no |
| EC-033 | true | 1.000 | 0.800 | 7684 | no |
| EC-034 | true | 1.000 | 0.750 | 2038 | no |
| EC-036 | true | 1.000 | 1.000 | 6538 | no |
| EC-037 | true | 1.000 | 1.000 | 1979 | no |
| EC-038 | true | 1.000 | 1.000 | 3185 | no |
| EC-040 | true | 1.000 | 1.000 | 8557 | no |
| EC-041 | true | 1.000 | 0.500 | 2342 | no |
| EC-043 | true | 1.000 | 1.000 | 1975 | no |
| EC-044 | true | 1.000 | 1.000 | 7545 | no |
| EC-045 | true | 1.000 | 1.000 | 2701 | no |
| EC-046 | true | 1.000 | 1.000 | 8586 | no |
| EC-047 | true | 1.000 | 1.000 | 2653 | no |
| EC-048 | true | 1.000 | 1.000 | 7579 | no |
| EC-050 | true | 1.000 | 0.500 | 3037 | no |
| HC-001 | true | 1.000 | 1.000 | 5859 | no |
| HC-002 | true | 1.000 | 1.000 | 7552 | no |
| HC-003 | true | 1.000 | 1.000 | 2394 | no |
| HC-004 | true | 1.000 | 1.000 | 2912 | no |
| HC-005 | true | 1.000 | 0.500 | 2173 | no |
| HC-006 | true | 1.000 | 1.000 | 1980 | no |
| HC-007 | true | 1.000 | 0.860 | 2269 | no |
| HC-008 | true | 0.980 | 0.620 | 2422 | no |
| HC-009 | true | 0.860 | 0.460 | 5935 | no |
| HC-010 | true | 1.000 | 0.000 | 8206 | no |
| HC-011 | true | 1.000 | 1.000 | 2883 | no |
| HC-012 | true | 0.950 | 0.860 | 3952 | no |
| HC-013 | true | 1.000 | 1.000 | 3205 | no |
| HC-014 | true | 1.000 | 0.900 | 2536 | no |
| HC-015 | true | 1.000 | 0.950 | 3079 | no |
| HC-016 | true | 0.980 | 0.970 | 3287 | no |
| HC-017 | true | 1.000 | 1.000 | 3015 | no |
| HC-018 | true | 1.000 | 1.000 | 2759 | no |
| HC-019 | true | 1.000 | 1.000 | 3253 | no |
| HC-020 | true | 1.000 | 1.000 | 4929 | no |
| HC-021 | true | 0.750 | 0.750 | 3650 | no |
| HC-022 | true | 1.000 | 1.000 | 3525 | no |
| HC-023 | true | 1.000 | 0.500 | 3030 | no |
| HC-024 | true | 1.000 | 1.000 | 3138 | no |
| HC-025 | true | 0.950 | 0.400 | 2845 | no |
| HC-026 | true | 1.000 | 0.333 | 2188 | no |
| HC-027 | true | 0.400 | 0.800 | 6236 | no |
| HC-028 | true | 0.950 | 0.000 | 8431 | no |
| HC-029 | true | 1.000 | 0.500 | 2457 | no |
| HC-030 | true | 0.980 | 0.520 | 6179 | no |
| HC-031 | true | 0.600 | 0.200 | 2560 | no |
| HC-032 | true | 0.400 | 0.200 | 6199 | no |
