"""tools.py - the tools the agent can call.

Tool 1: web_search (+ filter_resources)         -> finds real learning links (Tavily API)
Tool 2: study time calculator                    -> calculate_study_hours, fit_topics_to_time, distribute_topics
Tool 3: validate_schedule                        -> checks the plan and lists problems
Also here: ask_gemini, the one function that talks to the Gemini API.

Every function returns a plain dictionary or list. Errors are returned, not raised,
so the agent can decide what to do next.
"""

import os
import requests

TAVILY_URL = "https://api.tavily.com/search"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Errors where trying again would not help (wrong key, no quota, etc.)
NO_RETRY_ERRORS = ("no_key", "invalid_key", "quota", "bad_request", "rate_limit")


# ---------------------------------------------------------------
# Tool 1: Web search
# ---------------------------------------------------------------

def search_error(error_type, message):
    return {"ok": False, "results": [], "error_type": error_type, "error": message}


def web_search(query, api_key, simulate_failure=False, max_results=5):
    """Search the web with Tavily. Returns {"ok": True/False, "results": [...], ...}."""
    if simulate_failure:
        # This is a deliberate fake error used only by the "Test Failure Recovery" option.
        return search_error("simulated", "SIMULATED timeout (Test Failure Recovery is ON - not a real API error)")
    if not api_key:
        return search_error("no_key", "TAVILY_API_KEY is missing, so live web search is not possible")

    try:
        response = requests.post(
            TAVILY_URL,
            headers={"Authorization": "Bearer " + api_key},
            json={"query": query, "max_results": max_results},
            timeout=15,
        )
    except requests.exceptions.Timeout:
        return search_error("timeout", "The search request timed out")
    except requests.exceptions.RequestException as error:
        return search_error("network", "Network error during search (" + type(error).__name__ + ")")

    if response.status_code in (401, 403):
        return search_error("invalid_key", "Tavily rejected the API key")
    if response.status_code == 429:
        return search_error("rate_limit", "Tavily rate limit or quota reached")
    if response.status_code != 200:
        return search_error("http_error", "Tavily returned HTTP status " + str(response.status_code))

    try:
        data = response.json()
    except ValueError:
        return search_error("invalid", "Tavily returned a response that is not JSON")
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return search_error("invalid", "Tavily response has no 'results' list")

    results = []
    for item in data["results"]:
        if isinstance(item, dict) and item.get("url") and item.get("title"):
            description = str(item.get("content", "")).strip().replace("\n", " ")
            results.append({"title": str(item["title"]).strip(), "url": str(item["url"]).strip(),
                            "description": description[:200]})
    if not results:
        return search_error("empty", "The search returned no usable results")
    return {"ok": True, "results": results, "error_type": "", "error": ""}


def filter_resources(results, query):
    """Resource quality check: keep real http links whose text matches the query words."""
    words = [w for w in query.lower().split() if len(w) > 2]
    good = []
    seen_urls = set()
    for item in results:
        url = item.get("url", "")
        if not url.startswith("http") or url in seen_urls:
            continue
        text = (item.get("title", "") + " " + item.get("description", "")).lower()
        score = sum(1 for w in words if w in text)
        if score > 0:
            seen_urls.add(url)
            good.append(dict(item, score=score))
    good.sort(key=lambda r: r["score"], reverse=True)
    return good


# ---------------------------------------------------------------
# Tool 2: Study time calculator
# ---------------------------------------------------------------

def total_hours_of(topics):
    return round(sum(t["hours"] for t in topics), 2)


def calculate_study_hours(days, hours_per_day):
    """Total hours the user has available."""
    return {"days": days, "hours_per_day": hours_per_day, "total_hours": round(days * hours_per_day, 2)}


def drop_least_important(kept, dropped):
    """Remove the topic with the highest priority number (least important; last one if tied)."""
    worst = max(range(len(kept)), key=lambda i: (kept[i]["priority"], i))
    dropped.append(kept.pop(worst)["name"])


def fit_topics_to_time(topics, budget):
    """Make the topics fit into `budget` hours.

    1. If even a 40% time cut would not be enough, drop the least important topics.
    2. Then scale every topic's hours so the total matches the budget
       (this shrinks an overloaded plan, or stretches a plan that uses too little time).
    Returns (new_topics, names_of_dropped_topics).
    """
    kept = [dict(t) for t in topics]
    dropped = []
    while total_hours_of(kept) * 0.6 > budget + 0.01 and len(kept) > 1:
        drop_least_important(kept, dropped)

    total = total_hours_of(kept)
    if kept and (total > budget + 0.01 or total < 0.85 * budget):
        scale = budget / total
        for t in kept:
            t["hours"] = max(0.5, round(t["hours"] * scale * 2) / 2)
        while total_hours_of(kept) > budget + 0.01:  # rounding may add a little extra
            biggest = max(kept, key=lambda t: t["hours"])
            if biggest["hours"] <= 0.5:
                break
            biggest["hours"] -= 0.5

    while total_hours_of(kept) > budget + 0.01 and len(kept) > 1:  # safety: many topics at 0.5 hours
        drop_least_important(kept, dropped)
    if kept and total_hours_of(kept) > budget + 0.01:
        kept[0]["hours"] = round(budget, 2)  # only one topic left: shrink it
    return kept, dropped


