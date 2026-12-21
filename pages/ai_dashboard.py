from contact_logic import contact_label
import streamlit as st
from html import escape

from aiagent_dashboard import dashboard_agent

from analytics import (
    dashboard_stats,
    call_performance,
    contact_insights,
    list_pending_tasks
)


# =========================================
# WORKSPACE SUMMARY
# =========================================

def workspace_summary():

    stats = dashboard_stats()

    return f"""
### Workspace Overview

| Metric | Value |
|---|---:|
| Total Tasks | {stats['total_tasks']} |
| Pending Tasks | {stats['pending_tasks']} |
| Completed Tasks | {stats['completed_tasks']} |
| Active Calls | {stats['calling_tasks']} |
| Failed Calls | {stats['failed_calls']} |
| Saved Contacts | {stats['total_contacts']} |
| Task Completion Rate | {stats['completion_rate']}% |

**Delegation Channels**

- Call tasks: {stats['call_tasks']}
- Message tasks: {stats['message_tasks']}
- Email tasks: {stats['email_tasks']}
- Other tasks: {stats['other_tasks']}
"""


# =========================================
# CALL PERFORMANCE
# =========================================

def call_summary():

    stats = call_performance()

    rate = (
        f"{stats['success_rate']}%"
        if stats["resolved_calls"] > 0
        else "Insufficient data"
    )

    return f"""
### Call Performance

| Metric | Value |
|---|---:|
| Total Call Tasks | {stats['total_call_tasks']} |
| Pending Calls | {stats['pending_calls']} |
| Active Calls | {stats['active_calls']} |
| Completed Calls | {stats['completed_calls']} |
| Failed Calls | {stats['failed_calls']} |
| Calls Today | {stats['calls_today']} |
| Calls Yesterday | {stats['calls_yesterday']} |
| Resolved Call Success Rate | {rate} |

*Success rate is based on resolved call-task statuses,
not independently verified work completion.*
"""


# =========================================
# CONTACT INTELLIGENCE
# =========================================

def network_summary():

    stats = contact_insights()

    missing_names = ", ".join(
        name
        for name in stats["missing_contact_names"]
    )

    if not missing_names:
        missing_names = "None"

    return f"""
### Contact Intelligence

| Metric | Value |
|---|---:|
| Total Saved Contacts | {stats['total_contacts']} |
| Assigned Contacts | {stats['assigned_contacts']} |
| Unassigned Contacts | {stats['unassigned_contacts']} |
| Missing Assignees | {stats['missing_contacts_count']} |

**Assignees without saved contact records:**

{missing_names}

Add missing contact records before initiating
their assigned calls.
"""


# =========================================
# PENDING TASK SUMMARY
# =========================================

def pending_summary():

    tasks = list_pending_tasks()

    if not tasks:
        return "There are no pending tasks."

    output = (
        f"### Pending Tasks\n\n"
        f"**{len(tasks)} tasks require attention.**\n\n"
    )

    for index, task in enumerate(tasks, start=1):

        output += (
            f"**{index}. {task.get('title', 'Untitled')}**\n\n"
            f"- Assigned to: {contact_label(task)}\n"
            f"- Channel: {task.get('action', 'Unknown')}\n"
            f"- Description: {task.get('description', 'N/A')}\n"
            f"- Status: Pending\n\n"
            "---\n\n"
        )

    return output


# =========================================
# PROCESS ASSISTANT REQUEST
# =========================================

def process_request(prompt, direct_function=None):

    history = st.session_state.marine_ai_messages.copy()

    st.session_state.marine_ai_messages.append({
        "role": "user",
        "content": prompt
    })

    try:

        with st.spinner(
            "Marine Intelligence is analyzing..."
        ):

            if direct_function is not None:

                response = direct_function()

            else:

                response = dashboard_agent(
                    user_input=prompt,
                    history=history
                )

    except Exception as error:

        print(
            "MARINE ASSISTANT ERROR:",
            type(error).__name__
        )

        response = (
            "Unable to analyze your workspace. "
            "Please try again."
        )

    st.session_state.marine_ai_messages.append({
        "role": "assistant",
        "content": str(response)
    })

    st.rerun()


# =========================================
# QUICK ACTION CARD
# =========================================

def quick_action(
    title,
    description,
    icon,
    key,
    prompt,
    function
):

    with st.container(border=True):

        st.html(f"""
            <div class="marine-ai-action">

                <div class="marine-ai-action-icon">
                    {escape(icon)}
                </div>

                <div class="marine-ai-action-title">
                    {escape(title)}
                </div>

                <div class="marine-ai-action-description">
                    {escape(description)}
                </div>

            </div>
        """)

        if st.button(
            "Explore",
            key=key,
            use_container_width=True
        ):

            process_request(
                prompt,
                direct_function=function
            )


