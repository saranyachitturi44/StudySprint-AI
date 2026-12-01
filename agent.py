"""agent.py - the StudySprint AI agent (one agent + tools).

Workflow:
  understand goal -> make plan -> search resources -> calculate hours ->
  build schedule -> validate -> self-correct -> final recommendations
"""
import time

from tools import (web_search, ask_gemini, filter_resources, calculate_study_hours,
                   fit_topics_to_time, distribute_topics, validate_schedule,
                   total_hours_of, NO_RETRY_ERRORS)
from utils import load_keys, validate_user_input, guess_subject, extract_json, add_log

DEFAULT_PLAN = [
    "Analyze the learning goal.",
    "Divide the goal into logical topics.",
    "Search for useful learning resources.",
    "Estimate the time required for each topic.",
    "Distribute topics across the available days.",
    "Validate the schedule.",
    "Adjust the schedule if constraints are violated.",
    "Generate the final study roadmap.",
]


# ---------------------------------------------------------------
# Small helpers for topics
# ---------------------------------------------------------------

def clean_topics(raw_topics):
    """Check the topics that came from Gemini and fix small problems. Bad topics are skipped."""
    topics = []
    seen = set()
    if not isinstance(raw_topics, list):
        return topics
    for item in raw_topics:
        try:
            name = str(item["name"]).strip()
            hours = float(item["hours"])
            difficulty = int(item.get("difficulty", 3))
            priority = int(item.get("priority", 2))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if not name or hours <= 0 or name in seen:
            continue
        tasks = item.get("tasks", [])
        if not isinstance(tasks, list) or not tasks:
            tasks = ["Study " + name, "Practice " + name]
        seen.add(name)
        topics.append({
            "name": name,
            "hours": max(0.5, round(hours * 2) / 2),
            "difficulty": min(5, max(1, difficulty)),
            "priority": min(3, max(1, priority)),
            "tasks": [str(t) for t in tasks][:4],
            "kind": "learn",
        })
    return topics


def make_fallback_topics(subject, level, preferences):
    """Simple topics used ONLY when Gemini is not available."""
    names = []
    if level == "Beginner":
        names.append("Getting started with " + subject)
    names.append("Core concepts of " + subject)
    names += [p.strip() for p in preferences.split(",") if p.strip()][:4]
    names += ["Hands-on practice with " + subject, "Mini-project with " + subject]

    topics = []
    for i, name in enumerate(names):
        difficulty = 1 + round(4 * i / max(1, len(names) - 1))
        topics.append({
            "name": name, "hours": 3.0, "difficulty": difficulty,
            "priority": 1 if i < 2 else 2, "kind": "learn",
            "tasks": ["Read or watch an introduction to " + name, "Take short notes",
                      "Do 3-5 practice exercises"],
        })
    return topics


def split_hard_topics(topics, level, trace):
    """Difficulty-aware planning: a hard, long topic is split in two parts for beginners."""
    if level != "Beginner":
        return topics
    result = []
    for t in topics:
        if t["difficulty"] >= 4 and t["hours"] >= 3:
            first_hours = round(t["hours"]) / 2
            middle = len(t["tasks"]) // 2
            part1 = dict(t, name=t["name"] + " (Part 1)", hours=first_hours,
                         difficulty=t["difficulty"] - 1, tasks=t["tasks"][:middle] or t["tasks"])
            part2 = dict(t, name=t["name"] + " (Part 2)", hours=round(t["hours"] - first_hours, 2),
                         difficulty=t["difficulty"] - 1, tasks=t["tasks"][middle:] or t["tasks"])
            result += [part1, part2]
            add_log(trace, "AGENT", "'%s' is hard for a beginner - split into 2 smaller parts" % t["name"])
        else:
            result.append(t)
    return result


def reserve_hours(total_hours):
    """About 15% of the time is kept for practice and revision (rounded to 0.5 hours)."""
    if total_hours < 4:
        return 0.0
    return round(total_hours * 0.15 * 2) / 2


def make_revision_topic(hours):
    return {"name": "Practice, Revision & Mini-project", "hours": hours, "difficulty": 2,
            "priority": 1, "kind": "revision",
            "tasks": ["Redo the hardest exercises", "Review your notes", "Build a small mini-project"]}


# ---------------------------------------------------------------
# Gemini helper with one retry
# ---------------------------------------------------------------

