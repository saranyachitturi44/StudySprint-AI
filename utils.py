"""utils.py - small helper functions used by the agent and the app."""

import json
import os

LEVELS = ["Beginner", "Intermediate", "Advanced"]


def load_keys():
    """Read the API keys from the .env file or from environment variables."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass  # python-dotenv not installed: use normal environment variables only
    return {
        "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
        "tavily": os.getenv("TAVILY_API_KEY", "").strip(),
    }


def validate_user_input(goal, days, hours_per_day, level):
    """Check the user's input. Returns (True, "") or (False, "error message")."""
    if not isinstance(goal, str) or len(goal.strip()) < 5:
        return False, "Please describe what you want to learn (at least 5 characters)."
    if len(goal) > 500:
        return False, "Your goal is too long. Please keep it under 500 characters."
    try:
        days = int(days)
        hours_per_day = float(hours_per_day)
    except (TypeError, ValueError):
        return False, "Days and daily hours must be numbers."
    if days < 1 or days > 365:
        return False, "Number of days must be between 1 and 365."
    if hours_per_day < 0.5 or hours_per_day > 16:
        return False, "Daily study hours must be between 0.5 and 16."
    if level not in LEVELS:
        return False, "Skill level must be Beginner, Intermediate or Advanced."
    return True, ""


def guess_subject(goal):
    """Guess a short subject (like 'Python') from the goal text. Used only for the fallback."""
    text = goal.strip()
    lower = text.lower()
    if "learn " in lower:
        start = lower.index("learn ") + len("learn ")
        rest = text[start:]
        for stop_word in [" from ", " in ", " within ", ",", ".", " for ", " to ", " and "]:
            position = rest.lower().find(stop_word)
            if position > 0:
                rest = rest[:position]
        if rest.strip():
            return rest.strip()
    return text[:40]


def extract_json(text):
    """Turn Gemini's reply into a Python dictionary. Returns None if it is not valid JSON."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except ValueError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except ValueError:
            return None
    return None


def add_log(trace, tag, message):
    """Add one line to the execution trace, e.g. [TOOL] Web search started."""
    trace.append("[" + tag + "] " + message)


def make_markdown_report(result):
    """Build the downloadable Markdown report from the agent result."""
    o = result["overview"]
    lines = ["# StudySprint AI - Study Plan", ""]
    lines += ["## Study Overview", ""]
    lines += ["- **Goal:** " + o["goal"], "- **Skill level:** " + o["level"]]
    lines += ["- **Total days:** " + str(o["days"]), "- **Daily study hours:** " + str(o["hours_per_day"])]
    lines += ["- **Total available hours:** " + str(o["total_hours"])]
    lines += ["- **Plan created by:** " + result["analysis_source"], ""]

    lines += ["## Study Schedule", "", "| Day | Topic | Tasks | Duration |", "|---|---|---|---|"]
    for row in result["schedule_rows"]:
        lines.append("| %s | %s | %s | %s |" % (row["Day"], row["Topic"], row["Tasks"], row["Duration"]))
    lines += ["", "Take a 5-10 minute break after every hour of study.", ""]

    lines += ["## Learning Resources", ""]
    if result["resources"]:
        for r in result["resources"]:
            lines.append("- [%s](%s) (%s) - %s" % (r["title"], r["url"], r["topic"], r["description"]))
    else:
        lines.append("No resources were found by web search in this run.")
    lines.append("")

    lines += ["## Agent Execution Trace", "", "```"] + result["trace"] + ["```", ""]

    rec = result["recommendations"]
    lines += ["## Final Recommendation", "", "(Written by: " + result["recommendations_source"] + ")", ""]
    sections = [("Topics to prioritize", "prioritize"), ("Topics needing extra practice", "extra_practice"),
                ("Revision recommendations", "revision"), ("Mini-project ideas", "mini_projects"),
                ("Personalized tips", "tips")]
    for title, key in sections:
        lines.append("**" + title + "**")
        lines += ["- " + item for item in rec[key]]
        lines.append("")
    lines += ["**Realistic limitations**"] + ["- " + item for item in result["limitations"]]
    lines += ["", "> " + rec["motivation"], ""]
    return "\n".join(lines)


def make_json_report(result):
    """Return the whole result as a JSON string."""
    return json.dumps(result, indent=2)
