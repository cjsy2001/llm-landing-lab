# Eval run 2026-12-22T18-54-28Z-rag

- mode: rag
- provider: azure
- eval set: v1
- git sha: a2d6d785e0d91f13438d389a85c00f4e04fbea8a
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=None
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 40 | 1.000 | 0.999 | 0.913 | 6703 |
| single | 25 | 1.000 | 1.000 | 0.912 | 6703 |
| multi | 15 | 1.000 | 0.997 | 0.917 | 8201 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 1.000 | 3241 | no |
| EC-003 | true | 1.000 | 1.000 | 1290 | no |
| EC-005 | true | 1.000 | 0.700 | 1437 | no |
| EC-006 | true | 1.000 | 1.000 | 2165 | no |
| EC-007 | true | 1.000 | 1.000 | 1733 | no |
| EC-008 | true | 1.000 | 0.700 | 1439 | no |
| EC-009 | true | 1.000 | 1.000 | 1374 | no |
| EC-010 | true | 1.000 | 1.000 | 1599 | no |
| EC-011 | true | 1.000 | 1.000 | 1110 | no |
| EC-012 | true | 1.000 | 1.000 | 1589 | no |
| EC-013 | true | 1.000 | 0.500 | 7331 | no |
| EC-014 | true | 1.000 | 1.000 | 1408 | no |
| EC-015 | true | 1.000 | 1.000 | 1377 | no |
| EC-017 | true | 1.000 | 0.780 | 1393 | no |
| EC-018 | true | 1.000 | 0.750 | 1509 | no |
| EC-019 | true | 1.000 | 1.000 | 1112 | no |
| EC-021 | true | 1.000 | 1.000 | 1629 | no |
| EC-022 | true | 1.000 | 1.000 | 5064 | no |
| EC-024 | true | 1.000 | 1.000 | 1583 | no |
| EC-025 | true | 1.000 | 1.000 | 6371 | no |
| EC-026 | true | 1.000 | 1.000 | 1554 | no |
| EC-027 | true | 1.000 | 0.860 | 1008 | no |
| EC-028 | true | 1.000 | 0.500 | 6703 | no |
| EC-029 | true | 1.000 | 1.000 | 2359 | no |
| EC-030 | true | 1.000 | 1.000 | 1567 | no |
| EC-032 | true | 1.000 | 1.000 | 1064 | no |
| EC-033 | true | 1.000 | 0.800 | 1812 | no |
| EC-034 | true | 0.950 | 0.550 | 1035 | no |
| EC-036 | true | 1.000 | 1.000 | 1365 | no |
| EC-037 | true | 1.000 | 1.000 | 1379 | no |
| EC-038 | true | 1.000 | 1.000 | 1565 | no |
| EC-040 | true | 1.000 | 0.900 | 1398 | no |
| EC-041 | true | 1.000 | 0.500 | 1532 | no |
| EC-043 | true | 1.000 | 1.000 | 8201 | no |
| EC-044 | true | 1.000 | 1.000 | 1625 | no |
| EC-045 | true | 1.000 | 1.000 | 1691 | no |
| EC-046 | true | 1.000 | 1.000 | 1552 | no |
| EC-047 | true | 1.000 | 1.000 | 1195 | no |
| EC-048 | true | 1.000 | 1.000 | 1085 | no |
| EC-050 | true | 1.000 | 1.000 | 1560 | no |
