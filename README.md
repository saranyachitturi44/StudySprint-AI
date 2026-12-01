# 📚 StudySprint AI - Your Autonomous AI Study Coach

*Your goal. Your plan. Your progress.*

## Project overview
StudySprint AI is a small **agentic AI** app. You type a learning goal (for example *"Learn Python from basics to intermediate in 15 days, 2 hours daily, beginner"*). The agent understands the goal, plans its own steps, searches the web for real learning resources, calculates your study time, builds a day-by-day schedule, **validates** it, **fixes** it if it breaks your limits, and gives you a final report you can download.

## Problem statement
A normal chatbot gives a generic timetable. It does not check your deadline, can put too many hours on one day, and often invents links. StudySprint AI uses tools and checks its own work.

## Features
- Goal understanding and topic breakdown (Gemini)
- Visible execution plan and execution trace
- Real web search for resources (Tavily) with a relevance check
- Study time calculator, difficulty-aware scheduling, practice/revision time (about 15%)
- Schedule validator (deadline, daily limit, missing topics, order)
- Self-correction (shrink topics, drop least important ones and report them)
- **Test Failure Recovery** option: a clearly labelled *simulated* search failure, then retry
- Graceful handling of: missing keys, timeouts, empty/invalid responses, Gemini quota errors
- Output clearly labelled **Fallback** whenever Gemini was not used
- Download the plan as Markdown or JSON

## Technologies
Python 3.10+, Streamlit (UI), `requests` (calls to Gemini and Tavily REST APIs), `python-dotenv` (reads `.env`), pytest (tests).

## Project files
| File | Purpose |
|---|---|
| `app.py` | Streamlit user interface (form, progress bar, result sections, downloads) |
| `agent.py` | The agent: workflow, decisions, retries, self-correction |
| `tools.py` | The tools: web search, time calculator, schedule validator, plus the Gemini call |
| `utils.py` | Helpers: read API keys, validate input, logging, build the report |
| `tests/test_agent.py` | 8 pytest tests using fake data (no keys or internet needed) |
| `docs/architecture.md` | Mermaid architecture diagram and failure-handling table |
| `docs/sample_runs.md` | 3 sample run transcripts |
| `docs/design_report.md` | One-page design report |
| `.env.example` | Template for your API keys |
| `.gitignore` | Keeps `.env` and other private files out of GitHub |
| `requirements.txt` | Python packages to install |

## Installation (Windows, PowerShell)
Open PowerShell in the project folder (`StudySprint_AI`) and run these one by one:

```powershell
# 1. Create a virtual environment (a private folder for this project's packages)
python -m venv venv

# 2. Activate it (you should see (venv) at the start of the line)
.\venv\Scripts\Activate.ps1
```
If PowerShell says scripts are disabled, run this once and activate again:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
```powershell
# 3. Install the packages
pip install -r requirements.txt

# 4. Create your .env file from the template
copy .env.example .env

# 5. Open .env and paste your keys after the = signs
notepad .env
```

## API key configuration
1. **Gemini key** (free): https://aistudio.google.com/apikey → put it in `GEMINI_API_KEY=`
2. **Tavily key** (free tier): https://app.tavily.com → put it in `TAVILY_API_KEY=`
3. If the default model is not available for your key, change `GEMINI_MODEL=` in `.env` to a model shown in Google AI Studio.

Keys live only in `.env`, which is listed in `.gitignore`. The app never prints them. **Never upload `.env` to GitHub.** The app still works without keys: it uses the fallback generator and tells you so.

## How to run
```powershell
streamlit run app.py
```
Your browser opens at http://localhost:8501. Fill in the form and click **Generate Study Plan**. Tick **Test Failure Recovery** to see the failure-recovery demo.

## How to test
```powershell
python -m pytest -v
```
The tests use synthetic data and fake tools, so no keys or internet are needed.

## Example usage
- Goal: *I want to learn Python from basics to intermediate in 15 days.* | Days: 15 | Hours: 2 | Level: Beginner
- Overloaded example: same goal with **3 days**. The agent drops the lowest-priority topics and lists them under "Realistic limitations".

## Testing status (honest note)
In the environment where this code was written there was no internet and no Streamlit/pytest installation. So:
- The 8 test functions were run with a small stand-in runner and all passed (offline, with fake Gemini/Tavily). **Please run `python -m pytest -v` yourself on your PC.**
- `app.py` was smoke-tested against a stub of the Streamlit API, but **never opened in a real browser**.
- The Gemini and Tavily requests were **never sent to the real services**. They follow the public REST formats, but check them with your own keys. If you see an error, it will appear in the execution trace.

## Limitations
- Topic hours are estimates; adjust to your own pace.
- Resource "quality" is only a keyword relevance check.
- The fallback plan (no Gemini) is generic.
- Free API tiers have limits (quota errors are handled and reported).
