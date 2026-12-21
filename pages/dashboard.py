from contact_logic import contact_label
import streamlit as st
import plotly.graph_objects as go
import base64

from datetime import datetime
from analytics import dashboard_stats, contact_insights, predictive_insights
from calleragent import fetch_conversation_status, now_ist


# ==================================================
# MARINE ICON LIBRARY
# ==================================================

ICONS = {
    "tasks": """
        <rect x="4" y="4" width="16" height="17" rx="3"/>
        <path d="M9 4V2h6v2M8 10h8M8 14h8M8 18h5"/>
    """,
    "pending": """
        <circle cx="12" cy="12" r="9"/>
        <path d="M12 7v5l4 2"/>
    """,
    "completed": """
        <circle cx="12" cy="12" r="9"/>
        <path d="m8 12 3 3 5-6"/>
    """,
    "contacts": """
        <circle cx="9" cy="8" r="3"/>
        <path d="M3 20v-2a6 6 0 0 1 12 0v2"/>
        <path d="M16 5a3 3 0 0 1 0 6"/>
        <path d="M21 20v-2a6 6 0 0 0-4-5"/>
    """,
    "sparkles": """
        <path d="m12 2 2.5 7.5L22 12
        l-7.5 2.5L12 22l-2.5-7.5L2 12
        l7.5-2.5Z"/>
    """
}


def svg_image(svg, css_class=""):

    encoded = base64.b64encode(
        svg.encode("utf-8")
    ).decode("utf-8")

    return (
        f'<img class="{css_class}" '
        f'src="data:image/svg+xml;base64,{encoded}" '
        f'alt="" />'
    )


def get_icon(name, color="#0891B2"):

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="24" height="24"
         viewBox="0 0 24 24"
         fill="none"
         stroke="{color}"
         stroke-width="1.8"
         stroke-linecap="round"
         stroke-linejoin="round">

         {ICONS[name]}

    </svg>
    """

    return svg_image(svg, "marine-icon")


# ==================================================
# SIGNATURE WORKFLOW ILLUSTRATION
# ==================================================

def workflow_illustration():

    svg = """
    <svg xmlns="http://www.w3.org/2000/svg"
         viewBox="0 0 420 270">

        <defs>
            <linearGradient id="core"
                            x1="0%" y1="0%"
                            x2="100%" y2="100%">
                <stop offset="0%" stop-color="#14B8A6"/>
                <stop offset="100%" stop-color="#0E7490"/>
            </linearGradient>
        </defs>

        <!-- Orbital Background -->

        <circle cx="210" cy="135" r="118"
                fill="none"
                stroke="#0891B2"
                opacity=".18"/>

        <circle cx="210" cy="135" r="98"
                fill="none"
                stroke="#0891B2"
                stroke-dasharray="5 7"
                opacity=".35"/>

        <!-- Workflow Connections -->

        <path d="M83 135 H168
                 M252 135 H292
                 V45 H328
                 M292 135 H328
                 M292 135 V225 H328"
              fill="none"
              stroke="#22B8CE"
              stroke-width="2.5"
              stroke-dasharray="6 5"/>

        <!-- Task Node -->

        <rect x="15" y="100"
              width="70" height="70"
              rx="17"
              fill="#164E63"
              stroke="#67E8F9"
              stroke-width="1.5"/>

        <path d="M34 117 H66
                 M34 130 H58
                 M34 143 H50"
              fill="none"
              stroke="#CFFAFE"
              stroke-width="4"
              stroke-linecap="round"/>

        <text x="50" y="190"
              text-anchor="middle"
              font-size="11"
              font-family="Arial"
              font-weight="600"
              fill="#CFFAFE" stroke="#164E63" stroke-width="2" paint-order="stroke">
              TASK
        </text>

        <!-- Marine AI Core -->

        <rect x="168" y="93"
              width="84" height="84"
              rx="25"
              fill="url(#core)"
              stroke="#99F6E4"
              stroke-width="2"/>

        <path d="M210 103
                 L219 126
                 L242 135
                 L219 144
                 L210 167
                 L201 144
                 L178 135
                 L201 126 Z"
              fill="#E0FFFF"/>

        <text x="210" y="196"
              text-anchor="middle"
              font-size="11"
              font-family="Arial"
              font-weight="600"
              fill="#CFFAFE" stroke="#164E63" stroke-width="2" paint-order="stroke">
              MARINE AI
        </text>

        <!-- Assignee 1 -->

        <g transform="translate(328 16)">

            <rect width="78" height="58"
                  rx="13"
                  fill="#164E63"
                  stroke="#5EEAD4"/>

            <circle cx="20" cy="20" r="6"
                    fill="#A5F3FC"/>

            <path d="M9 39 Q20 20 31 39"
                  fill="#A5F3FC"/>

            <circle cx="59" cy="29" r="11"
                    fill="#14B8A6"/>

            <path d="M53 29 l4 4 l8 -9"
                  fill="none"
                  stroke="white"
                  stroke-width="2.5"
                  stroke-linecap="round"/>

        </g>

        <!-- Assignee 2 -->

        <g transform="translate(328 106)">

            <rect width="78" height="58"
                  rx="13"
                  fill="#164E63"
                  stroke="#5EEAD4"/>

            <circle cx="20" cy="20" r="6"
                    fill="#A5F3FC"/>

            <path d="M9 39 Q20 20 31 39"
                  fill="#A5F3FC"/>

            <circle cx="59" cy="29" r="11"
                    fill="#14B8A6"/>

            <path d="M53 29 l4 4 l8 -9"
                  fill="none"
                  stroke="white"
                  stroke-width="2.5"
                  stroke-linecap="round"/>

        </g>

        <!-- Assignee 3 -->

        <g transform="translate(328 196)">

            <rect width="78" height="58"
                  rx="13"
                  fill="#164E63"
                  stroke="#5EEAD4"/>

            <circle cx="20" cy="20" r="6"
                    fill="#A5F3FC"/>

            <path d="M9 39 Q20 20 31 39"
                  fill="#A5F3FC"/>

            <circle cx="59" cy="29" r="11"
                    fill="#14B8A6"/>

            <path d="M53 29 l4 4 l8 -9"
                  fill="none"
                  stroke="white"
                  stroke-width="2.5"
                  stroke-linecap="round"/>

        </g>

    </svg>
    """

    return svg_image(svg, "workflow-image")


# ==================================================
# SIGNATURE HERO BANNER
# ==================================================

def hero_banner():

    st.html(f"""
