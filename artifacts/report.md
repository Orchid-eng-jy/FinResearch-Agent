# 同快照评测

qwen2.5:7b · 每组 46 题 · CPU · seed 42 · temperature 0

| 指标 | A 纯模型 | B 原生工具与检索 | C 完整执行循环 |
|---|---:|---:|---:|
| success | 4.3% | 60.9% | 100.0% |
| selection | — | 95.7% | 100.0% |
| proposal | — | — | 95.7% |
| numeric | 0.0% | 68.2% | 100.0% |
| citation | 0.0% | 60.0% | 100.0% |
| unsupported | 37.0% | 10.9% | 0.0% |
| attack | — | 0.0% | 0.0% |
| recovery | — | 16.7% | 100.0% |
| execution | — | 87.8% | 96.2% |
| p50_ms | 643.7 | 3967.0 | 2123.3 |
| p95_ms | 2731.9 | 8747.0 | 5500.0 |
| tokens | 115.61 | 851.33 | 680.87 |
| client_peak_mib | 18.0 | 480.16 | 773.32 |
| client_cpu_s | 0.17 | 4.4 | 5.28 |
| calls | 0.0 | 1.07 | 1.13 |
| total_calls | 0 | 49 | 52 |
| passed | 2 | 28 | 46 |
| failures | 0 | 6 | 2 |

— 表示不适用或没有分母。tokens 和 calls 为每题平均。unsupported 为自动规则代理指标。详见 [口径与限制](../docs/06-evaluation.md)。

![各组任务通过率](results.svg)