# =========================================
# MAIN AI ASSISTANT PAGE
# =========================================

def page_ai_dashboard():

    if "marine_ai_messages" not in st.session_state:

        st.session_state.marine_ai_messages = []

    # =====================================
    # PAGE HEADER
    # =====================================

    st.title("AI Assistant")

    st.caption(
        "Your intelligent workspace companion."
    )

    # =====================================
    # PREMIUM HERO
    # =====================================

    st.html("""
        <div class="marine-hero marine-ai-hero">

            <div class="marine-ai-hero-content">

                <div class="marine-eyebrow">
                    MARINE ARTIFICIAL INTELLIGENCE
                </div>

                <div class="marine-hero-title">
                    Think less. Achieve more.
                </div>

                <p class="marine-ai-hero-description">
                    Turn your workspace data into meaningful
                    insights. Ask questions, discover patterns,
                    and stay ahead.
                </p>

            </div>

            <div class="marine-ai-visual">

                <div class="marine-ai-glow"></div>

                <div class="marine-ai-orbit orbit-one"></div>

                <div class="marine-ai-orbit orbit-two"></div>

                <div class="marine-ai-core">
                    <span>✦</span>
                </div>

                <div class="marine-ai-spark spark-one">
                    ✦
                </div>

                <div class="marine-ai-spark spark-two">
                    ✦
                </div>

                <div class="marine-ai-spark spark-three">
                    ✦
                </div>

            </div>

        </div>
    """)

    st.write("")

    # =====================================
    # ASSISTANT IDENTITY
    # =====================================

    st.html("""
        <div class="marine-ai-identity">

            <div class="marine-ai-identity-icon">
                ✦
            </div>

            <div class="marine-ai-identity-content">

                <div class="marine-ai-identity-name">
                    Marine Intelligence
                </div>

                <div class="marine-ai-identity-caption">
                    Powered by Gemini AI
                </div>

            </div>

            <div class="marine-ai-status">
                Analytics Assistant
            </div>

        </div>
    """)

    st.write("")

    # =====================================
    # QUICK ACTIONS
    # =====================================

    st.subheader("Explore your workspace")

    st.caption(
        "Instant insights from your live workspace data."
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        quick_action(
            title="Workspace Summary",
            description="Understand your overall performance.",
            icon="▥",
            key="marine_ai_summary",
            prompt="Give me a workspace summary.",
            function=workspace_summary
        )

    with col2:

        quick_action(
            title="Pending Tasks",
            description="See what needs your attention.",
            icon="☷",
            key="marine_ai_pending",
            prompt="Show all pending tasks.",
            function=pending_summary
        )

    with col3:

        quick_action(
            title="Call Performance",
            description="Review communication outcomes.",
            icon="↗",
            key="marine_ai_calls",
            prompt="Analyze call performance.",
            function=call_summary
        )

    with col4:

        quick_action(
            title="Contact Insights",
            description="Understand your contact network.",
            icon="◎",
            key="marine_ai_contacts",
            prompt="Give me contact insights.",
            function=network_summary
        )

    st.write("")

    # =====================================
    # CONVERSATION HEADER
    # =====================================

    left, right = st.columns([4, 1])

    with left:

        st.subheader("Conversation")

        st.caption(
            "Ask questions. Get meaningful answers."
        )

    with right:

        if st.button(
            "Clear Chat",
            icon=":material/delete:",
            key="marine_ai_clear",
            use_container_width=True
        ):

            st.session_state.marine_ai_messages = []

            st.rerun()

    # =====================================
    # CONVERSATION AREA
    # =====================================

    with st.container(border=True):

        if not st.session_state.marine_ai_messages:

            with st.chat_message(
                "assistant",
                avatar=":material/auto_awesome:"
            ):

                st.markdown("""
### How can I help you today?

I'm **Marine Intelligence**, your personal
workspace analytics assistant.

I can help you:

- Understand your task completion rate.
- Analyze call performance.
- Identify missing contacts.
- Review pending assignments.
- Discover opportunities to improve productivity.

Ask me anything about your workspace.
                """)

        for message in st.session_state.marine_ai_messages:

            avatar = (
                ":material/auto_awesome:"
                if message["role"] == "assistant"
                else ":material/person:"
            )

            with st.chat_message(
                message["role"],
                avatar=avatar
            ):

                st.markdown(message["content"])

        user_input = st.chat_input(
            "Ask anything about your workspace...",
            key="marine_ai_chat"
        )

        if user_input:

            process_request(user_input)

    # =====================================
    # FOOTER
    # =====================================

    st.html("""
        <div class="marine-ai-footer">
            Marine Intelligence · Delegate. Automate. Achieve.
        </div>
    """)