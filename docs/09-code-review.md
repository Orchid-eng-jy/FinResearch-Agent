# 09　交付前代码审查

| 发现 | 修改 | 如何回归 |
|---|---|---|
| Python 3.10 的 Future 超时未被识别为重试类 | 单独识别 concurrent.futures.TimeoutError | tests/test_agent.py 的 test_timeout 运行阻塞函数 |
| 单次输出的筛选匹配标记可能与数值不一致 | 复核原始数据、比较算符、行与结果集合，再比较计划条件 | test_screen_verification 修改一个 PE 后检查拒绝 |
| 无关股票的数值问题可能得到术语卡 | 对未知标的的显式数值请求停止调度 | test_scope 使用池外代码和公司名 |
| 报告传入全部工具与较长上下文，27B CPU 请求超时 | 报告只提供三个起点，裁剪解读材料 | artifacts/trace.json 与 timeout_trace.json |
| 在线中断后旧观测可能与新数据混用 | 恢复在线作业时重新规划已保存的整批调用 | agent/graph.py 的 run。离线恢复有自动化测试，实际外部服务中断恢复仍待验证 |
| Compose 中 UI 进程启动早于页面可用 | 添加 Streamlit 健康检查，等待两个服务就绪 | scripts/docker-test.sh |
| 示例编号影响拒答和引用 | 移除示例，限制数值格式适用范围，保留初轮结果并完整重跑 | artifacts/pilot 与 artifacts/report.md |

## 仍需关注

- 只支持单标的及有限比较语法。不能靠当前题库推断复杂指代、跨公司比较和长文档推理的正确性。
- 虽然会对引用做范围与内容校验，但 C 组对同一受控知识卡做原文摘取。自然语言同义表达仍需人工评估。
- 真实用户部署前应完善权限管理、日志到期清理、分布式限流、数据授权检查与独立计算核对。