<div class="marine-hero">

    <div class="marine-hero-content">

        <div class="marine-eyebrow">
            MARINE INTELLIGENCE
        </div>

        <div class="marine-hero-title">
            Your work.<br>
            <span>In perfect flow.</span>
        </div>

        <div class="marine-hero-description">
            Assign tasks. Connect people.<br>
            Let intelligence handle the rest.
        </div>

        <div class="marine-hero-tagline">
            Delegate. Automate. Achieve.
        </div>

    </div>

    <div class="marine-hero-visual">
        {workflow_illustration()}
    </div>

</div>
""")


# ==================================================
# QUICK ACTIONS
# ==================================================

def quick_actions():

    col1, col2, col3 = st.columns(3)

    with col1:

        with st.container(border=True, key="quick_delegate_card"):

            if st.button(
                "Delegate a task",
                icon=":material/add_task:",
                width="stretch",
                key="quick_delegate"
            ):
                st.switch_page(st.session_state["marine_pages"]["tasks"])

            st.caption("Create and assign")

    with col2:

        with st.container(border=True, key="quick_contact_card"):

            if st.button(
                "Add a contact",
                icon=":material/person_add:",
                width="stretch",
                key="quick_contact"
            ):
                st.switch_page(st.session_state["marine_pages"]["contacts"])

            st.caption("Expand your network")

    with col3:

        with st.container(border=True, key="quick_assistant_card"):

            if st.button(
                "Ask Marine",
                icon=":material/auto_awesome:",
                width="stretch",
                key="quick_assistant"
            ):
                st.switch_page(st.session_state["marine_pages"]["assistant"])

            st.caption("Intelligent assistance")


# ==================================================
# STATISTIC CARDS
# ==================================================

def stat_card(label, value, icon, color):

    st.html(f"""
<div class="marine-compact-stat">

    <div class="compact-stat-heading">

        {get_icon(icon, color)}

        <span>{label}</span>

    </div>

    <div class="compact-stat-value">
        {value}
    </div>