def call_gemini_json(prompt, api_key, trace):
    """Ask Gemini for JSON. Returns (dictionary, "") or (None, error message)."""
    reply = {"error": "unknown error", "error_type": ""}
    for attempt in (1, 2):
        reply = ask_gemini(prompt, api_key)
        if reply["ok"]:
            data = extract_json(reply["text"])
            if isinstance(data, dict):
                return data, ""
            reply = {"error": "Gemini returned text that is not valid JSON", "error_type": "invalid"}
        add_log(trace, "ERROR", "Gemini request failed (attempt %d): %s" % (attempt, reply["error"]))
        if reply["error_type"] in NO_RETRY_ERRORS:
            break
        if attempt == 1:
            add_log(trace, "RECOVERY", "Retrying the Gemini request once")
    return None, reply["error"]

# ---------------------------------------------------------------
# Step 1: understand the goal
# ---------------------------------------------------------------

def understand_goal(goal, days, hours_per_day, level, preferences, total_hours, gemini_key, trace):
    prompt = (
        "You are a study coach. Reply with JSON only.\n"
        "Learning goal: %s\nDays available: %d\nStudy hours per day: %s\nTotal hours: %s\n"
        "Skill level: %s\nPreferred topics: %s\n\n"
        "Return a JSON object with these keys:\n"
        '"objective": one sentence describing the main learning objective,\n'
        '"subject": a short subject name for web search, for example "Python",\n'
        '"topics": a list of 5 to 10 topics in the best learning order. Each topic has "name", '
        '"hours" (number), "difficulty" (1 easy to 5 hard), "priority" (1 essential, 2 important, '
        '3 optional) and "tasks" (2 to 4 short study tasks that include practice),\n'
        '"execution_plan": a list of 8 short steps you will follow.\n'
        % (goal, days, hours_per_day, total_hours, level, preferences or "none")
    )
    data, error = call_gemini_json(prompt, gemini_key, trace)
    if data is not None:
        topics = clean_topics(data.get("topics"))
        if len(topics) >= 2:
            plan = data.get("execution_plan")
            if not (isinstance(plan, list) and 3 <= len(plan) <= 12):
                plan = DEFAULT_PLAN
            return {"objective": str(data.get("objective") or goal), "topics": topics,
                    "subject": str(data.get("subject") or guess_subject(goal)),
                    "execution_plan": [str(step) for step in plan], "source": "Gemini"}
        error = "Gemini gave fewer than 2 usable topics"
        add_log(trace, "ERROR", error)

    add_log(trace, "AGENT", "Gemini unavailable (%s) - using the simple FALLBACK topic generator" % error)
    subject = guess_subject(goal)
    return {"objective": goal, "subject": subject, "execution_plan": DEFAULT_PLAN,
            "topics": make_fallback_topics(subject, level, preferences),
            "source": "Fallback (Gemini was NOT used)"}


# ---------------------------------------------------------------
# Step 3: search with retry (self-correction for the search tool)
# ---------------------------------------------------------------

def search_with_retry(query, api_key, trace, simulate_failure=False):
    """Search; if it fails or gives weak results, retry with a modified query (max 3 tries).

    Returns {"resources": [...], "error_type": "...", "recovery": "text or empty"}.
    """
    queries = [query, query + " beginner guide", "best free resources " + query]
    best = []
    failures = []
    last_error_type = ""
    for attempt, q in enumerate(queries, start=1):
        add_log(trace, "TOOL", "Web search (attempt %d): %s" % (attempt, q))
        reply = web_search(q, api_key, simulate_failure=(simulate_failure and attempt == 1))
        if not reply["ok"]:
            last_error_type = reply["error_type"]
            failures.append(reply["error"])
            add_log(trace, "ERROR", "Search failed: " + reply["error"])
            if reply["error_type"] in NO_RETRY_ERRORS:
                add_log(trace, "AGENT", "Retrying would not help for this error - skipping search")
                break
            if attempt < len(queries):
                add_log(trace, "RECOVERY", "Retrying with a modified query")
            continue

        good = filter_resources(reply["results"], query)
        if len(good) > len(best):
            best = good
        if len(good) >= 2:
            add_log(trace, "TOOL", "Found %d relevant learning resources" % len(good))
            break
        add_log(trace, "AGENT", "Only %d relevant result(s) - trying a different query" % len(good))

    recovery = ""
    if failures and best:
        recovery = "Search for '%s' failed (%s) but recovered with a modified query." % (query, failures[0])
        add_log(trace, "RECOVERY", "Recovery successful for query: " + query)
    return {"resources": best[:4], "error_type": last_error_type, "recovery": recovery}


