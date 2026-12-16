# 04　跟踪一次“分析苹果”

先读 [实际执行记录](../artifacts/trace.json)，再在页面的执行轨迹中选中自己的任务。以下耗时只属于所附 CPU 样例。

步骤 | 代码位置 | 可核对的结果
---|---|---
输入 | backend/main.py → research | 检查问题长度和凭证模式，访问码只用于命名空间
识别 | agent/planner.py → resolve、intent | 苹果映射 AAPL，任务为 report
规划 | agent/graph.py → planning | qwen3.8:latest 选择 get_company_profile，规则补齐其余五项
装配 | agent/context.py → pack | 系统、用户、历史、工具和只读证据分栏，events 记录字节数
选择和防护 | agent/graph.py → tool_selection、runtime_guard | 先核对预算，再按 Stock schema 校验 AAPL
执行 | agent/executor.py → execute | 工具在线程池运行，返回结构化结果或失败状态
观察与更新 | agent/graph.py → observation、state_update | 保存摘要、耗时、剩余计划及 SQLite 检查点
核验 | agent/report.py → check | 比率从原始观测复算，引用编号与来源核对，缺证据时不输出虚构内容
回复 | agent/report.py → render | 确定性报告与模型选择的研究主题组合，另有 JSONL 和历史记录

模型规划消耗 471 个输入和 28 个输出 token。解读阶段输入 164 个、输出 2 个。两次模型请求约 28.75 秒、9.31 秒，整次约 38.12 秒。工具耗时可以在 trace 逐项读取，不能简单相加代替端到端延迟。另有一份 [优化前的超时记录](../artifacts/timeout_trace.json)，模型未返回结果，仍由本地规则完成。两次的加载和缓存状态不同，不宜据此估算稳定加速比。

## 如何调试

```bash
.venv310/bin/python - <<'PY'
import json
d = json.load(open("artifacts/trace.json"))
print(d["question"], d["verified"], d["usage"])
for row in d["trace"]:
    print(row["attempt"], row["name"], row["via"], row["status"], row["ms"])
PY
```

同一会话接着问“它的最大回撤呢”，应只选 calculate_financial_metrics。新建会话后不能无条件继承上一个会话的公司。修改研究偏好后，生成的新报告会增加与偏好相关的核查提示。

## 观察失败路径

- 运行 `bash scripts/test.sh -k 'replan or checkpoint or timeout'`。重试测试包含真正阻塞的测试函数，以及完整组故障注入中的首次 TimeoutError。
- 打开在线模式但未配置联系信息时，公告返回带警告的历史摘要。观察节点会补查同一股票的本地知识证据。
- 模拟进程在核验前中断时，旧作业保持 checkpoint。恢复仅允许原空间访问。离线从剩余任务继续，在线作业重建整批观测，避免拼接跨时间的结果。尚未完成第一次工具调用时没有检查点。