</div>
""")


# ==================================================
# TASK LIFECYCLE CHART
# ==================================================

def task_distribution(stats):

    labels = ["Pending", "Assigned", "In Progress", "Completed", "Legacy Finished", "Other / Legacy"]
    values = [stats[k] for k in ("pending_tasks", "assigned_tasks", "in_progress_tasks", "completed_tasks", "legacy_finished_tasks")]
    values.append(max(0, stats["total_tasks"] - sum(values)))

    if sum(values) == 0:

        st.info("No tasks available yet.")
        return

    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.78,
            sort=False,
            direction="clockwise",
            marker=dict(
                colors=[
                    "#EAB54A",
                    "#0891B2",
                    "#8B5CF6",
                    "#14B8A6",
                    "#64748B",
                    "#94A3B8"
                ],
                line=dict(width=0)
            ),
            textinfo="none",
            hovertemplate=(
                "%{label}<br>"
                "%{value} tasks<br>"
                "%{percent}"
                "<extra></extra>"
            )
        )
    )

    fig.update_layout(

        height=320,

        margin=dict(
            l=15, r=15, t=10, b=15
        ),

        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",

        showlegend=True,

        legend=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=-0.08
        ),

        annotations=[
            dict(
                text=(
                    f"<b>{stats['total_tasks']}</b>"
                    "<br>"
                    "<span style='font-size:11px'>"
                    "TOTAL TASKS</span>"
                ),
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=28)
            )
        ]
    )

    st.plotly_chart(
        fig,
        width="stretch",
        theme="streamlit",
        config={"displayModeBar": False}
    )


# ==================================================
# EXECUTION PERFORMANCE
# ==================================================

def performance_panel(stats):

    completion = float(stats["completion_rate"])
    success = float(stats["success_rate"])

    st.html(f"""
<div class="performance-heading">

    <div class="performance-value">
        {completion:.1f}%
    </div>

    <div class="performance-label">
        Overall task completion
    </div>

</div>
""")

    st.progress(
        max(0.0, min(completion / 100, 1.0))
    )

    st.caption(
        f"{stats['completed_tasks']} of "
        f"{stats['total_tasks']} tasks completed"
    )

    st.divider()

    st.html(f"""
<div class="performance-row">
    <span>Recorded call success rate</span>
    <strong>{success:.1f}%</strong>
</div>

<div class="performance-row">
    <span>Active calls</span>
    <strong>{stats['calling_tasks']}</strong>
</div>

<div class="performance-row">
    <span>Failed calls</span>
    <strong>{stats['failed_calls']}</strong>
</div>
""")


# ==================================================
# DELEGATION CHANNELS
# ==================================================

def delegation_channels(stats):

    labels = [
        "AI Calls",
        "Messages",
        "Emails",
        "Others"
    ]

    values = [
        stats["call_tasks"],
        stats["message_tasks"],
        stats["email_tasks"],
        stats["other_tasks"]
    ]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(
                color=[
                    "#0891B2",
                    "#14B8A6",
                    "#6366F1",
                    "#94A3B8"
                ],
                cornerradius=6
            ),
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{y}: %{x} tasks"
                "<extra></extra>"
            )
        )
    )

    fig.update_layout(

        height=270,

        margin=dict(
            l=10, r=35, t=10, b=10
        ),

        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",

        showlegend=False,
        bargap=0.6,

        xaxis=dict(
            visible=False,
            range=[0, max(values + [1]) * 1.3]
        ),

        yaxis=dict(
            autorange="reversed",
            showgrid=False
        )
    )

    st.plotly_chart(
        fig,
        width="stretch",
        theme="streamlit",
        config={"displayModeBar": False}
    )


# ==================================================
# MARINE INSIGHTS
# ==================================================

def workspace_insights(stats):

    pending = stats["pending_tasks"]
    failed = stats["failed_calls"]
    calling = stats["calling_tasks"]

    if stats["total_tasks"] == 0:

        headline = "Your workspace is ready."
        description = (
            "Create your first task and "
            "start your delegation journey."
        )

    elif stats["review_required"] or stats["overdue_tasks"]:
        headline = "Your workspace needs attention."
        description = f"{stats['overdue_tasks']} overdue tasks and {stats['review_required']} records requiring review."

    elif failed > 0:

        headline = "Some calls need review."
        description = (
            "Review failed calls before "
            "attempting them again."
        )

    elif pending > 0:

        headline = (
            f"{pending} task"
            f"{'s' if pending != 1 else ''} "
            "need attention."
            if pending != 1
            else "1 task needs attention."
        )

        description = (
            "Review your pending tasks to "
            "keep your workflow moving."
        )

    elif calling > 0 or stats["assigned_tasks"] or stats["in_progress_tasks"]:

        headline = "Your tasks are in progress."
        description = (
            "Monitor your assigned tasks and active calls "
            "and conversation results."
        )

    else:

        headline = "You're all caught up."
        description = (
            "No pending or active tasks are recorded. Review legacy records separately."
        )

    st.html(f"""
