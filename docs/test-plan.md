# 测试计划（test-plan.md）

原则：
- 正常路径：每条验收标准至少一个测试。
- 边界：空、超长、刚好等于阈值、不存在的日期。
- 错误输入：用户乱填、模型乱答。
- 假模型：测试不联网，稳定、必须全绿。

| 验收点 | 测试（实际测试名） | 类型 |
|---|---|---|
| F1 正常添加 | `test_manual_event_valid` | 正常 |
| F1 标题为空/超长 | `test_title_boundaries`、`test_title_at_limit_is_allowed` | 边界 |
| F1 日期不存在 | `test_invalid_dates` | 边界 |
| F1 闰年 2 月 29 日 | `test_valid_dates`（2028-02-29） | 边界 |
| F1 非法时间 | `test_invalid_times` | 边界 |
| F1 结束早于/等于开始 | `test_end_before_or_equal_start` | 边界 |
| F1 地点/备注超长 | `test_optional_text_limits` | 边界 |
| F2 合法解析 | `test_parse_notice_valid` | 假模型 |
| F2 evidence 编造 | `test_parse_rejects_fabricated_evidence` | 假模型/安全 |
| F2 非法日期 | `test_parse_rejects_invalid_date` | 假模型/边界 |
| F2 缺少 evidence | `test_parse_rejects_missing_evidence` | 假模型/边界 |
| F2 超过 20 条 | `test_parse_caps_at_20_and_reports_extra` | 假模型/边界 |
| F2 非 JSON | `test_parse_model_output_non_json` | 假模型/错误 |
| F2 提示注入角色隔离 | `test_notice_is_in_user_message_not_system` | 假模型/安全 |
| F2 evidence 空白归一化 | `test_evidence_whitespace_normalized` | 假模型 |
| F3 解析不自动保存 | `test_parse_does_not_save` | 接口 |
| F3 只确认选中项 | `test_confirm_saves_only_selected` | 接口 |
| F3 重复跳过 | `test_confirm_dedupes` | 接口 |
| F3 非法确认不部分写入 | `test_confirm_invalid_does_not_partial_save` | 接口 |
| F4 排序 | `test_events_sorted_by_date_and_start` | 存储 |
| F4 搜索标题/地点 | `test_search_title_and_location` | 存储/接口 |
| F4 删除 | `test_delete` | 存储/接口 |
| F5 无 key 解析 503 | `test_parse_returns_503_without_config` | 接口 |
| F5 无 key 手工功能正常 | `test_manual_works_without_key` | 接口 |
| F5 模型错误不崩溃 | `test_parse_model_error_returns_502` | 接口 |
| 页面可用 | `test_index_page` | 接口 |
| 模型返回非 JSON | `test_parse_non_json_returns_502` | 接口 |
| 配置状态 | `test_config_endpoint_reports_env` | 接口 |
| 模型 HTTP 调用格式 | `test_call_llm_builds_openai_compatible_request` | 假 HTTP |
| 模型 HTTP 错误不泄露 key | `test_call_llm_http_error_does_not_leak_key` | 假 HTTP/安全 |
| 模型返回非法 JSON | `test_call_llm_invalid_json_raises_llm_error` | 假 HTTP/错误 |
| 模型返回结构异常 | `test_call_llm_missing_choices_raises_llm_error` | 假 HTTP/错误 |
| 占位符 key 不算已配置 | `test_placeholder_key_is_not_configured` | 配置/安全 |
| 模型超时可配置 | `test_call_llm_uses_timeout_env` | 配置 |
| 401 有明确提示且不泄露 key | `test_call_llm_401_message_has_hint_and_no_key` | 假 HTTP/安全 |
| 日期范围上下界 | `test_date_range_boundaries` | 模型/边界 |
| 地点和备注刚好到上限 | `test_optional_text_exact_limits_allowed` | 模型/边界 |
| 确认超过 20 条被拒绝 | `test_confirm_rejects_more_than_20_events` | 接口/边界 |

不放进必绿测试的：真模型“黄金用例”手动跑，记录到 AI 协作日志。
