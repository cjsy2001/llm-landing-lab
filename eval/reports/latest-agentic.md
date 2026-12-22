# Eval run 2026-12-22T18-51-51Z-agentic

- mode: agentic
- provider: azure
- eval set: v1
- git sha: a2d6d785e0d91f13438d389a85c00f4e04fbea8a
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=v1
- latency_ms is measured in process, from the question to the final answer

| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 40 | 1.000 | 1.000 | 0.921 | 5501 |
| single | 25 | 1.000 | 1.000 | 0.909 | 4523 |
| multi | 15 | 1.000 | 1.000 | 0.940 | 10497 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.600 | 5501 | no |
| EC-003 | true | 1.000 | 0.800 | 2469 | no |
| EC-005 | true | 1.000 | 0.750 | 2766 | no |
| EC-006 | true | 1.000 | 1.000 | 2855 | no |
| EC-007 | true | 1.000 | 1.000 | 2552 | no |
| EC-008 | true | 1.000 | 0.500 | 2512 | no |
| EC-009 | true | 1.000 | 1.000 | 2521 | no |
| EC-010 | true | 1.000 | 1.000 | 3009 | no |
| EC-011 | true | 1.000 | 1.000 | 2801 | no |
| EC-012 | true | 1.000 | 1.000 | 3555 | no |
| EC-013 | true | 1.000 | 0.800 | 3397 | no |
| EC-014 | true | 1.000 | 1.000 | 2539 | no |
| EC-015 | true | 1.000 | 1.000 | 3403 | no |
| EC-017 | true | 1.000 | 0.800 | 2979 | no |
| EC-018 | true | 1.000 | 0.720 | 2741 | no |
| EC-019 | true | 1.000 | 1.000 | 3020 | no |
| EC-021 | true | 1.000 | 1.000 | 2620 | no |
| EC-022 | true | 1.000 | 1.000 | 2914 | no |
| EC-024 | true | 1.000 | 1.000 | 3303 | no |
| EC-025 | true | 1.000 | 1.000 | 3117 | no |
| EC-026 | true | 1.000 | 1.000 | 3175 | no |
| EC-027 | true | 1.000 | 0.900 | 2914 | no |
| EC-028 | true | 1.000 | 0.860 | 2644 | no |
| EC-029 | true | 1.000 | 1.000 | 3217 | no |
| EC-030 | true | 1.000 | 1.000 | 4523 | no |
| EC-032 | true | 1.000 | 1.000 | 2595 | no |
| EC-033 | true | 1.000 | 0.800 | 3131 | no |
| EC-034 | true | 1.000 | 0.800 | 3331 | no |
| EC-036 | true | 1.000 | 1.000 | 2995 | no |
| EC-037 | true | 1.000 | 1.000 | 2593 | no |
| EC-038 | true | 1.000 | 1.000 | 3709 | no |
| EC-040 | true | 1.000 | 1.000 | 2753 | no |
| EC-041 | true | 1.000 | 0.500 | 2321 | no |
| EC-043 | true | 1.000 | 1.000 | 8366 | no |
| EC-044 | true | 1.000 | 1.000 | 4132 | no |
| EC-045 | true | 1.000 | 1.000 | 3165 | no |
| EC-046 | true | 1.000 | 1.000 | 2951 | no |
| EC-047 | true | 1.000 | 1.000 | 2282 | no |
| EC-048 | true | 1.000 | 1.000 | 10497 | no |
| EC-050 | true | 1.000 | 1.000 | 4625 | no |
