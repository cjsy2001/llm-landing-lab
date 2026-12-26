# Eval run 2026-12-25T21-10-45Z-rag

- mode: rag
- provider: azure
- eval set: v2
- git sha: 41baab68f4363612b19155d76cbed623a8c830cd
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=None
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 72 | 1.000 | 0.970 | 0.716 | 7535 |
| single | 25 | 1.000 | 1.000 | 0.912 | 6464 |
| multi | 15 | 1.000 | 0.993 | 0.933 | 7807 |
| chained | 12 | 1.000 | 0.961 | 0.542 | 5350 |
| wide | 10 | 1.000 | 0.970 | 0.562 | 7516 |
| personal | 10 | 1.000 | 0.868 | 0.262 | 8306 |
| headline | 22 | 1.000 | 0.965 | 0.551 | 5350 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 1.000 | 3973 | no |
| EC-003 | true | 1.000 | 1.000 | 1376 | no |
| EC-005 | true | 1.000 | 0.700 | 1222 | no |
| EC-006 | true | 1.000 | 1.000 | 6191 | no |
| EC-007 | true | 1.000 | 1.000 | 1511 | no |
| EC-008 | true | 1.000 | 1.000 | 1109 | no |
| EC-009 | true | 1.000 | 1.000 | 1877 | no |
| EC-010 | true | 1.000 | 1.000 | 1185 | no |
| EC-011 | true | 1.000 | 1.000 | 7800 | no |
| EC-012 | true | 1.000 | 1.000 | 1585 | no |
| EC-013 | true | 1.000 | 0.500 | 1614 | no |
| EC-014 | true | 1.000 | 1.000 | 1215 | no |
| EC-015 | true | 1.000 | 1.000 | 6252 | no |
| EC-017 | true | 1.000 | 0.860 | 1183 | no |
| EC-018 | true | 1.000 | 0.800 | 4993 | no |
| EC-019 | true | 1.000 | 1.000 | 1090 | no |
| EC-021 | true | 1.000 | 1.000 | 6464 | no |
| EC-022 | true | 1.000 | 0.500 | 1493 | no |
| EC-024 | true | 1.000 | 1.000 | 1183 | no |
| EC-025 | true | 1.000 | 1.000 | 5106 | no |
| EC-026 | true | 1.000 | 1.000 | 1470 | no |
| EC-027 | true | 1.000 | 0.750 | 5568 | no |
| EC-028 | true | 1.000 | 0.700 | 1232 | no |
| EC-029 | true | 1.000 | 1.000 | 6047 | no |
| EC-030 | true | 1.000 | 1.000 | 1343 | no |
| EC-032 | true | 1.000 | 1.000 | 1332 | no |
| EC-033 | true | 1.000 | 0.800 | 994 | no |
| EC-034 | true | 1.000 | 0.500 | 1309 | no |
| EC-036 | true | 1.000 | 1.000 | 7236 | no |
| EC-037 | true | 1.000 | 1.000 | 1637 | no |
| EC-038 | true | 1.000 | 1.000 | 2022 | no |
| EC-040 | true | 1.000 | 1.000 | 1425 | no |
| EC-041 | true | 0.900 | 0.700 | 7807 | no |
| EC-043 | true | 1.000 | 1.000 | 1413 | no |
| EC-044 | true | 1.000 | 1.000 | 1706 | no |
| EC-045 | true | 1.000 | 1.000 | 1210 | no |
| EC-046 | true | 1.000 | 1.000 | 1911 | no |
| EC-047 | true | 1.000 | 1.000 | 1955 | no |
| EC-048 | true | 1.000 | 1.000 | 1723 | no |
| EC-050 | true | 1.000 | 1.000 | 4045 | no |
| HC-001 | true | 1.000 | 0.860 | 2672 | no |
| HC-002 | true | 1.000 | 0.000 | 2683 | no |
| HC-003 | true | 1.000 | 1.000 | 1799 | no |
| HC-004 | true | 0.750 | 0.200 | 2132 | no |
| HC-005 | true | 1.000 | 0.900 | 1530 | no |
| HC-006 | true | 1.000 | 0.500 | 1645 | no |
| HC-007 | true | 1.000 | 1.000 | 5350 | no |
| HC-008 | true | 0.970 | 0.380 | 1991 | no |
| HC-009 | true | 0.940 | 0.560 | 1400 | no |
| HC-010 | true | 1.000 | 0.200 | 1387 | no |
| HC-011 | true | 0.890 | 0.180 | 1451 | no |
| HC-012 | true | 0.980 | 0.720 | 1284 | no |
| HC-013 | true | 1.000 | 0.000 | 7516 | no |
| HC-014 | true | 0.950 | 0.200 | 1872 | no |
| HC-015 | true | 1.000 | 0.750 | 1408 | no |
| HC-016 | true | 1.000 | 0.000 | 1009 | no |
| HC-017 | true | 1.000 | 1.000 | 5106 | no |
| HC-018 | true | 1.000 | 0.667 | 1394 | no |
| HC-019 | true | 0.750 | 0.750 | 1281 | no |
| HC-020 | true | 1.000 | 1.000 | 1305 | no |
| HC-021 | true | 1.000 | 0.250 | 1220 | no |
| HC-022 | true | 1.000 | 1.000 | 5224 | no |
| HC-023 | true | 0.980 | 0.120 | 8306 | no |
| HC-024 | true | 1.000 | 0.200 | 1433 | no |
| HC-025 | true | 0.950 | 0.750 | 1578 | no |
| HC-026 | true | 0.950 | 0.500 | 1375 | no |
| HC-027 | true | 0.200 | 0.200 | 4766 | no |
| HC-028 | true | 1.000 | 0.000 | 1557 | no |
| HC-029 | true | 1.000 | 0.500 | 5473 | no |
| HC-030 | true | 0.900 | 0.150 | 1476 | no |
| HC-031 | true | 0.700 | 0.200 | 2124 | no |
| HC-032 | true | 1.000 | 0.000 | 7535 | no |
