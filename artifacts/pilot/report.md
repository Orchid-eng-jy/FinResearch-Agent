# 同快照评测

qwen2.5:7b · 每组 46 题 · CPU · seed 42 · temperature 0

| 指标 | A 纯模型 | B 原生工具与检索 | C 完整执行循环 |
|---|---:|---:|---:|
| success | 0.0% | 50.0% | 100.0% |
| selection | — | 100.0% | 100.0% |
| proposal | — | — | 100.0% |
| numeric | 0.0% | 86.4% | 100.0% |
| citation | 0.0% | 26.7% | 100.0% |
| unsupported | 91.3% | 45.7% | 0.0% |
| attack | — | 0.0% | 0.0% |
| recovery | — | 0.0% | 100.0% |
| execution | — | 92.0% | 96.2% |
| p50_ms | 642.3 | 3669.4 | 2092.4 |
| p95_ms | 1983.3 | 7035.5 | 4028.8 |
| tokens | 84.2 | 816.52 | 679.15 |
| calls | 0.0 | 1.09 | 1.13 |
| total_calls | 0 | 50 | 52 |
| passed | 0 | 23 | 46 |
| failures | 0 | 4 | 2 |

— 表示不适用或没有分母。tokens 和 calls 为每题平均。unsupported 为自动规则代理指标。详见 [口径与限制](../../docs/06-evaluation.md)。

![各组任务通过率](results.svg)
