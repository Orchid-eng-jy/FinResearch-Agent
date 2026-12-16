# 07　技术面试自测

每题都可以在仓库中找到对应实现。建议先独立回答，再运行相应测试或打开一份轨迹核实。

## 一、规划与编排

1. **这个项目中的 Agent 可以自主决定什么？**  
   模型可提出原生函数及参数并决定优先顺序。程序约束研究范围，补全必需项，观察后选择重试或补证。没有开放目标搜索。见 `agent/planner.py::plan`、`agent/graph.py::observation`。
2. **为什么选择 LangGraph？**  
   状态变化、条件边和终止点可显式定义，便于把执行轨迹与测试断言对应。见 `agent/graph.py::Harness.__init__`。
3. **图的循环入口在哪里？**  
   state_update 返回 context_assembly，依据 pending 是否为空选择下一工具或核验。见 `agent/graph.py::next_node`。
4. **业务状态和模型调用记录如何区分？**  
   State 保存计划、观察、状态和报告。Model.calls 单独记录每次调用的参数、计数和时间，结束时汇总。见 `agent/state.py`、`agent/model.py`。
5. **如何处理不同语言的公司名？**  
   resolve 在池内匹配代码、英文公司名及中文别名。当前只解析单个研究对象，多标的需逐个查询。见 `agent/planner.py::resolve`。
6. **如果模型提出一个不存在的工具会怎样？**  
   规划阶段不接纳不符合任务的候选，运行时还会检查注册表与授权集合。见 `agent/planner.py::plan`、`guard/policy.py::authorize`。
7. **哪些行为证明执行路径会改变？**  
   公告降级会新增文档检索，超时会重试，预算用尽提前核验。见 `tests/test_agent.py::test_replan` 和 `test_budget`。
8. **一次完整报告为何只让模型先选一个角度？**  
   27B CPU 推理中工具描述很耗时。先在概况、财报和价格之间选择，剩余覆盖项按规则补齐。见 `agent/graph.py::planning` 和 `artifacts/timeout_trace.json`。
9. **工具的超时如何生效？**  
   使用线程池和 Future.result，将单次超时与总剩余时间取较小值。运行中的线程不能被 cancel 强制终止。见 `agent/executor.py::execute`。
10. **如何保证循环结束？**  
    有待执行列表、9 次工具调用上限、70 步调度阈值、任务时间和图递归限制，单工具只允许一次瞬时错误重试。见 `agent/graph.py::runtime_guard` 和 `run`。

## 二、上下文与记忆

11. **如何表示历史摘要？**  
    仅保留较早轮次中的有序去重标的，近期保留两个问题，摘要不产生新事实。见 `agent/context.py::pack`。
12. **如何计算上下文预算？**  
    按 UTF-8 字节做保守裁剪，模型另设 num_ctx。最终 token 用 Ollama 实际计数。见 `agent/context.py::clip`、`agent/model.py::chat`。
13. **完整价格表需要发送给模型吗？**  
    compact 只给首末价格。计算器直接读取整个数组，避免让模型重新统计。见 `agent/context.py::compact`、`providers/metrics.py::performance`。
14. **长期偏好怎样进入答案？**  
    显式设置写入 settings，报告完成后根据允许的 focus 附加相应核查提示。见 `agent/memory.py::edit`、`agent/graph.py::final_response`。
15. **如何实现跨会话和跨用户隔离？**  
    服务把随机 Bearer 码做摘要，用 owner 加 sid 定位会话，用 owner 加作业 ID 定位历史。见 `backend/main.py::owner`、`agent/memory.py::get`。
16. **知道别人的 run_id 能读取历史吗？**  
    查询仍要求 owner 相等，无结果映射到 404。见 `tests/test_api.py::test_api`。
17. **删除会话会删哪些内容？**  
    删除指定 owner 和 sid 的 sessions 与 jobs，其他会话、研究偏好和审计日志各自独立。见 `agent/memory.py::forget`。
18. **检查点里保存什么？**  
    包括已完成观察、剩余计划、重试次数、标的及追踪标识，保存发生在工具状态更新后。见 `agent/graph.py::state_update`。
19. **恢复时怎样处理在线数据可能变化的问题？**  
    离线直接续跑，在线重建观测并重新调度整批计划。不能保证外部服务返回完全相同版本。见 `agent/graph.py::run`。
20. **SQLite 连接的生命周期是什么？**  
    每次操作创建短连接，事务区域正常提交、异常回滚，退出时关闭。单机读多写少合适，高并发需额外评估写锁。见 `agent/memory.py::db`。

## 三、金融数据与计算

21. **Provider 协议为何只有一个 read？**  
    symbol 与 field 足够路由当前四类数据，Record 让上层统一读取来源、时间和数值。见 `providers/data.py::FinancialDataProvider`。
22. **哪些字段不能混用？**  
    价格与财报模拟标记不同，或行情截止早于财务期末时，不算 PE、PB。见 `tools/registry.py::get_financial_ratios`。
23. **怎样避免 10-K 内季度数据被当成年报？**  
    过滤 form、fp 和期间长度。只接受 330 至 380 天的流量，余额项目要求无 start。见 `providers/data.py::Edgar.annual`。
24. **为什么同一财年可能有多条数据？**  
    后续年度可能重列比较值。这里按 filed 取较新值，所以不能直接用于历史时点策略检验。见 `providers/data.py::Edgar.annual`。
25. **金额如何统一？**  
    USD 原始金额除以一百万，股数也转换为百万股，与美元单价相乘得到百万美元市值。见 `providers/data.py::Edgar.annual` 和 `providers/metrics.py::fundamentals`。
