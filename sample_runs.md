# Sample Runs

> **How these were produced (please read):** these are ACTUAL execution logs from running `agent.py`, but in a sandbox with no internet. Gemini and Tavily were replaced by stand-in (mock) functions that return synthetic answers (see `tests/test_agent.py`). The agent logic, tools, validator, self-correction and failure recovery are the real code; the topic list and search results are synthetic. They are **not** live API runs. For your submission, run the app with your real keys and paste your own logs here.

## Run 1 - Normal execution

15 days x 2 hours, Beginner. The first schedule needed 17 days, so the validator caught it and the agent shortened the topic times (self-correction).

**Execution trace**

```
[AGENT] Understanding the user's goal
[AGENT] Goal analysed by: Gemini. Found 6 topics for subject 'Python'
[PLANNER] Created 8 execution steps
[TOOL] Web search (attempt 1): Python tutorial for beginner
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Python Basics Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Control Flow Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Functions Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search finished: 3 resources collected
[TOOL] Study hours calculated: 30.0 hours (15 days x 2.0 hours)
[AGENT] 'Data Structures' is hard for a beginner - split into 2 smaller parts
[AGENT] 'Object-Oriented Programming' is hard for a beginner - split into 2 smaller parts
[AGENT] Reserving 4.5 hours for practice and revision; 25.5 hours for learning
[VALIDATOR] Plan needs 17 days but the deadline is 15 days.
[AGENT] Adjusting topic distribution (attempt 1)
[AGENT] Shortened the time estimate of each topic to fit the deadline
[VALIDATOR] Revised plan passed
[AGENT] Final report generated
```

**Resulting schedule**

| Day | Topic | Tasks | Duration |
|---|---|---|---|
| 1 | Python Basics | Install Python; Syntax and print | 2.0 hours |
| 2 | Python Basics + Control Flow | Variables and data types; Review and practice what you have learned so far | 2.0 hours |
| 3 | Control Flow | if/else; for and while loops | 2.0 hours |
| 4 | Control Flow + Functions | Practice problems; Define functions | 2.0 hours |
| 5 | Functions | Arguments and return; Practice | 2.0 hours |
| 6 | Functions + Data Structures (Part 1) | Review and practice what you have learned so far; Lists and tuples | 2.0 hours |
| 7 | Data Structures (Part 1) + Data Structures (Part 2) | Dictionaries and sets; Comprehensions | 2.0 hours |
| 8 | Data Structures (Part 2) + File Handling and Errors | Practice; Review and practice what you have learned so far | 2.0 hours |
| 9 | File Handling and Errors | Read/write files | 2.0 hours |
| 10 | File Handling and Errors + Object-Oriented Programming (Part 1) | try/except; Review and practice what you have learned so far | 2.0 hours |
| 11 | Object-Oriented Programming (Part 1) + Object-Oriented Programming (Part 2) | Classes and objects; Review and practice what you have learned so far | 2.0 hours |
| 12 | Object-Oriented Programming (Part 2) | Inheritance; Practice | 2.0 hours |
| 13 | Practice, Revision & Mini-project | Redo the hardest exercises | 2.0 hours |
| 14 | Practice, Revision & Mini-project | Review your notes; Build a small mini-project | 2.0 hours |
| 15 | Practice, Revision & Mini-project | Review and practice what you have learned so far | 0.5 hours |

## Run 2 - Web search failure, then recovery

Same input as Run 1, with **Test Failure Recovery** switched ON. The first search fails on purpose (a SIMULATED error, not a real API failure), and the agent retries with a modified query.

**Execution trace**

```
[AGENT] Understanding the user's goal
[AGENT] Goal analysed by: Gemini. Found 6 topics for subject 'Python'
[PLANNER] Created 8 execution steps
[TEST] Test Failure Recovery is ON: the first web search will fail on purpose (simulated)
[TOOL] Web search (attempt 1): Python tutorial for beginner
[ERROR] Search failed: SIMULATED timeout (Test Failure Recovery is ON - not a real API error)
[RECOVERY] Retrying with a modified query
[TOOL] Web search (attempt 2): Python tutorial for beginner beginner guide
[TOOL] Found 3 relevant learning resources
[RECOVERY] Recovery successful for query: Python tutorial for beginner
[TOOL] Web search (attempt 1): Python Basics Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Control Flow Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Functions Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search finished: 3 resources collected
[TOOL] Study hours calculated: 30.0 hours (15 days x 2.0 hours)
[AGENT] 'Data Structures' is hard for a beginner - split into 2 smaller parts
[AGENT] 'Object-Oriented Programming' is hard for a beginner - split into 2 smaller parts
[AGENT] Reserving 4.5 hours for practice and revision; 25.5 hours for learning
[VALIDATOR] Plan needs 17 days but the deadline is 15 days.
[AGENT] Adjusting topic distribution (attempt 1)
[AGENT] Shortened the time estimate of each topic to fit the deadline
[VALIDATOR] Revised plan passed
[AGENT] Final report generated
```