<div class="marine-insight">

    <div class="insight-symbol">
        {get_icon("sparkles", "#14B8A6")}
    </div>

    <div class="insight-eyebrow">
        WORKSPACE INTELLIGENCE
    </div>

    <div class="insight-headline">
        {headline}
    </div>

    <div class="insight-description">
        {description}
    </div>

    <div class="insight-divider"></div>

    <div class="insight-detail">
        {stats["completed_tasks"]} completed {"task" if stats["completed_tasks"] == 1 else "tasks"}
    </div>

    <div class="insight-detail">
        {failed} failed calls
    </div>

    <div class="insight-detail">
        {stats["total_contacts"]} saved contacts
    </div>

</div>
""")


# ==================================================
# MAIN DASHBOARD
# ==================================================

def predictive_panel():
    data = predictive_insights()
    st.html('<div class="section-title">Marine Predictive Intelligence</div>')
    for col, label, key, color in zip(st.columns(4), ['At Risk', 'On Track', 'Known Commitments', 'Not Assessed'], ['at_risk', 'on_track', 'known_commitments', 'not_assessed'], ['#EF4444', '#14B8A6', '#0891B2', '#64748B']):
        with col:
            stat_card(label, data[key], 'tasks', color)
    st.caption('Health is based on recorded deadlines and assignee commitments, not verified completion. Overdue takes precedence.')
    with st.container(border=True):
        st.subheader('Deadline vs Expected Completion')
        if data['commitments']:
            st.dataframe(data['commitments'], hide_index=True, width='stretch')
        else:
            st.caption('No expected completion times recorded yet.')
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader('Attention Required')
            if data['attention']:
                st.dataframe(data['attention'], hide_index=True, width='stretch')
            else:
                st.caption('No active tasks flagged.')
    with right:
        with st.container(border=True):
            st.subheader('Upcoming Follow-ups')
            if data['followups']:
                st.dataframe([{'Task': t.get('title'), 'Assignee': contact_label(t), 'Scheduled for': t.get('next_call_at')} for t in data['followups']], hide_index=True, width='stretch')
            else:
                st.caption('No authorized follow-ups queued.')
    with st.container(border=True):
        st.subheader('Recent AI Conversation Insights')
        if not data['recent']:
            st.caption('No conversation summaries available yet.')
        for task in data['recent']:
            st.text(str(task.get('title', 'Untitled')))
            st.text(str(task.get('call_summary', '')))
            st.caption('Recorded task status: ' + str(task.get('status', 'unknown')))
            st.divider()


def page_dashboard():

    stats = dashboard_stats()

    today = now_ist().strftime(
        "%A, %d %B %Y"
    )

    # Workspace Header

    st.html(f"""
<div class="workspace-header">

    <div>

        <div class="workspace-title">
            Workspace Overview
        </div>

        <div class="workspace-subtitle">
            Your intelligent task management workspace
        </div>

    </div>

    <div class="workspace-date">
        {today}
    </div>