def distribute_topics(topics, hours_per_day):
    """Put topics into days in order, never more than hours_per_day on one day.

    This function does NOT stop at the deadline. It creates as many days as needed,
    and the validator decides whether that is too many.
    """
    schedule = []
    day = {"day": 1, "items": [], "hours": 0.0}
    for topic in topics:
        left = topic["hours"]
        tasks = topic.get("tasks", [])
        done = 0.0
        next_task = 0
        while left > 0.001:
            space = round(hours_per_day - day["hours"], 2)
            if space <= 0.001:
                schedule.append(day)
                day = {"day": len(schedule) + 1, "items": [], "hours": 0.0}
                continue
            chunk = round(min(space, left), 2)
            # give each day its own share of the topic's tasks (no repeats)
            if left - chunk <= 0.001:
                last = len(tasks)
            else:
                last = max(next_task, round(len(tasks) * (done + chunk) / topic["hours"]))
            day_tasks = tasks[next_task:last] or ["Review and practice what you have learned so far"]
            next_task = last
            day["items"].append({"topic": topic["name"], "tasks": day_tasks, "hours": chunk,
                                 "kind": topic.get("kind", "learn")})
            day["hours"] = round(day["hours"] + chunk, 2)
            done += chunk
            left = round(left - chunk, 2)
    if day["items"]:
        schedule.append(day)
    return schedule


# ---------------------------------------------------------------
# Tool 3: Schedule validator
# ---------------------------------------------------------------

def validate_schedule(schedule, topics, days, hours_per_day):
    """Check the schedule. Returns {"valid": True/False, "issues": [list of problems]}."""
    issues = []
    if not schedule:
        return {"valid": False, "issues": ["The schedule is empty."]}

    if len(schedule) > days:
        issues.append("Plan needs %d days but the deadline is %d days." % (len(schedule), days))

    for day in schedule:
        if day["hours"] > hours_per_day + 0.01:
            issues.append("Day %d has %.1f hours but the daily limit is %.1f hours."
                          % (day["day"], day["hours"], hours_per_day))

    scheduled_hours = {}
    scheduled_order = []
    for day in schedule:
        for item in day["items"]:
            scheduled_hours[item["topic"]] = scheduled_hours.get(item["topic"], 0) + item["hours"]
            if item["topic"] not in scheduled_order:
                scheduled_order.append(item["topic"])

    for topic in topics:
        if topic["name"] not in scheduled_hours:
            issues.append("Topic '%s' is missing from the schedule." % topic["name"])
        elif abs(scheduled_hours[topic["name"]] - topic["hours"]) > 0.01:
            issues.append("Topic '%s' has %.1f hours scheduled but needs %.1f."
                          % (topic["name"], scheduled_hours[topic["name"]], topic["hours"]))

    expected_order = [t["name"] for t in topics if t["name"] in scheduled_hours]
    if expected_order != scheduled_order:
        issues.append("Topics are not in a logical order.")

    return {"valid": len(issues) == 0, "issues": issues}


# ---------------------------------------------------------------
# Gemini API (used by the agent for understanding and recommendations)
# ---------------------------------------------------------------

def gemini_error(error_type, message):
    return {"ok": False, "text": "", "error_type": error_type, "error": message}


def ask_gemini(prompt, api_key):
    """Send a prompt to Gemini and ask for a JSON answer. Returns {"ok": ..., "text": ...}."""
    if not api_key:
        return gemini_error("no_key", "GEMINI_API_KEY is missing")

    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    try:
        response = requests.post(
            GEMINI_URL.format(model=model),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
    except requests.exceptions.Timeout:
        return gemini_error("timeout", "The Gemini request timed out")
    except requests.exceptions.RequestException as error:
        return gemini_error("network", "Network error calling Gemini (" + type(error).__name__ + ")")

    if response.status_code == 429:
        return gemini_error("quota", "Gemini quota exceeded or rate limit reached")
    if response.status_code in (400, 401, 403, 404):
        return gemini_error("bad_request", "Gemini rejected the request (HTTP %d). Check GEMINI_API_KEY and GEMINI_MODEL."
                            % response.status_code)
    if response.status_code != 200:
        return gemini_error("http_error", "Gemini returned HTTP status " + str(response.status_code))

    try:
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError, ValueError):
        return gemini_error("invalid", "Gemini returned an unexpected response format")
    return {"ok": True, "text": text, "error_type": "", "error": ""}