def search_resources(subject, level, topics, tavily_key, simulate_failure, trace, progress):
    """Run the web searches for the overall goal and the most important topics."""
    important = sorted(range(len(topics)), key=lambda i: (topics[i]["priority"], i))[:3]
    jobs = [("Overall", "%s tutorial for %s" % (subject, level.lower()))]
    jobs += [(topics[i]["name"], topics[i]["name"] + " " + subject + " tutorial") for i in sorted(important)]

    resources = []
    recoveries = []
    seen_urls = set()
    search_stopped = False
    for number, (topic_name, query) in enumerate(jobs):
        progress(25 + int(35 * number / len(jobs)), "Searching the web: " + query)
        if search_stopped:
            add_log(trace, "AGENT", "Skipping search for '%s' (search is not available)" % topic_name)
            continue
        outcome = search_with_retry(query, tavily_key, trace, simulate_failure=(simulate_failure and number == 0))
        if outcome["recovery"]:
            recoveries.append(outcome["recovery"])
        if outcome["error_type"] in NO_RETRY_ERRORS:
            search_stopped = True
        for item in outcome["resources"]:
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                resources.append({"title": item["title"], "url": item["url"],
                                  "description": item["description"], "topic": topic_name})
    return resources, recoveries, search_stopped


# ---------------------------------------------------------------
# Step 6: final recommendations
# ---------------------------------------------------------------

def make_fallback_recommendations(topics, subject, dropped):
    learn = [t for t in topics if t.get("kind") != "revision"]
    top = [t["name"] for t in learn if t["priority"] == 1][:4] or [t["name"] for t in learn[:3]]
    hardest = [t["name"] for t in sorted(learn, key=lambda t: -t["difficulty"])[:3]]
    return {
        "prioritize": top,
        "extra_practice": hardest,
        "revision": ["Re-read your notes 1 day and 3 days after learning each topic.",
                     "Redo the exercises you got wrong in the final revision session."],
        "mini_projects": ["Build a small %s project that uses the main topics you learned." % subject],
        "tips": ["Study in focused blocks and take a 5-10 minute break every hour.",
                 "Practice by writing things yourself instead of only reading.",
                 "Study at the same time every day to build a habit."],
        "motivation": "Small steps every day add up. Start with day 1 today - you can do this!",
    }


def make_recommendations(goal, level, topics, subject, dropped, gemini_key, trace):
    summary = "\n".join("- %s (difficulty %d, %s hours)" % (t["name"], t["difficulty"], t["hours"]) for t in topics)
    prompt = (
        "You are a study coach. Reply with JSON only.\nGoal: %s\nSkill level: %s\nPlanned topics:\n%s\n"
        "Topics that did not fit the deadline: %s\n\n"
        'Return JSON with these keys, each a list of short strings except "motivation": '
        '"prioritize", "extra_practice", "revision", "mini_projects", "tips", and "motivation" '
        "(one short motivational sentence)."
        % (goal, level, summary, ", ".join(dropped) or "none")
    )
    data, error = call_gemini_json(prompt, gemini_key, trace)
    keys = ["prioritize", "extra_practice", "revision", "mini_projects", "tips"]
    if data is not None and all(isinstance(data.get(k), list) and data.get(k) for k in keys) \
            and isinstance(data.get("motivation"), str):
        result = {k: [str(x) for x in data[k]] for k in keys}
        result["motivation"] = data["motivation"]
        return result, "Gemini"
    add_log(trace, "AGENT", "Using FALLBACK recommendations (Gemini recommendations unavailable)")
    return make_fallback_recommendations(topics, subject, dropped), "Fallback (Gemini was NOT used)"


# ---------------------------------------------------------------
# The main function
# ---------------------------------------------------------------

