# Eval run 2026-12-25T21-48-16Z-agentic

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
| all | 72 | 1.000 | 0.963 | 0.857 | 9641 |
| single | 25 | 1.000 | 1.000 | 0.912 | 8800 |
| multi | 15 | 1.000 | 0.997 | 0.913 | 10340 |
| chained | 12 | 1.000 | 0.946 | 0.816 | 10618 |
| wide | 10 | 1.000 | 0.955 | 0.842 | 11875 |
| personal | 10 | 1.000 | 0.849 | 0.700 | 8788 |
| headline | 22 | 1.000 | 0.950 | 0.828 | 10618 |

| case | retrieval hit | groundedness | correctness | latency ms | refused |
|---|---|---|---|---|---|
| EC-001 | true | 1.000 | 0.800 | 5237 | no |
| EC-003 | true | 1.000 | 0.800 | 2302 | no |
| EC-005 | true | 1.000 | 0.600 | 2305 | no |
| EC-006 | true | 1.000 | 1.000 | 2638 | no |
| EC-007 | true | 1.000 | 1.000 | 2802 | no |
| EC-008 | true | 1.000 | 0.500 | 5775 | no |
| EC-009 | true | 1.000 | 1.000 | 5547 | no |
| EC-010 | true | 1.000 | 1.000 | 4690 | no |
| EC-011 | true | 1.000 | 1.000 | 2737 | no |
| EC-012 | true | 1.000 | 1.000 | 8628 | no |
| EC-013 | true | 1.000 | 0.800 | 2142 | no |
| EC-014 | true | 1.000 | 1.000 | 5879 | no |
| EC-015 | true | 1.000 | 1.000 | 2488 | no |
| EC-017 | true | 1.000 | 0.500 | 2488 | no |
| EC-018 | true | 1.000 | 1.000 | 2227 | no |
| EC-019 | true | 1.000 | 1.000 | 9047 | no |
| EC-021 | true | 1.000 | 1.000 | 2707 | no |
| EC-022 | true | 1.000 | 1.000 | 7534 | no |
| EC-024 | true | 1.000 | 1.000 | 2768 | no |
| EC-025 | true | 1.000 | 1.000 | 8800 | no |
| EC-026 | true | 1.000 | 1.000 | 2590 | no |
| EC-027 | true | 1.000 | 0.800 | 3354 | no |
| EC-028 | true | 1.000 | 1.000 | 7258 | no |
| EC-029 | true | 1.000 | 1.000 | 2281 | no |
| EC-030 | true | 1.000 | 1.000 | 2270 | no |
| EC-032 | true | 1.000 | 1.000 | 2560 | no |
| EC-033 | true | 1.000 | 0.600 | 3044 | no |
| EC-034 | true | 1.000 | 0.750 | 10340 | no |
| EC-036 | true | 1.000 | 1.000 | 2519 | no |
| EC-037 | true | 1.000 | 1.000 | 1933 | no |
| EC-038 | true | 1.000 | 1.000 | 8562 | no |
| EC-040 | true | 1.000 | 1.000 | 2789 | no |
| EC-041 | true | 0.960 | 0.350 | 3429 | no |
| EC-043 | true | 1.000 | 1.000 | 4068 | no |
| EC-044 | true | 1.000 | 1.000 | 2591 | no |
| EC-045 | true | 1.000 | 1.000 | 2967 | no |
| EC-046 | true | 1.000 | 1.000 | 2852 | no |
| EC-047 | true | 1.000 | 1.000 | 1944 | no |
| EC-048 | true | 1.000 | 1.000 | 4921 | no |
| EC-050 | true | 1.000 | 1.000 | 3610 | no |
| HC-001 | true | 0.500 | 0.700 | 5589 | no |
| HC-002 | true | 1.000 | 1.000 | 10618 | no |
| HC-003 | true | 1.000 | 1.000 | 2409 | no |
| HC-004 | true | 1.000 | 0.950 | 3958 | no |
| HC-005 | true | 1.000 | 0.920 | 3173 | no |
| HC-006 | true | 1.000 | 1.000 | 6731 | no |
| HC-007 | true | 1.000 | 1.000 | 3539 | no |
| HC-008 | true | 1.000 | 0.600 | 8906 | no |
| HC-009 | true | 0.930 | 0.580 | 3377 | no |
| HC-010 | true | 0.950 | 0.200 | 2916 | no |
| HC-011 | true | 1.000 | 1.000 | 3709 | no |
| HC-012 | true | 0.970 | 0.840 | 9036 | no |
| HC-013 | true | 1.000 | 0.500 | 9641 | no |
| HC-014 | true | 1.000 | 1.000 | 2786 | no |
| HC-015 | true | 1.000 | 0.860 | 2923 | no |
| HC-016 | true | 0.720 | 0.440 | 8981 | no |
| HC-017 | true | 1.000 | 1.000 | 2915 | no |
| HC-018 | true | 1.000 | 1.000 | 3370 | no |
| HC-019 | true | 1.000 | 1.000 | 11875 | no |
| HC-020 | true | 1.000 | 1.000 | 6232 | no |
| HC-021 | true | 0.830 | 0.620 | 7942 | no |
| HC-022 | true | 1.000 | 1.000 | 2332 | no |
| HC-023 | true | 1.000 | 0.000 | 7144 | no |
| HC-024 | true | 0.500 | 0.950 | 7715 | no |
| HC-025 | true | 1.000 | 1.000 | 8788 | no |
| HC-026 | true | 1.000 | 1.000 | 2535 | no |
| HC-027 | true | 0.600 | 0.400 | 7144 | no |
| HC-028 | true | 1.000 | 0.500 | 3072 | no |
| HC-029 | true | 1.000 | 1.000 | 8287 | no |
| HC-030 | true | 0.950 | 0.200 | 2783 | no |
| HC-031 | true | 0.940 | 0.950 | 6656 | no |
| HC-032 | true | 0.500 | 1.000 | 2714 | no |