</div>
""")

    # Hero Banner

    hero_banner()

    # Functional Quick Actions

    quick_actions()

    # Compact Statistics

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        stat_card(
            "Total Tasks",
            stats["total_tasks"],
            "tasks",
            "#0891B2"
        )

    with col2:

        stat_card(
            "Pending",
            stats["pending_tasks"],
            "pending",
            "#EAB54A"
        )

    with col3:

        stat_card(
            "Completed",
            stats["completed_tasks"],
            "completed",
            "#14B8A6"
        )

    with col4:

        stat_card(
            "Contacts",
            stats["total_contacts"],
            "contacts",
            "#818CF8"
        )

    for col, (label, key, icon, color) in zip(st.columns(4), [
        ("Assigned", "assigned_tasks", "tasks", "#0891B2"),
        ("In Progress", "in_progress_tasks", "pending", "#8B5CF6"),
        ("Overdue", "overdue_tasks", "pending", "#EF4444"),
        ("Upcoming Calls", "upcoming_calls", "pending", "#0D9488"),
    ]):
        with col:
            stat_card(label, stats[key], icon, color)

    st.html('<div class="section-title">Automation & AI Intelligence</div>')
    for col, (label, key, icon, color) in zip(st.columns(3), [
        ("AI Analyzed Tasks", "analyzed_tasks", "sparkles", "#0891B2"),
        ("Manual Review", "review_required", "tasks", "#D97706"),
        ("Legacy Finished Calls", "legacy_finished_tasks", "completed", "#64748B"),
    ]):
        with col:
            stat_card(label, stats[key], icon, color)
    st.caption("Legacy finished calls do not establish task completion. Overdue and automation metrics may overlap lifecycle statuses.")
    if st.button("View AI Calls", icon=":material/call:", key="overview_calls"):
        st.switch_page(st.session_state["marine_pages"]["calls"])

    predictive_panel()

    # Analytics

    st.html("""
<div class="section-title">
    Workspace Analytics
</div>
""")

    left, right = st.columns([1.15, 1])

    with left:

        with st.container(border=True, key="lifecycle_panel", height=480):

            st.subheader("Task Lifecycle")

            st.caption(
                "Distribution of delegated tasks"
            )

            task_distribution(stats)

    with right:

        with st.container(border=True, key="performance_panel", height=480):

            st.subheader("Execution Performance")

            st.caption(
                "Monitor your productivity"
            )

            performance_panel(stats)

    # Channels and Insights

    left, right = st.columns([1.15, 1])

    with left:

        with st.container(border=True, key="channels_panel", height=410):

            st.subheader("Delegation Channels")

            st.caption(
                "How your tasks are distributed"
            )

            delegation_channels(stats)

    with right:

        with st.container(border=True, key="insights_panel", height=410):

            st.subheader("Marine Insights")

            workspace_insights(stats)

    with st.container(border=True, key="contact_insights_panel"):
        st.subheader("Contact Insights")
        contacts = contact_insights()
        a, b, c = st.columns(3)
        a.metric("Contacts with Tasks", contacts["assigned_contacts"])
        b.metric("Contacts without Tasks", contacts["unassigned_contacts"])
        c.metric("Missing Contact Names", contacts["missing_contacts_count"])
        if contacts["missing_contact_names"]:
            st.warning("Missing contacts: " + ", ".join(contacts["missing_contact_names"]))
        else:
            st.caption("All recorded assignee names match saved contacts.")

    # Today's Activity

    st.html("""
<div class="section-title">
    Today's Activity
</div>
""")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Tasks Created Today",
            stats["today_tasks"]
        )

    with col2:

        st.metric(
            "Today's Calls",
            stats["today_calls"]
        )

    with col3:

        st.metric(
            "Yesterday's Calls",
            stats["yesterday_calls"]
        )

    # Conversation Management

    with st.container(border=True, key="conversation_panel"):

        st.subheader("Conversation Management")

        st.caption(
            "Retrieve provider conversation results. Gemini analysis runs separately through the scheduler."
        )

        if st.button(
            "Refresh Conversation Status",
            icon=":material/refresh:",
            type="primary",
            key="refresh_conversations"
        ):

            with st.spinner(
                "Retrieving conversation updates..."
            ):

                try:

                    result = fetch_conversation_status()

                    if result:

                        for line in result:
                            st.write(line)

                        st.info(
                            "Conversation results retrieved. "
                            "Use Refresh Overview to update the statistics."
                        )

                    else:

                        st.success(
                            "No conversation updates available."
                        )

                except Exception as error:

                    st.error(
                        f"Unable to refresh conversations: {error}"
                    )

    if st.button("Refresh Overview", key="refresh_overview"):
        st.rerun()

    # Footer

    st.html("""
<div class="dashboard-footer">
    Marine Intelligence &nbsp;·&nbsp;
    Delegate. Automate. Achieve.
</div>
""")
