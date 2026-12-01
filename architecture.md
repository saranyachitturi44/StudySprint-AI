# StudySprint AI - Architecture

StudySprint AI is **one agent with three tools**. The agent decides what to do next based on what the tools return.

```mermaid
flowchart LR
    U[User Input<br/>goal, days, hours, level] --> V{Input valid?}
    V -- no --> E[Show error message]
    V -- yes --> G[Goal Analyzer<br/>Gemini or fallback]
    G --> P[Planner<br/>visible execution plan]
    P --> T[Tool Execution]
    T --> VAL[Schedule Validator]
    VAL -- issues found --> SC[Self-Correction<br/>shrink / drop topics, retry]
    SC --> T2[Rebuild schedule]
    T2 --> VAL
    VAL -- passed --> R[Final Report<br/>schedule, resources, trace,<br/>recommendations, download]

    subgraph Tools
        WS[Tool 1: Web Search<br/>Tavily API + retry]
        CA[Tool 2: Study Time Calculator<br/>hours, fit, distribute]
        SV[Tool 3: Schedule Validator]
    end

    T --- WS
    T --- CA
    VAL --- SV

    WS -. search fails .-> RC[Failure Recovery<br/>retry with modified query]
    RC -.-> WS
```

## How the pieces connect

| Step | Where (file / function) | What happens |
|---|---|---|
| Input check | `utils.validate_user_input` | Rejects empty or impossible input before anything runs |
| Goal Analyzer | `agent.understand_goal` | Gemini returns topics, hours, difficulty, priority. If Gemini fails, `make_fallback_topics` is used and labelled **Fallback** |
| Planner | `agent.run_study_agent` | Shows the execution plan (from Gemini, or a default 8-step plan) in the UI |
| Tool 1 | `tools.web_search`, `agent.search_with_retry` | Real Tavily search. Retries with a modified query (up to 3 tries) |
| Tool 2 | `tools.calculate_study_hours`, `fit_topics_to_time`, `distribute_topics` | Total hours, fitting topics to the budget, filling days without exceeding the daily limit |
| Tool 3 | `tools.validate_schedule` | Checks deadline, daily limit, missing topics, topic order |
| Self-correction | loop in `run_study_agent` | If validation fails: shrink topic times, drop the least important topics, validate again (max 3 attempts) |
| Final report | `agent.make_recommendations`, `utils.make_markdown_report` | Recommendations from Gemini (or fallback), Markdown/JSON download |

## Failure handling summary

| Failure | What the agent does |
|---|---|
| Search timeout / network error / empty or weak results | Log the error, retry with a modified query (max 3 tries) |
| Missing or invalid Tavily key, rate limit | Log it, do not retry (it would not help), continue without resources and say so |
| Gemini timeout / invalid JSON | Retry once |
| Gemini missing key / quota exceeded | Use the deterministic fallback and label the output **Fallback** |
| Plan too long for the deadline | Shrink topic times, then drop low-priority topics, and report what was not covered |
| Simulated failure (checkbox in UI) | First search fails on purpose, clearly marked `SIMULATED`, then recovery is shown |