**Resulting schedule**

| Day | Topic | Tasks | Duration |
|---|---|---|---|
| 1 | Python Basics | Install Python; Syntax and print | 2.0 hours |
| 2 | Python Basics + Control Flow | Variables and data types; Review and practice what you have learned so far | 2.0 hours |
| 3 | Control Flow | if/else; for and while loops | 2.0 hours |
| 4 | Control Flow + Functions | Practice problems; Define functions | 2.0 hours |
| 5 | Functions | Arguments and return; Practice | 2.0 hours |
| 6 | Functions + Data Structures (Part 1) | Review and practice what you have learned so far; Lists and tuples | 2.0 hours |
| 7 | Data Structures (Part 1) + Data Structures (Part 2) | Dictionaries and sets; Comprehensions | 2.0 hours |
| 8 | Data Structures (Part 2) + File Handling and Errors | Practice; Review and practice what you have learned so far | 2.0 hours |
| 9 | File Handling and Errors | Read/write files | 2.0 hours |
| 10 | File Handling and Errors + Object-Oriented Programming (Part 1) | try/except; Review and practice what you have learned so far | 2.0 hours |
| 11 | Object-Oriented Programming (Part 1) + Object-Oriented Programming (Part 2) | Classes and objects; Review and practice what you have learned so far | 2.0 hours |
| 12 | Object-Oriented Programming (Part 2) | Inheritance; Practice | 2.0 hours |
| 13 | Practice, Revision & Mini-project | Redo the hardest exercises | 2.0 hours |
| 14 | Practice, Revision & Mini-project | Review your notes; Build a small mini-project | 2.0 hours |
| 15 | Practice, Revision & Mini-project | Review and practice what you have learned so far | 0.5 hours |

## Run 3 - Unrealistic / overloaded schedule

Python basics to intermediate in only 3 days x 2 hours = 6 hours. The agent drops the lowest-priority topics and says what was not covered.

**Execution trace**

```
[AGENT] Understanding the user's goal
[AGENT] Goal analysed by: Gemini. Found 6 topics for subject 'Python'
[PLANNER] Created 8 execution steps
[TOOL] Web search (attempt 1): Python tutorial for beginner
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Python Basics Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Control Flow Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search (attempt 1): Functions Python tutorial
[TOOL] Found 3 relevant learning resources
[TOOL] Web search finished: 3 resources collected
[TOOL] Study hours calculated: 6.0 hours (3 days x 2.0 hours)
[AGENT] 'Data Structures' is hard for a beginner - split into 2 smaller parts
[AGENT] 'Object-Oriented Programming' is hard for a beginner - split into 2 smaller parts
[AGENT] Reserving 1.0 hours for practice and revision; 5.0 hours for learning
[VALIDATOR] Plan needs 15 days but the deadline is 3 days.
[AGENT] Adjusting topic distribution (attempt 1)
[AGENT] Deadline too short - dropped low-priority topic: Object-Oriented Programming (Part 2)
[AGENT] Deadline too short - dropped low-priority topic: Object-Oriented Programming (Part 1)
[AGENT] Deadline too short - dropped low-priority topic: File Handling and Errors
[AGENT] Deadline too short - dropped low-priority topic: Data Structures (Part 2)
[AGENT] Deadline too short - dropped low-priority topic: Data Structures (Part 1)
[AGENT] Deadline too short - dropped low-priority topic: Functions
[VALIDATOR] Revised plan passed
[AGENT] Final report generated
```

**Not covered (reported to the user):** Object-Oriented Programming (Part 2), Object-Oriented Programming (Part 1), File Handling and Errors, Data Structures (Part 2), Data Structures (Part 1), Functions

**Resulting schedule**

| Day | Topic | Tasks | Duration |
|---|---|---|---|
| 1 | Python Basics | Install Python; Syntax and print | 2.0 hours |
| 2 | Python Basics + Control Flow | Variables and data types; if/else; for and while loops | 2.0 hours |
| 3 | Control Flow + Practice, Revision & Mini-project | Practice problems; Redo the hardest exercises; Review your notes; Build a small mini-project | 2.0 hours |
