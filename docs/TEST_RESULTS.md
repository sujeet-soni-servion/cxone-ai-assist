# End-to-end integration test results

Command: `python -m pytest -v` (Python 3.12, Windows 11, run 2026-12-30).
Ollama was not installed: retrieval ran in keyword mode, and the LLM and vector paths used a stubbed model.
The MCP server ran as a real subprocess.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: cxone-ai-assist
plugins: anyio-4.17.0, huggingface_hub-2.8.0, langsmith-0.18.4
collecting ... collected 63 items

tests/test_integration.py::test_requirement_to_solution PASSED           [  1%]
tests/test_integration.py::test_intake_returns_structured_requirements PASSED [  3%]
tests/test_integration.py::test_session_keeps_context_across_requests PASSED [  4%]
tests/test_integration.py::test_sessions_are_isolated_and_deletable PASSED [  6%]
tests/test_integration.py::test_vague_requirement_asks_for_clarification PASSED [  7%]
tests/test_integration.py::test_undocumented_capability_is_flagged_after_second_retrieval PASSED [  9%]
tests/test_integration.py::test_summary_comes_from_first_meaningful_turn PASSED [ 11%]
tests/test_integration.py::test_invalid_input_returns_error_envelope[body0] PASSED [ 12%]
tests/test_integration.py::test_invalid_input_returns_error_envelope[body1] PASSED [ 14%]
tests/test_integration.py::test_invalid_input_returns_error_envelope[body2] PASSED [ 15%]
tests/test_integration.py::test_invalid_input_returns_error_envelope[body3] PASSED [ 17%]
tests/test_integration.py::test_invalid_input_returns_error_envelope[body4] PASSED [ 19%]
tests/test_integration.py::test_unknown_session_and_route PASSED         [ 20%]
tests/test_integration.py::test_mcp_unavailable PASSED                   [ 22%]
tests/test_integration.py::test_rag_failure_falls_back_to_mcp_search PASSED [ 23%]
tests/test_integration.py::test_retrieval_and_mcp_both_down PASSED       [ 25%]
tests/test_integration.py::test_unexpected_error_is_not_leaked PASSED    [ 26%]
tests/test_integration.py::test_llm_and_vector_path PASSED               [ 28%]
tests/test_integration.py::test_llm_errors_fall_back PASSED              [ 30%]
tests/test_integration.py::test_mcp_tools_discovery_and_validation PASSED [ 31%]
tests/test_integration.py::test_draft_is_validated_then_approved_once PASSED [ 33%]
tests/test_integration.py::test_approval_rules PASSED                    [ 34%]
tests/test_integration.py::test_stale_draft_cannot_be_approved PASSED    [ 36%]
tests/test_integration.py::test_nothing_to_approve PASSED                [ 38%]
tests/test_integration.py::test_invented_figure_is_caught_and_revised PASSED [ 39%]
tests/test_integration.py::test_sensitive_data_is_masked_before_storage PASSED [ 41%]
tests/test_integration.py::test_foreign_host_is_rejected PASSED          [ 42%]
tests/test_integration.py::test_ollama_probe_is_cached PASSED            [ 44%]
tests/test_integration.py::test_mcp_session_is_reused_and_recovers_from_a_crash PASSED [ 46%]
tests/test_integration.py::test_model_cannot_restore_a_ruled_out_capability PASSED [ 47%]
tests/test_use_cases.py::test_use_case[UC01-Intelligent IVR] PASSED      [ 49%]
tests/test_use_cases.py::test_use_case[UC02-Skills-based routing] PASSED [ 50%]
tests/test_use_cases.py::test_use_case[UC03-Queued callback] PASSED      [ 52%]
tests/test_use_cases.py::test_use_case[UC04-Omnichannel service] PASSED  [ 53%]
tests/test_use_cases.py::test_use_case[UC05-CRM screen pop] PASSED       [ 55%]
tests/test_use_cases.py::test_use_case[UC06-Self-service virtual agent] PASSED [ 57%]
tests/test_use_cases.py::test_use_case[UC07-Call recording and compliance] PASSED [ 58%]
tests/test_use_cases.py::test_use_case[UC08-Quality management] PASSED   [ 60%]
tests/test_use_cases.py::test_use_case[UC09-Workforce management] PASSED [ 61%]
tests/test_use_cases.py::test_use_case[UC10-Real-time and historical reporting] PASSED [ 63%]
tests/test_use_cases.py::test_use_case[UC11-Outbound campaigns] PASSED   [ 65%]
tests/test_use_cases.py::test_use_case[UC12-Agent assist] PASSED         [ 66%]
tests/test_use_cases.py::test_use_case[UC13-Interaction analytics] PASSED [ 68%]
tests/test_use_cases.py::test_use_case[UC14-Post-contact surveys] PASSED [ 69%]
tests/test_use_cases.py::test_use_case[UC15-Remote and multi-site agents] PASSED [ 71%]
tests/test_use_cases.py::test_use_case[IN01-Retail] PASSED               [ 73%]
tests/test_use_cases.py::test_use_case[IN02-Banking] PASSED              [ 74%]
tests/test_use_cases.py::test_use_case[IN03-Healthcare] PASSED           [ 76%]
tests/test_use_cases.py::test_use_case[IN04-Insurance] PASSED            [ 77%]
tests/test_use_cases.py::test_use_case[IN05-Travel] PASSED               [ 79%]
tests/test_use_cases.py::test_use_case[IN06-Utilities] PASSED            [ 80%]
tests/test_use_cases.py::test_use_case[NW01-Records are not recordings] PASSED [ 82%]
tests/test_use_cases.py::test_use_case[NW02-Negated list] PASSED         [ 84%]
tests/test_use_cases.py::test_use_case[NW03-Long waits mean callback] PASSED [ 85%]
tests/test_use_cases.py::test_use_case[NW04-Bounced between departments] PASSED [ 87%]
tests/test_use_cases.py::test_use_case[NW05-Call me is not voice] PASSED [ 88%]
tests/test_use_cases.py::test_use_case[NW06-Text a reminder] PASSED      [ 90%]
tests/test_use_cases.py::test_use_case[NW07-Live agent assist] PASSED    [ 92%]
tests/test_use_cases.py::test_use_case[NW08-Negation stops at but] PASSED [ 93%]
tests/test_use_cases.py::test_use_case[NW09-Not in scope] PASSED         [ 95%]
tests/test_use_cases.py::test_use_case[NW10-Without] PASSED              [ 96%]
tests/test_use_cases.py::test_use_case[NW11-Not only is not a negation] PASSED [ 98%]
tests/test_use_cases.py::test_use_case[NW12-Negated compliance] PASSED   [100%]

======================= 63 passed in 104.60s (0:01:44) ========================
```
