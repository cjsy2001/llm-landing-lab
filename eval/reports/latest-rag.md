# Eval run 2026-12-21T22-37-20Z-rag

- mode: rag
- provider: azure
- eval set: v1
- git sha: 758642a0cb94110c97c110a5a9a9dd2709d3ac05
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=None
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 40 | 1.000 | 0.999 | 0.918 | 5447 |
| single | 25 | 1.000 | 1.000 | 0.923 | 4250 |
| multi | 15 | 1.000 | 0.997 | 0.910 | 7884 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 1.000 | 4250 | no |
| EC-003 | true | 1.000 | 1.000 | 1378 | no |
| EC-005 | true | 1.000 | 0.500 | 1503 | no |
| EC-006 | true | 1.000 | 1.000 | 1683 | no |
| EC-007 | true | 1.000 | 1.000 | 1532 | no |
| EC-008 | true | 1.000 | 1.000 | 1576 | no |
| EC-009 | true | 1.000 | 1.000 | 1566 | no |
| EC-010 | true | 1.000 | 1.000 | 1570 | no |
| EC-011 | true | 1.000 | 1.000 | 1655 | no |
| EC-012 | true | 1.000 | 1.000 | 1681 | no |
| EC-013 | true | 1.000 | 0.500 | 1528 | no |
| EC-014 | true | 1.000 | 1.000 | 1362 | no |
| EC-015 | true | 1.000 | 1.000 | 2870 | no |
| EC-017 | true | 1.000 | 0.830 | 1726 | no |
| EC-018 | true | 1.000 | 0.750 | 2494 | no |
| EC-019 | true | 1.000 | 1.000 | 1554 | no |
| EC-021 | true | 1.000 | 1.000 | 1554 | no |
| EC-022 | true | 1.000 | 1.000 | 6563 | no |
| EC-024 | true | 1.000 | 1.000 | 1678 | no |
| EC-025 | true | 1.000 | 1.000 | 1849 | no |
| EC-026 | true | 1.000 | 1.000 | 2007 | no |
| EC-027 | true | 1.000 | 0.800 | 1504 | no |
| EC-028 | true | 1.000 | 0.700 | 1199 | no |
| EC-029 | true | 1.000 | 1.000 | 1689 | no |
| EC-030 | true | 1.000 | 1.000 | 1721 | no |
| EC-032 | true | 1.000 | 1.000 | 2716 | no |
| EC-033 | true | 1.000 | 0.500 | 1955 | no |
| EC-034 | true | 0.950 | 0.600 | 2223 | no |
| EC-036 | true | 1.000 | 1.000 | 1740 | no |
| EC-037 | true | 1.000 | 1.000 | 1692 | no |
| EC-038 | true | 1.000 | 0.950 | 1756 | no |
| EC-040 | true | 1.000 | 1.000 | 1770 | no |
| EC-041 | true | 1.000 | 0.600 | 7884 | no |
| EC-043 | true | 1.000 | 1.000 | 1511 | no |
| EC-044 | true | 1.000 | 1.000 | 1725 | no |
| EC-045 | true | 1.000 | 1.000 | 1640 | no |
| EC-046 | true | 1.000 | 1.000 | 1508 | no |
| EC-047 | true | 1.000 | 1.000 | 1754 | no |
| EC-048 | true | 1.000 | 1.000 | 5447 | no |
| EC-050 | true | 1.000 | 1.000 | 1633 | no |