def run_study_agent(goal, days, hours_per_day, level, preferences="", simulate_failure=False,
                    on_progress=None, gemini_key=None, tavily_key=None):
    """Run the whole agent. Returns a dictionary with everything the UI needs.

    gemini_key / tavily_key: leave as None to read them from .env. Tests pass "" or fake values.
    """
    trace = []

    def progress(percent, message, plan=None):
        if on_progress:
            on_progress(percent, message, plan)

    ok, error = validate_user_input(goal, days, hours_per_day, level)
    if not ok:
        add_log(trace, "AGENT", "Input rejected: " + error)
        return {"ok": False, "error": error, "trace": trace}

    days = int(days)
    hours_per_day = float(hours_per_day)
    goal = goal.strip()
    preferences = (preferences or "").strip()
    keys = load_keys()
    if gemini_key is None:
        gemini_key = keys["gemini"]
    if tavily_key is None:
        tavily_key = keys["tavily"]

    # Step 1: understand the goal
    progress(5, "Understanding your goal...")
    add_log(trace, "AGENT", "Understanding the user's goal")
    hours_info = calculate_study_hours(days, hours_per_day)
    total_hours = hours_info["total_hours"]
    analysis = understand_goal(goal, days, hours_per_day, level, preferences, total_hours, gemini_key, trace)
    topics = analysis["topics"]
    add_log(trace, "AGENT", "Goal analysed by: %s. Found %d topics for subject '%s'"
            % (analysis["source"], len(topics), analysis["subject"]))

    # Step 2: show the plan
    plan = analysis["execution_plan"]
    add_log(trace, "PLANNER", "Created %d execution steps" % len(plan))
    progress(20, "Execution plan ready", plan)

    # Step 3: tools - web search
    if simulate_failure:
        add_log(trace, "TEST", "Test Failure Recovery is ON: the first web search will fail on purpose (simulated)")
    resources, recoveries, search_stopped = search_resources(
        analysis["subject"], level, topics, tavily_key, simulate_failure, trace, progress)
    add_log(trace, "TOOL", "Web search finished: %d resources collected" % len(resources))

    # Step 4: tools - calculator
    progress(65, "Calculating study hours...")
    add_log(trace, "TOOL", "Study hours calculated: %s hours (%d days x %s hours)"
            % (total_hours, days, hours_per_day))
    topics = split_hard_topics(topics, level, trace)
    reserve = reserve_hours(total_hours)
    revision_topic = make_revision_topic(reserve) if reserve > 0 else None
    budget = round(total_hours - reserve, 2)
    add_log(trace, "AGENT", "Reserving %s hours for practice and revision; %s hours for learning" % (reserve, budget))

    learn_hours = total_hours_of(topics)
    dropped = []
    if learn_hours < 0.85 * budget:
        add_log(trace, "AGENT", "Topic estimates use only %s of %s hours - adding extra practice time" % (learn_hours, budget))
        topics, _ = fit_topics_to_time(topics, budget)

    # Step 5: schedule -> validate -> correct (up to 3 attempts)
    progress(75, "Building and validating the schedule...")
    schedule = []
    check = {"valid": False, "issues": []}
    for attempt in (1, 2, 3):
        all_topics = topics + ([revision_topic] if revision_topic else [])
        schedule = distribute_topics(all_topics, hours_per_day)
        check = validate_schedule(schedule, all_topics, days, hours_per_day)
        if check["valid"]:
            add_log(trace, "VALIDATOR", "Plan passed" if attempt == 1 else "Revised plan passed")
            break
        for issue in check["issues"]:
            add_log(trace, "VALIDATOR", issue)
        if attempt == 3:
            break
        add_log(trace, "AGENT", "Adjusting topic distribution (attempt %d)" % attempt)
        shrink = budget if attempt == 1 else round(budget * 0.9, 2)
        topics, newly_dropped = fit_topics_to_time(topics, shrink)
        dropped += newly_dropped
        for name in newly_dropped:
            add_log(trace, "AGENT", "Deadline too short - dropped low-priority topic: " + name)
        if not newly_dropped:
            add_log(trace, "AGENT", "Shortened the time estimate of each topic to fit the deadline")

    warnings = []
    if not check["valid"]:
        warnings.append("The schedule could not be fully validated: " + "; ".join(check["issues"]))
        add_log(trace, "AGENT", "Could not fix all problems - continuing with the best available plan")

    # Step 6: recommendations
    progress(88, "Writing your recommendations...")
    final_topics = topics + ([revision_topic] if revision_topic else [])
    recommendations, rec_source = make_recommendations(goal, level, final_topics, analysis["subject"],
                                                       dropped, gemini_key, trace)

    limitations = ["Time estimates per topic are approximate - adjust them to your own pace."]
    if dropped:
        limitations.append("Not covered because the deadline is too short: " + ", ".join(dropped))
    if search_stopped:
        limitations.append("Live web search was not available, so there are no resource links in this plan.")
    elif not resources:
        limitations.append("Web search found no relevant resources.")
    else:
        limitations.append("Resources come from a web search and were checked only for keyword relevance, not for quality.")
    if analysis["source"] != "Gemini" or rec_source != "Gemini":
        limitations.append("Part of this plan was made by the simple fallback generator, not by Gemini.")
    limitations += warnings

    rows = []
    for day in schedule:
        rows.append({
            "Day": day["day"],
            "Topic": " + ".join(item["topic"] for item in day["items"]),
            "Tasks": "; ".join(task for item in day["items"] for task in item["tasks"]),
            "Duration": "%s hours" % day["hours"],
        })

    add_log(trace, "AGENT", "Final report generated")
    progress(100, "Done!")
    return {
        "ok": True,
        "overview": {"goal": goal, "level": level, "days": days, "hours_per_day": hours_per_day,
                     "total_hours": total_hours, "objective": analysis["objective"]},
        "analysis_source": analysis["source"],
        "recommendations_source": rec_source,
        "schedule": schedule,
        "schedule_rows": rows,
        "resources": resources,
        "recovery": recoveries,
        "validation": check,
        "dropped_topics": dropped,
        "recommendations": recommendations,
        "limitations": limitations,
        "trace": trace,
    }