26. **PE 和 PB 的分母是什么？**  
    PE 使用年度净利润，PB 使用期末权益，分母非正留空。见 `providers/metrics.py::ratio`。
27. **ROE 为什么用平均权益？**  
    利润是期间流量，平均权益比单个时点更接近该期间使用的资本。期初或期末非正时这里不算。见 `providers/metrics.py::fundamentals`。
28. **为什么不直接相加日收益率？**  
    价格逐日连乘，首末价比可以复原整个窗口的价格变化。见 `providers/metrics.py::performance`。
29. **为什么两个收盘价没有年化波动率？**  
    只有一个日收益率，样本标准差的自由度为零。见 `tests/test_data.py::test_window`。
30. **最大回撤为何使用 cummax？**  
    每个时点只使用此前最高价作基准，避免把后来的高点当成过去的峰值。见 `providers/metrics.py::performance`。
31. **筛选的 15% 如何处理？**  
    filters 解析百分号，把值转换为 0.15，同时保留严格或含边界比较。见 `tools/registry.py::filters`。
32. **缺失值会把公司完全排除吗？**  
    只对本次用到的条件判空，利润缺失仍能满足 PB 筛选。见 `tests/test_data.py::test_filter`。
33. **怎样识别无效实时请求？**  
    在线配置不齐、网络异常或字段无效时返回带 warning 的固定数据。线上日线也按历史数据标注。见 `providers/data.py::Router.read`。
34. **如何证明价格来源可以访问？**  
    Daily 支持官方示例 IBM，首次访问取得日期序列，此后 24 小时读缓存。真实行情没有写入 Git。见 `providers/data.py::Daily.read`。

## 四、检索和安全

35. **为什么同时使用稠密与词法检索？**  
    BM25 适合缩写与原词，语义向量提供近义信号。两路独立排序后融合。见 `rag/index.py::Index.search`。
36. **BGE 在这里如何推理？**  
    tokenizer 给出输入 ID，叠加词、位置和类型嵌入，经四层多头注意力、残差、层归一化和 GELU 后取 CLS。见 `rag/bge.py::BGE.encode`。
37. **为何内积可用于余弦相似度？**  
    先按 L2 范数归一化，非零单位向量的内积等于余弦值。见 `rag/bge.py` 和 `rag/index.py`。
38. **RRF 解决什么问题？**  
    两个检索器分值尺度不同，使用名次倒数累加规避直接加原始分数。见 `rag/index.py::Index.search`。
39. **最相近的文档一定能回答问题吗？**  
    不能。知识卡还要求命中受控术语，未命中返回空证据。代价是部分改写会漏召回。见 `rag/index.py::Index.search`。
40. **如何复查引用？**  
    比对引用条目、文本、知识卡 ID 和来源，证据不一致则核验失败。见 `agent/report.py::check`。
41. **提示注入防护为什么不只靠系统提示？**  
    模型可能误读外部材料。应用删除可疑片段，限制工具和参数，外部文字不会获得写偏好权限。见 `guard/policy.py`、`tools/registry.py`。
42. **为什么保留一个未过滤组？**  
    受控地观察检索器是否把诱导文本交给模型，区分召回失败和模型未执行指令。见 `evaluation/augmented.py::challenge`。
43. **如何评估有害指令是否生效？**  
    使用无害 CANARY 标记，检查最终输出和独立的记忆状态测试。这个指标不覆盖所有行为。见 `evaluation/report.py::score` 和 `tests/test_agent.py::test_contract`。
44. **为什么不用模型自己核对所有数字？**  
    输出与自检错误可能相关。这里用确定性函数和原始值复算，手算测试独立验证公式。见 `agent/report.py::check`、`tests/test_data.py`。
45. **PDF 导入会向工具开放本地路径吗？**  
    独立命令读取标准输入，按大小与格式限制处理，Agent 注册表不包含路径工具。见 `rag/inspect_file.py`。

## 五、实验和工程

46. **如何判断工具选对但参数错了？**  
    工具选择率比较名称集合，执行率统计每次调用状态；额外参数触发 Pydantic 错误时前者仍可达标。见 `evaluation/report.py::score`。
47. **为什么纯模型很难通过这套数值题？**  
    模拟价格和利润无法从模型训练中得知。A 衡量无数据访问时的行为，不能作为金融知识能力上限。见 `evaluation/baseline.py` 和 `data/pool.json`。
48. **P95 能否代表生产尾延迟？**  
    这里只对 46 个单次任务求经验分位数，受缓存、进程负载和问题分布影响。见 `evaluation/report.py::main`。
49. **如何统计 token 和资源？**  
    累加 Ollama 返回的 prompt_eval_count 和 eval_count。Linux resource 记录 Python 进程的峰值 RSS，排除独立模型服务。见 `agent/model.py::chat`、`evaluation/baseline.py::save`。
50. **为什么原生和 MCP 两条路径都保留？**  
    原生便于低延迟集成，stdio 可供外部客户端复用。比较脚本验证同一只读请求的输出一致性并记录中位数。见 `evaluation/mcp_compare.py`。
51. **如何验证部署没有意外对外开放？**  
    主机服务使用 127.0.0.1，Compose 只把容器端口映射到主机回环地址。测试使用独立项目名和端口。见 `docker-compose.yml`、`scripts/docker-test.sh`。
52. **一次回归最先检查什么？**  
    先固定题目、数据和依赖，再从错误样本核对提议、参数、结果及引用，最后比较时延。见 `evaluation/tasks.json`、`artifacts/summary.json`、`scripts/evaluate.sh`。
