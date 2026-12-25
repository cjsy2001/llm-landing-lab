# Eval run 2026-12-25T21-15-31Z-rag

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
| all | 72 | 1.000 | 0.981 | 0.711 | 7244 |
| single | 25 | 1.000 | 1.000 | 0.932 | 6214 |
| multi | 15 | 1.000 | 0.993 | 0.920 | 7415 |
| chained | 12 | 1.000 | 0.980 | 0.544 | 7605 |
| wide | 10 | 1.000 | 0.955 | 0.554 | 6460 |
| personal | 10 | 1.000 | 0.941 | 0.200 | 8134 |
| headline | 22 | 1.000 | 0.969 | 0.549 | 6460 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 1.000 | 3336 | no |
| EC-003 | true | 1.000 | 1.000 | 1541 | no |
| EC-005 | true | 1.000 | 0.700 | 1321 | no |
| EC-006 | true | 1.000 | 1.000 | 1428 | no |
| EC-007 | true | 1.000 | 1.000 | 6214 | no |
| EC-008 | true | 1.000 | 0.900 | 1243 | no |
| EC-009 | true | 1.000 | 1.000 | 1569 | no |
| EC-010 | true | 1.000 | 1.000 | 5600 | no |
| EC-011 | true | 1.000 | 1.000 | 1248 | no |
| EC-012 | true | 1.000 | 1.000 | 7244 | no |
| EC-013 | true | 1.000 | 0.600 | 1202 | no |
| EC-014 | true | 1.000 | 1.000 | 1223 | no |
| EC-015 | true | 1.000 | 1.000 | 1117 | no |
| EC-017 | true | 1.000 | 1.000 | 1235 | no |
| EC-018 | true | 1.000 | 0.750 | 1248 | no |
| EC-019 | true | 1.000 | 1.000 | 1841 | no |
| EC-021 | true | 1.000 | 1.000 | 1263 | no |
| EC-022 | true | 1.000 | 1.000 | 1294 | no |
| EC-024 | true | 1.000 | 1.000 | 1319 | no |
| EC-025 | true | 1.000 | 1.000 | 1284 | no |
| EC-026 | true | 1.000 | 1.000 | 1235 | no |
| EC-027 | true | 1.000 | 0.750 | 1457 | no |
| EC-028 | true | 1.000 | 0.600 | 1412 | no |
| EC-029 | true | 1.000 | 1.000 | 1353 | no |
| EC-030 | true | 1.000 | 1.000 | 1439 | no |
| EC-032 | true | 1.000 | 1.000 | 1166 | no |
| EC-033 | true | 1.000 | 0.600 | 1323 | no |
| EC-034 | true | 1.000 | 0.600 | 1192 | no |
| EC-036 | true | 1.000 | 1.000 | 1284 | no |
| EC-037 | true | 1.000 | 1.000 | 7041 | no |
| EC-038 | true | 1.000 | 0.900 | 1647 | no |
| EC-040 | true | 1.000 | 1.000 | 1507 | no |
| EC-041 | true | 0.900 | 0.700 | 1296 | no |
| EC-043 | true | 1.000 | 1.000 | 5085 | no |
| EC-044 | true | 1.000 | 1.000 | 1247 | no |
| EC-045 | true | 1.000 | 1.000 | 4741 | no |
| EC-046 | true | 1.000 | 1.000 | 1343 | no |
| EC-047 | true | 1.000 | 1.000 | 7415 | no |
| EC-048 | true | 1.000 | 1.000 | 1092 | no |
| EC-050 | true | 1.000 | 1.000 | 2032 | no |
| HC-001 | true | 1.000 | 0.700 | 1790 | no |
| HC-002 | true | 1.000 | 0.000 | 1554 | no |
| HC-003 | true | 1.000 | 1.000 | 1373 | no |
| HC-004 | true | 0.850 | 0.200 | 5206 | no |
| HC-005 | true | 1.000 | 0.900 | 1785 | no |
| HC-006 | true | 1.000 | 0.400 | 7605 | no |
| HC-007 | true | 1.000 | 1.000 | 1199 | no |
| HC-008 | true | 1.000 | 0.600 | 1288 | no |
| HC-009 | true | 0.950 | 0.600 | 1455 | no |
| HC-010 | true | 1.000 | 0.150 | 4467 | no |
| HC-011 | true | 1.000 | 0.200 | 1338 | no |
| HC-012 | true | 0.960 | 0.780 | 1268 | no |
| HC-013 | true | 1.000 | 0.000 | 1788 | no |
| HC-014 | true | 1.000 | 0.000 | 1815 | no |
| HC-015 | true | 0.950 | 0.720 | 5693 | no |
| HC-016 | true | 1.000 | 0.000 | 1133 | no |
| HC-017 | true | 1.000 | 1.000 | 1633 | no |
| HC-018 | true | 0.850 | 0.670 | 1436 | no |
| HC-019 | true | 0.750 | 0.750 | 1662 | no |
| HC-020 | true | 1.000 | 1.000 | 6460 | no |
| HC-021 | true | 1.000 | 0.400 | 1161 | no |
| HC-022 | true | 1.000 | 1.000 | 1414 | no |
| HC-023 | true | 1.000 | 0.200 | 1694 | no |
| HC-024 | true | 1.000 | 0.100 | 1124 | no |
| HC-025 | true | 0.980 | 0.250 | 6202 | no |
| HC-026 | true | 1.000 | 0.200 | 1629 | no |
| HC-027 | true | 0.600 | 0.400 | 1253 | no |
| HC-028 | true | 1.000 | 0.000 | 1822 | no |
| HC-029 | true | 1.000 | 0.200 | 1520 | no |
| HC-030 | true | 0.950 | 0.350 | 1375 | no |
| HC-031 | true | 0.920 | 0.100 | 1649 | no |
| HC-032 | true | 0.960 | 0.200 | 8134 | no |
