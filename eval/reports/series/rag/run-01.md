# Eval run 2026-12-25T21-05-52Z-rag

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
| all | 72 | 1.000 | 0.966 | 0.694 | 6594 |
| single | 25 | 1.000 | 1.000 | 0.913 | 1789 |
| multi | 15 | 1.000 | 0.989 | 0.917 | 6594 |
| chained | 12 | 1.000 | 0.937 | 0.523 | 8132 |
| wide | 10 | 1.000 | 0.950 | 0.550 | 8064 |
| personal | 10 | 1.000 | 0.896 | 0.160 | 6267 |
| headline | 22 | 1.000 | 0.943 | 0.535 | 8064 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.600 | 3463 | no |
| EC-003 | true | 1.000 | 0.900 | 1163 | no |
| EC-005 | true | 1.000 | 0.800 | 1352 | no |
| EC-006 | true | 1.000 | 1.000 | 1303 | no |
| EC-007 | true | 1.000 | 1.000 | 1362 | no |
| EC-008 | true | 1.000 | 0.800 | 1464 | no |
| EC-009 | true | 1.000 | 1.000 | 1310 | no |
| EC-010 | true | 1.000 | 1.000 | 1190 | no |
| EC-011 | true | 1.000 | 1.000 | 1534 | no |
| EC-012 | true | 1.000 | 1.000 | 1109 | no |
| EC-013 | true | 1.000 | 0.800 | 1451 | no |
| EC-014 | true | 1.000 | 1.000 | 1635 | no |
| EC-015 | true | 1.000 | 1.000 | 1051 | no |
| EC-017 | true | 1.000 | 0.850 | 1202 | no |
| EC-018 | true | 1.000 | 0.720 | 1439 | no |
| EC-019 | true | 1.000 | 1.000 | 1348 | no |
| EC-021 | true | 1.000 | 1.000 | 1789 | no |
| EC-022 | true | 1.000 | 1.000 | 1338 | no |
| EC-024 | true | 1.000 | 1.000 | 1417 | no |
| EC-025 | true | 1.000 | 1.000 | 1298 | no |
| EC-026 | true | 1.000 | 1.000 | 1148 | no |
| EC-027 | true | 1.000 | 0.860 | 1227 | no |
| EC-028 | true | 1.000 | 0.500 | 1326 | no |
| EC-029 | true | 1.000 | 1.000 | 1223 | no |
| EC-030 | true | 1.000 | 1.000 | 1351 | no |
| EC-032 | true | 1.000 | 1.000 | 1467 | no |
| EC-033 | true | 1.000 | 0.800 | 1190 | no |
| EC-034 | true | 0.930 | 0.550 | 1174 | no |
| EC-036 | true | 1.000 | 1.000 | 1390 | no |
| EC-037 | true | 1.000 | 1.000 | 1506 | no |
| EC-038 | true | 1.000 | 1.000 | 1223 | no |
| EC-040 | true | 1.000 | 1.000 | 1428 | no |
| EC-041 | true | 0.900 | 0.400 | 1500 | no |
| EC-043 | true | 1.000 | 1.000 | 1315 | no |
| EC-044 | true | 1.000 | 1.000 | 1290 | no |
| EC-045 | true | 1.000 | 1.000 | 6423 | no |
| EC-046 | true | 1.000 | 1.000 | 1320 | no |
| EC-047 | true | 1.000 | 1.000 | 1472 | no |
| EC-048 | true | 1.000 | 1.000 | 6594 | no |
| EC-050 | true | 1.000 | 1.000 | 1753 | no |
| HC-001 | true | 0.960 | 0.550 | 1306 | no |
| HC-002 | true | 0.950 | 0.200 | 8132 | no |
| HC-003 | true | 1.000 | 1.000 | 1692 | no |
| HC-004 | true | 0.460 | 0.220 | 1359 | no |
| HC-005 | true | 1.000 | 0.930 | 1098 | no |
| HC-006 | true | 1.000 | 0.500 | 5725 | no |
| HC-007 | true | 1.000 | 1.000 | 1566 | no |
| HC-008 | true | 1.000 | 0.400 | 5822 | no |
| HC-009 | true | 0.950 | 0.450 | 1535 | no |
| HC-010 | true | 1.000 | 0.000 | 1536 | no |
| HC-011 | true | 1.000 | 0.400 | 7267 | no |
| HC-012 | true | 0.920 | 0.620 | 1546 | no |
| HC-013 | true | 1.000 | 0.000 | 1146 | no |
| HC-014 | true | 0.900 | 0.200 | 4569 | no |
| HC-015 | true | 0.900 | 0.700 | 1210 | no |
| HC-016 | true | 1.000 | 0.000 | 6065 | no |
| HC-017 | true | 1.000 | 0.900 | 1521 | no |
| HC-018 | true | 0.800 | 0.700 | 1537 | no |
| HC-019 | true | 0.900 | 0.750 | 8064 | no |
| HC-020 | true | 1.000 | 1.000 | 1340 | no |
| HC-021 | true | 1.000 | 0.250 | 1060 | no |
| HC-022 | true | 1.000 | 1.000 | 1167 | no |
| HC-023 | true | 0.950 | 0.200 | 5422 | no |
| HC-024 | true | 1.000 | 0.000 | 1123 | no |
| HC-025 | true | 1.000 | 0.400 | 6267 | no |
| HC-026 | true | 0.900 | 0.200 | 1413 | no |
| HC-027 | true | 0.400 | 0.200 | 1090 | no |
| HC-028 | true | 0.950 | 0.200 | 1666 | no |
| HC-029 | true | 0.900 | 0.000 | 1225 | no |
| HC-030 | true | 0.960 | 0.200 | 5784 | no |
| HC-031 | true | 0.900 | 0.200 | 1535 | no |
| HC-032 | true | 1.000 | 0.000 | 1226 | no |
