"""Tests for StudySprint AI. They use fake (synthetic) data: no API keys or internet needed."""

import json
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools
from agent import run_study_agent
from tools import (calculate_study_hours, distribute_topics, fit_topics_to_time,
                   validate_schedule, web_search)
from utils import validate_user_input


# ---------- fake versions of the external services ----------

def make_topics(count, hours_each):
    return [{"name": "Topic %d" % i, "hours": hours_each, "difficulty": 2, "priority": 1 + i % 3,
             "tasks": ["Learn", "Practice"]} for i in range(1, count + 1)]


def fake_gemini_factory(topics):
    """Returns a fake ask_gemini that answers like Gemini would."""
    def fake_gemini(prompt, api_key):
        if "execution_plan" in prompt:
            data = {"objective": "Learn Python", "subject": "Python", "topics": topics,
                    "execution_plan": ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8"]}
        else:
            data = {"prioritize": ["Topic 1"], "extra_practice": ["Topic 2"], "revision": ["Review notes"],
                    "mini_projects": ["Build a calculator"], "tips": ["Take breaks"], "motivation": "Keep going!"}
        return {"ok": True, "text": json.dumps(data), "error_type": "", "error": ""}
    return fake_gemini


def fake_search(query, api_key, simulate_failure=False, max_results=5):
    if simulate_failure:
        return web_search(query, api_key, simulate_failure=True)  # real simulated error
    results = [{"title": query + " guide %d" % i, "url": "https://example.com/%d" % i,
                "description": "A tutorial about " + query} for i in range(3)]
    return {"ok": True, "results": results, "error_type": "", "error": ""}


def broken_search(query, api_key, simulate_failure=False, max_results=5):
    return {"ok": False, "results": [], "error_type": "timeout", "error": "The search request timed out"}


def quota_gemini(prompt, api_key):
    return {"ok": False, "text": "", "error_type": "quota", "error": "Gemini quota exceeded"}


def run_agent(topics, days=5, hours=2, **kwargs):
    """Run the agent with fake Gemini and fake search."""
    with patch("agent.ask_gemini", fake_gemini_factory(topics)), patch("agent.web_search", fake_search):
        return run_study_agent("I want to learn Python from basics", days, hours, "Beginner",
                               gemini_key="fake", tavily_key="fake", **kwargs)


# ---------- the 8 required tests ----------

def test_1_valid_goal():
    ok, error = validate_user_input("I want to learn Python in 15 days", 15, 2, "Beginner")
    assert ok and error == ""
    result = run_agent(make_topics(5, 4), days=15, hours=2)
    assert result["ok"]
    assert result["analysis_source"] == "Gemini"
    assert len(result["schedule"]) <= 15
    assert result["validation"]["valid"]
    assert len(result["resources"]) > 0


def test_2_invalid_or_empty_input():
    assert validate_user_input("", 5, 2, "Beginner")[0] is False
    assert validate_user_input("learn python", 0, 2, "Beginner")[0] is False
    assert validate_user_input("learn python", 5, 20, "Beginner")[0] is False
    assert validate_user_input("learn python", "abc", 2, "Beginner")[0] is False
    assert validate_user_input("learn python", 5, 2, "Expert")[0] is False
    result = run_study_agent("   ", 5, 2, "Beginner", gemini_key="", tavily_key="")
    assert result["ok"] is False
    assert "error" in result


def test_3_study_hour_calculation():
    assert calculate_study_hours(15, 2)["total_hours"] == 30
    assert calculate_study_hours(7, 1.5)["total_hours"] == 10.5


def test_4_schedule_validation():
    topics = make_topics(2, 2)
    good = distribute_topics(topics, 2)
    assert validate_schedule(good, topics, 5, 2)["valid"]

    # a day with 3 hours when the limit is 2
    bad_day = [{"day": 1, "hours": 3, "items": [{"topic": "Topic 1", "hours": 3, "tasks": [], "kind": "learn"}]}]
    result = validate_schedule(bad_day, topics, 5, 2)
    assert not result["valid"]
    assert any("daily limit" in issue for issue in result["issues"])

    # too many days, and a missing topic
    result = validate_schedule(good, topics, 1, 2)
    assert any("deadline" in issue for issue in result["issues"])
    result = validate_schedule(good[:1], topics, 5, 2)
    assert any("missing" in issue for issue in result["issues"])


def test_5_overloaded_schedule_is_corrected():
    # 6 topics x 5 hours = 30 hours, but only 3 days x 2 hours = 6 hours available
    result = run_agent(make_topics(6, 5), days=3, hours=2)
    assert result["ok"]
    assert result["validation"]["valid"]
    assert len(result["schedule"]) <= 3
    assert len(result["dropped_topics"]) > 0
    assert all(day["hours"] <= 2.01 for day in result["schedule"])
    log = "\n".join(result["trace"])
    assert "[VALIDATOR]" in log and "Adjusting topic distribution" in log and "Revised plan passed" in log
    assert "Not covered" in " ".join(result["limitations"])


def test_6_web_search_failure():
    assert web_search("python", "").get("error_type") == "no_key"  # missing key, no internet needed
    import requests
    with patch.object(tools.requests, "post", side_effect=requests.exceptions.Timeout()):
        reply = web_search("python", "fake-key")
    assert reply["ok"] is False and reply["error_type"] == "timeout"

    # the agent keeps going even if search always fails
    with patch("agent.ask_gemini", fake_gemini_factory(make_topics(4, 3))), patch("agent.web_search", broken_search):
        result = run_study_agent("I want to learn Python", 5, 2, "Beginner", gemini_key="x", tavily_key="x")
    assert result["ok"]
    assert result["resources"] == []
    assert any("[ERROR]" in line for line in result["trace"])


def test_7_simulated_failure_and_recovery():
    result = run_agent(make_topics(4, 3), simulate_failure=True)
    log = "\n".join(result["trace"])
    assert "SIMULATED" in log
    assert "[RECOVERY]" in log
    assert len(result["recovery"]) == 1
    assert len(result["resources"]) > 0


def test_8_gemini_unavailable_uses_fallback():
    # no keys at all: nothing crashes, and the output is clearly labelled as fallback
    result = run_study_agent("I want to learn Python from basics", 7, 2, "Beginner",
                             gemini_key="", tavily_key="")
    assert result["ok"]
    assert "Fallback" in result["analysis_source"]
    assert "Fallback" in result["recommendations_source"]
    assert result["validation"]["valid"]
    assert any("Live web search was not available" in x for x in result["limitations"])

    # quota exceeded
    with patch("agent.ask_gemini", quota_gemini), patch("agent.web_search", fake_search):
        result = run_study_agent("I want to learn Python", 5, 2, "Beginner", gemini_key="x", tavily_key="x")
    assert result["ok"]
    assert "Fallback" in result["analysis_source"]
    assert "FALLBACK" in "\n".join(result["trace"])
