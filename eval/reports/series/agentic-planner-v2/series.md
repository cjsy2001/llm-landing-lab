# Eval series agentic-planner-v2

- mode: agentic
- provider: azure
- eval set: v2
- git sha: 1965cfa775bf2d226f469fa37c79c053f6d61427
- corpus hash: 4e5264e119884b8c7bf4ad854e0e89a74de35b64e1e81ec5be10c8b4bb43bc26
- temperature: default
- models: chat=chat, embed=embed, judge=chat
- prompt versions: answer=v1, judge=v1, planner=v2
- n_runs: 5
- cases: 72

Each cell is the mean over the runs ± the sample standard deviation (min to max).

| subset | retrieval hit rate | groundedness | correctness | full source coverage | p95 latency ms |
|---|---|---|---|---|---|
| all | 0.997 ± 0.006 (0.986 to 1.000) | 0.965 ± 0.009 (0.955 to 0.978) | 0.831 ± 0.011 (0.814 to 0.843) | 0.778 ± 0.000 (0.778 to 0.778) | 9534 ± 903 (8206 to 10745) |
| single | 1.000 ± 0.000 (1.000 to 1.000) | 1.000 ± 0.000 (1.000 to 1.000) | 0.919 ± 0.014 (0.898 to 0.935) | 1.000 ± 0.000 (1.000 to 1.000) | 6820 ± 2697 (3384 to 8918) |
| multi | 1.000 ± 0.000 (1.000 to 1.000) | 0.996 ± 0.009 (0.979 to 1.000) | 0.917 ± 0.021 (0.887 to 0.940) | 0.867 ± 0.000 (0.867 to 0.867) | 9849 ± 1714 (8483 to 12683) |
| chained | 1.000 ± 0.000 (1.000 to 1.000) | 0.962 ± 0.016 (0.947 to 0.982) | 0.765 ± 0.040 (0.708 to 0.812) | 0.500 ± 0.000 (0.500 to 0.500) | 8060 ± 1578 (5585 to 9928) |
| wide | 1.000 ± 0.000 (1.000 to 1.000) | 0.950 ± 0.029 (0.900 to 0.973) | 0.879 ± 0.057 (0.826 to 0.957) | 0.300 ± 0.000 (0.300 to 0.300) | 10675 ± 3678 (4929 to 14671) |
| personal | 0.980 ± 0.045 (0.900 to 1.000) | 0.851 ± 0.048 (0.807 to 0.930) | 0.509 ± 0.097 (0.430 to 0.660) | 0.900 ± 0.000 (0.900 to 0.900) | 9419 ± 948 (8358 to 10283) |
| headline | 1.000 ± 0.000 (1.000 to 1.000) | 0.956 ± 0.014 (0.940 to 0.978) | 0.817 ± 0.028 (0.782 to 0.858) | 0.409 ± 0.000 (0.409 to 0.409) | 9011 ± 964 (7552 to 9821) |
