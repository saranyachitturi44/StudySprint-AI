# StudySprint AI - Design Report

**Problem.** Study timetables from a normal chatbot are generic: they ignore the deadline, can overload days, and contain no checked resources. StudySprint AI is a small agent that turns one high-level goal into a validated, day-by-day plan with real links.

**Design decisions.** One agent plus three plain Python tools, in four small files (`app.py`, `agent.py`, `tools.py`, `utils.py`). No classes, no agent framework, no database. Gemini and Tavily are called with `requests`, so there are few dependencies. The "thinking" is split: Gemini does language work (topics, difficulty, recommendations); Python does the maths and checking (hours, scheduling, validation), because those must be exact.

**Agent workflow.** Understand goal → show execution plan → web search → calculate hours → build schedule → validate → self-correct if needed → recommendations → report. Every step writes a line to a visible trace.

**Tools.** (1) *Web search* (Tavily) with a relevance filter that keeps only real URLs whose text matches the query. (2) *Study time calculator*: total hours, fitting topics to a budget, spreading topics over days without passing the daily limit. (3) *Schedule validator*: deadline, daily limit, missing topics, topic order.

**Autonomous decisions.** Weak search results → new query. Hard topic for a beginner → split in two. Plan too long → shrink all topics by up to 40%, and only if that is not enough drop the least important topics and report them. Plan too short → add practice time. About 15% of time is reserved for practice, revision and a mini-project.

**Failure recovery.** Search errors trigger up to three attempts with modified queries; errors where retrying is pointless (missing/invalid key, quota) stop retrying. The *Test Failure Recovery* checkbox forces the first search to fail with a clearly labelled SIMULATED error so the recovery can be demonstrated. If Gemini is unavailable, a simple fallback generator is used and all output is labelled *Fallback*. Nothing crashes: the agent continues with what it has and lists limitations.

**Limitations.** Time estimates are approximate. Relevance is keyword matching, not a judgement of resource quality. The fallback plan is generic. Live Gemini/Tavily behaviour depends on your keys, quota and model name (`GEMINI_MODEL`).

**With more time.** Let Gemini review validator feedback and re-plan instead of rule-based shrinking; score resources with the LLM; add progress tracking and a calendar (.ics) export; add real-API integration tests.
