# Eval run 2026-12-25T21-20-17Z-rag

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
| all | 72 | 1.000 | 0.975 | 0.704 | 7416 |
| single | 25 | 1.000 | 1.000 | 0.906 | 5720 |
| multi | 15 | 1.000 | 0.995 | 0.905 | 5564 |
| chained | 12 | 1.000 | 0.950 | 0.543 | 7710 |
| wide | 10 | 1.000 | 0.911 | 0.532 | 7416 |
| personal | 10 | 1.000 | 0.975 | 0.260 | 7682 |
| headline | 22 | 1.000 | 0.932 | 0.538 | 7672 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.500 | 3752 | no |
| EC-003 | true | 1.000 | 1.000 | 1207 | no |
| EC-005 | true | 1.000 | 0.750 | 1598 | no |
| EC-006 | true | 1.000 | 1.000 | 1304 | no |
| EC-007 | true | 1.000 | 1.000 | 6226 | no |
| EC-008 | true | 1.000 | 1.000 | 1324 | no |
| EC-009 | true | 1.000 | 1.000 | 5537 | no |
| EC-010 | true | 1.000 | 1.000 | 1308 | no |
| EC-011 | true | 1.000 | 1.000 | 1514 | no |
| EC-012 | true | 1.000 | 1.000 | 1444 | no |
| EC-013 | true | 1.000 | 0.600 | 1663 | no |
| EC-014 | true | 1.000 | 1.000 | 1036 | no |
| EC-015 | true | 1.000 | 1.000 | 998 | no |
| EC-017 | true | 1.000 | 1.000 | 1480 | no |
| EC-018 | true | 1.000 | 0.800 | 1675 | no |
| EC-019 | true | 1.000 | 1.000 | 1059 | no |
| EC-021 | true | 1.000 | 1.000 | 4896 | no |
| EC-022 | true | 1.000 | 1.000 | 1208 | no |
| EC-024 | true | 1.000 | 1.000 | 4826 | no |
| EC-025 | true | 1.000 | 1.000 | 1335 | no |
| EC-026 | true | 1.000 | 1.000 | 4525 | no |
| EC-027 | true | 1.000 | 0.500 | 1390 | no |
| EC-028 | true | 1.000 | 0.500 | 5618 | no |
| EC-029 | true | 1.000 | 1.000 | 1317 | no |
| EC-030 | true | 1.000 | 1.000 | 5720 | no |
| EC-032 | true | 1.000 | 1.000 | 1310 | no |
| EC-033 | true | 1.000 | 0.500 | 1245 | no |
| EC-034 | true | 0.950 | 0.450 | 1442 | no |
| EC-036 | true | 1.000 | 1.000 | 1538 | no |
| EC-037 | true | 1.000 | 1.000 | 5564 | no |
| EC-038 | true | 1.000 | 1.000 | 1714 | no |
| EC-040 | true | 1.000 | 1.000 | 1576 | no |
| EC-041 | true | 0.980 | 0.620 | 1591 | no |
| EC-043 | true | 1.000 | 1.000 | 1136 | no |
| EC-044 | true | 1.000 | 1.000 | 1692 | no |
| EC-045 | true | 1.000 | 1.000 | 1585 | no |
| EC-046 | true | 1.000 | 1.000 | 1480 | no |
| EC-047 | true | 1.000 | 1.000 | 1345 | no |
| EC-048 | true | 1.000 | 1.000 | 1257 | no |
| EC-050 | true | 1.000 | 1.000 | 1627 | no |
| HC-001 | true | 1.000 | 0.800 | 1308 | no |
| HC-002 | true | 1.000 | 0.200 | 4858 | no |
| HC-003 | true | 1.000 | 1.000 | 1195 | no |
| HC-004 | true | 0.730 | 0.080 | 5029 | no |
| HC-005 | true | 1.000 | 0.900 | 1451 | no |
| HC-006 | true | 0.960 | 0.300 | 7672 | no |
| HC-007 | true | 1.000 | 1.000 | 1234 | no |
| HC-008 | true | 1.000 | 0.500 | 1160 | no |
| HC-009 | true | 0.950 | 0.600 | 1258 | no |
| HC-010 | true | 1.000 | 0.000 | 7710 | no |
| HC-011 | true | 0.800 | 0.400 | 1517 | no |
| HC-012 | true | 0.960 | 0.740 | 1396 | no |
| HC-013 | true | 1.000 | 0.000 | 1295 | no |
| HC-014 | true | 0.700 | 0.200 | 7416 | no |
| HC-015 | true | 0.930 | 0.460 | 1596 | no |
| HC-016 | true | 1.000 | 0.000 | 1286 | no |
| HC-017 | true | 1.000 | 1.000 | 1574 | no |
| HC-018 | true | 0.980 | 0.660 | 1630 | no |
| HC-019 | true | 0.500 | 0.750 | 1823 | no |
| HC-020 | true | 1.000 | 1.000 | 1525 | no |
| HC-021 | true | 1.000 | 0.250 | 1050 | no |
| HC-022 | true | 1.000 | 1.000 | 1314 | no |
| HC-023 | true | 0.950 | 0.100 | 7682 | no |
| HC-024 | true | 1.000 | 0.200 | 1145 | no |
| HC-025 | true | 1.000 | 0.400 | 1359 | no |
| HC-026 | true | 1.000 | 0.500 | 1332 | no |
| HC-027 | true | 0.900 | 0.600 | 1567 | no |
| HC-028 | true | 1.000 | 0.000 | 1361 | no |
| HC-029 | true | 1.000 | 0.400 | 1271 | no |
| HC-030 | true | 1.000 | 0.200 | 1299 | no |
| HC-031 | true | 0.900 | 0.000 | 1530 | no |
| HC-032 | true | 1.000 | 0.200 | 5324 | no |
