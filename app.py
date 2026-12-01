"""app.py - the Streamlit user interface. Run with:  streamlit run app.py"""

import streamlit as st

from agent import run_study_agent
from utils import LEVELS, load_keys, make_markdown_report, make_json_report

st.set_page_config(page_title="StudySprint AI", page_icon="📚")

st.markdown(
    """
    <style>
    .title {font-size: 2.6rem; font-weight: 800; color: #4F46E5; margin-bottom: 0;}
    .tagline {font-size: 1.1rem; color: #6B7280; margin-top: 0; margin-bottom: 1.2rem;}
    h2 {color: #4338CA;}
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown('<p class="title">📚 StudySprint AI</p>', unsafe_allow_html=True)
st.markdown('<p class="tagline">Your goal. Your plan. Your progress.</p>', unsafe_allow_html=True)


def show_results(result):
    """Show the finished plan in sections A to F."""
    o = result["overview"]

    st.header("A. Study Overview")
    st.write("**Learning goal:** " + o["goal"])
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Skill level", o["level"])
    col2.metric("Total days", o["days"])
    col3.metric("Hours per day", o["hours_per_day"])
    col4.metric("Total hours", o["total_hours"])
    if result["analysis_source"] == "Gemini":
        st.caption("Topics created by Gemini.")
    else:
        st.warning("Topics were created by the simple FALLBACK generator. Gemini was not used.")

    st.header("B. Personalized Study Schedule")
    st.table(result["schedule_rows"])
    st.caption("Tip: take a 5-10 minute break after every hour of study.")

    st.header("C. Learning Resources")
    if result["resources"]:
        for r in result["resources"]:
            st.markdown("**[%s](%s)** - _%s_" % (r["title"], r["url"], r["topic"]))
            st.write(r["description"])
    else:
        st.info("No resources were found by web search in this run. See the execution trace for the reason.")

    st.header("D. Agent Execution Trace")
    for note in result["recovery"]:
        st.success("Recovery: " + note)
    st.code("\n".join(result["trace"]), language=None)

    st.header("E. Final Recommendation")
    rec = result["recommendations"]
    if result["recommendations_source"] != "Gemini":
        st.warning("These recommendations were created by the FALLBACK generator. Gemini was not used.")
    sections = [("Topics to prioritize", "prioritize"), ("Topics needing extra practice", "extra_practice"),
                ("Revision recommendations", "revision"), ("Mini-project ideas", "mini_projects"),
                ("Personalized tips", "tips")]
    for title, key in sections:
        st.subheader(title)
        for item in rec[key]:
            st.write("- " + item)
    st.subheader("Realistic limitations")
    for item in result["limitations"]:
        st.write("- " + item)
    st.success(rec["motivation"])

    st.header("F. Download")
    col_a, col_b = st.columns(2)
    col_a.download_button("Download plan (Markdown)", data=make_markdown_report(result),
                          file_name="studysprint_plan.md", mime="text/markdown")
    col_b.download_button("Download plan (JSON)", data=make_json_report(result),
                          file_name="studysprint_plan.json", mime="application/json")


# ---------------- input form ----------------
with st.form("goal_form"):
    goal = st.text_area("What do you want to learn?",
                        placeholder="I want to learn Python from basics to intermediate in 15 days.")
    col1, col2, col3 = st.columns(3)
    days = col1.number_input("Number of days available", min_value=1, max_value=365, value=15, step=1)
    hours = col2.number_input("Daily study hours", min_value=0.5, max_value=16.0, value=2.0, step=0.5)
    level = col3.selectbox("Current skill level", LEVELS)
    preferences = st.text_input("Optional topics or preferences (comma separated)",
                                placeholder="e.g. pandas, web scraping")
    submitted = st.form_submit_button("Generate Study Plan")

keys = load_keys()
st.caption("Gemini key: %s | Tavily key: %s" % ("found" if keys["gemini"] else "missing",
                                                 "found" if keys["tavily"] else "missing"))

# ---------------- run the agent ----------------
if submitted:
    progress_bar = st.progress(0)
    status_box = st.empty()
    plan_box = st.empty()

    def update(percent, message, plan=None):
        progress_bar.progress(percent)
        status_box.info(message)
        if plan:
            plan_box.markdown("**Agent's execution plan**\n\n" + "\n".join(
                "%d. %s" % (i, step) for i, step in enumerate(plan, start=1)))

    st.session_state["result"] = run_study_agent(goal, days, hours, level, preferences,
                                                 on_progress=update)
    progress_bar.empty()
    status_box.empty()
    plan_box.empty()

# Results are kept in session_state so they stay visible when a download button is clicked.
result = st.session_state.get("result")
if result:
    if result["ok"]:
        show_results(result)
    else:
        st.error(result["error"])