from contact_logic import contact_label, get_phone, normalize_name, normalize_phone
from contact_store import resolve_task_contact
import streamlit as st

from html import escape
from datetime import datetime, timedelta, time

from calleragent import (
    execute_pending_calls,
    fetch_conversation_status,
    now_ist,
    next_allowed_time
)

from database import tasks_collection, contacts_collection


# =========================================
# HELPER FUNCTIONS
# =========================================

def format_date(value):

    if not value:
        return "Not scheduled"

    if hasattr(value, "strftime"):
        return value.strftime("%d %b %Y, %I:%M %p")

    return str(value)


def communication_status(task):

    status = task.get("communication_status")

    if status:
        return status

    legacy_status = task.get("status", "pending")

    return {
        "pending": "not_informed",
        "calling": "calling",
        "completed": "call_finished",
        "failed": "failed"
    }.get(legacy_status, "unknown")


def is_eligible(task):

    next_call = task.get("next_call_at")

    return (
        task.get("status") == "pending"

        and bool(task.get("employee_id") and task.get("contact_record_id"))

        and task.get("action") == "call"

        and communication_status(task) == "not_informed"
        and not task.get("conversation_id")
        and not task.get("called_at")

        and not task.get("auto_call_enabled")

        and (
            next_call is None
            or (
                isinstance(next_call, datetime)
                and next_call <= now_ist()
            )
        )
    )


def matches_search(task, search):

    text = " ".join([
        str(task.get("title", "")),
        str(task.get("name", "")),
        str(task.get("employee_id", "")),
        str(task.get("description", ""))
    ]).lower()

    return search.lower() in text


# =========================================
# STATISTICS CARD
# =========================================

def call_stat(label, value, icon, color):

    st.html(f"""
        <div class="marine-compact-stat">

            <div class="compact-stat-heading">

                <span style="color:{color}">
                    {icon}
                </span>

                {label}

            </div>

            <div class="compact-stat-value">
                {value}
            </div>

        </div>
    """)


# =========================================
# DISPLAY CALL CARD
# =========================================

def display_call(task, historical=False):

    title = task.get("title", "Untitled Task")
    name = task.get("name", "Unknown")

    status = communication_status(task)

    task_status = task.get("status", "pending")

    priority = task.get("priority", "medium")

    colors = {
        "not_informed": "#D97706",
        "calling": "#0891B2",
        "informed": "#10B981",
        "call_finished": "#10B981",
        "awaiting_analysis": "#8B5CF6",
        "failed": "#EF4444",
        "no_answer": "#EF4444",
        "scheduled": "#0891B2",
        "retry_scheduled": "#D97706",
        "followup_scheduled": "#8B5CF6",
        "analyzing": "#8B5CF6",
        "verification_required": "#D97706",
        "opted_out": "#64748B",
        "cancelled": "#64748B",
        "declined": "#EF4444"
    }

    color = colors.get(status, "#64748B")

    with st.container(border=True):

        left, right = st.columns([4, 2])

        with left:

            st.markdown(f"**{title}**")

            st.caption(
                f"Assigned to: {contact_label(task)}"
            )

        with right:

            st.html(f"""
                <span style="
                    color:{color};
                    background:{color}18;
                    padding:5px 12px;
                    border-radius:20px;
                    font-size:12px;
                    font-weight:600;
                ">
                    {escape(status.replace('_', ' ').title())}
                </span>
            """)

        st.write(task.get("description", ""))

        st.html(f"""
            <div style="
                display:flex;
                flex-wrap:wrap;
                gap:20px;
                font-size:12px;
                color:var(--marine-muted);
                margin-bottom:8px;
            ">

                <span>
                    Task Status:
                    <strong>
                        {escape(str(task_status).replace('_', ' ').title())}
                    </strong>
                </span>

                <span>
                    Priority:
                    <strong>
                        {escape(str(priority).title())}
                    </strong>
                </span>

                <span>
                    Deadline:
                    <strong>
                        {escape(format_date(task.get('deadline')))}
                    </strong>
                </span>

            </div>
        """)

        if task.get("next_call_at"):

            st.caption(
                "Next call: "
                + format_date(task["next_call_at"])
            )

        if task.get("called_at"):

            st.caption(
                "Last called: "
                + format_date(task["called_at"])
            )

        if task.get("expected_completion_at"):
            st.caption("Expected completion: " + format_date(task["expected_completion_at"]))
            expected, deadline = task.get("expected_completion_at"), task.get("deadline")
            if not historical and task_status in ("pending", "assigned", "in_progress") and isinstance(expected, datetime) and isinstance(deadline, datetime):
                if deadline < now_ist():
                    st.warning("Deadline overdue")
                elif expected > deadline:
                    st.warning("Delay risk: expected completion exceeds deadline")
                else:
                    st.caption("Deadline health: On track (reported commitment)")
        if task.get("followup_consent") is True and task.get("followup_at"):
            st.caption("Agreed follow-up: " + format_date(task["followup_at"]))
        if task.get("analysis_outcome"):
            st.caption("AI outcome: " + str(task["analysis_outcome"]).replace("_", " ").title())

        if task.get("completion_source") == "assignee_reported":
            st.caption("Completion reported by assignee; not independently verified.")

        if task.get("retry_count") is not None:

            st.caption(
                f"Retry attempts: {task['retry_count']}"
            )

        if task.get("error"):

            st.warning(str(task["error"]))

        if task.get("call_summary"):

            with st.expander("AI Call Summary"):

                st.write(task["call_summary"])

        transcript = task.get("transcript") or []

        if transcript:

            with st.expander(
                "View Conversation Transcript"
            ):

                for message in transcript:

                    role = message.get("role", "unknown")

                    content = message.get("message") or ""

                    if role in ["agent", "assistant"]:

                        with st.chat_message(
                            "assistant",
                            avatar=":material/smart_toy:"
                        ):

                            st.write(content)

                    else:

                        with st.chat_message(
                            "user",
                            avatar=":material/person:"
                        ):

                            st.write(content)


# =========================================
# MANUAL FOLLOW-UP REVIEW AND AUTHORIZATION
# =========================================

OPEN_FOLLOWUP_STATUSES = ("pending", "assigned", "in_progress")
REVIEWABLE_COMMUNICATION_STATUSES = ("verification_required", "informed")
BLOCKED_FOLLOWUP_OUTCOMES = ("opt_out", "opted_out", "declined", "completed")


def followup_review_blocker(task):
    """Only a finished conversation on an open task may be re-authorized."""
    if task.get("action") != "call" or task.get("communication_status") not in REVIEWABLE_COMMUNICATION_STATUSES:
        return "This call is not eligible for a new follow-up review."
    if task.get("status") not in OPEN_FOLLOWUP_STATUSES or task.get("analysis_outcome") in BLOCKED_FOLLOWUP_OUTCOMES:
        return "Completed, declined and opted-out tasks cannot be scheduled for follow-up."
    if not task.get("employee_id") or task.get("contact_record_id") is None:
        return "Verify the employee in Delegate Tasks → Task Library before scheduling."
    if task.get("auto_call_enabled") or task.get("next_call_at"):
        return "An automatic call may already be authorized or planned. Review its status first."
    if not task.get("called_at"):
        return "No previous call is recorded. This task is not eligible for a follow-up."

    conversation_id = task.get("conversation_id")
    last_analyzed = task.get("last_analyzed_conversation_id")
    transcript = task.get("transcript") or []
    prior_recipient_turn = any(
        isinstance(turn, dict) and turn.get("role") == "user"
        and str(turn.get("message") or "").strip() for turn in transcript
    )
    error = str(task.get("error") or "").lower()
    if any(reason in error for reason in (
        "provider outcome unresolved", "verify provider before retrying",
        "interrupted operation", "call outcome uncertain",
    )):
        return "The previous provider call or analysis is unresolved. Verify its final outcome before authorizing any new follow-up."

    # A current-conversation analysis is strong evidence the previous call
    # finished. The second branch supports legacy analyzed records.
    analyzed_current = bool(conversation_id and last_analyzed == conversation_id)
    legacy_analyzed = bool(
        (not last_analyzed or not conversation_id)
        and task.get("analysis_outcome") in ("acknowledged", "in_progress", "callback_requested", "unclear")
        and task.get("call_summary")
        and (task.get("call_ended_at") or prior_recipient_turn)
    )
    if not (analyzed_current or legacy_analyzed):
        return "No confirmed finished and analyzed conversation is available. Review the previous call before scheduling another."
    return None


def followup_contact(task):
    """Resolve the immutable contact link and honor both current and legacy opt-outs."""
    contact = resolve_task_contact(contacts_collection, task)
    if not contact:
        raise ValueError("The assigned contact is missing or its Employee ID needs verification.")
    if contact.get("call_opt_out"):
        raise ValueError("This recipient has opted out of AI calls.")
    names = list({normalize_name(task.get("name")), normalize_name(contact.get("name"))} - {""})
    opt_out = tasks_collection.find_one({
        "communication_status": "opted_out",
        "$or": [
            {"employee_id": task["employee_id"]},
            {"employee_id": {"$in": [None, ""]}, "name": {"$in": names}},
        ],
    })
    if opt_out:
        raise ValueError("This recipient has an existing call opt-out.")
    phone = normalize_phone(get_phone(contact))
    return contact, phone


def validate_review_followup_time(value):
    if not isinstance(value, datetime):
        raise ValueError("Choose a valid follow-up date and time.")
    if value <= now_ist():
        raise ValueError("The follow-up time must be in the future.")
    if next_allowed_time(value) != value:
        raise ValueError("Choose a follow-up time between 9 AM and before 8 PM (IST).")
    return value


def followup_review_guard(task):
    """Reject stale approvals and repeated scheduling of the same task."""
    return {
        "_id": task["_id"],
        "action": "call",
        "communication_status": task.get("communication_status"),
        "status": task.get("status"),
        "auto_call_enabled": {"$ne": True},
        **{field: task.get(field) for field in (
            "employee_id", "contact_record_id", "conversation_id",
            "called_at", "call_ended_at", "last_analyzed_conversation_id",
            "analysis_outcome", "next_call_at", "error", "followup_at", "followup_consent",
            "title", "description",
        )},
    }


def schedule_reviewed_followup(task, expected_phone, callback_at, consent, authorization):
    """Schedule only; the live scheduler handles the eventual outbound call."""
    if consent is not True or authorization is not True:
        raise ValueError("Confirm recipient consent for the exact time and authorize the automatic follow-up.")
    callback_at = validate_review_followup_time(callback_at)
    blocker = followup_review_blocker(task)
    if blocker:
        raise ValueError(blocker)
    guard = followup_review_guard(task)
    latest = tasks_collection.find_one(guard)
    if not latest:
        raise ValueError("The task changed after review. Open the review again before scheduling.")
    blocker = followup_review_blocker(latest)
    if blocker:
        raise ValueError(blocker)
    _, current_phone = followup_contact(latest)
    if current_phone != expected_phone:
        raise ValueError("The contact's phone changed during review. Reopen the review and confirm the recipient again.")

    reviewed_at = now_ist()
    if callback_at <= reviewed_at:
        raise ValueError("The chosen time is no longer in the future. Choose a new time.")
    review = {
        "reviewed_at": reviewed_at,
        "employee_id": latest["employee_id"],
        "previous_followup_at": latest.get("followup_at"),
        "previous_followup_consent": latest.get("followup_consent"),
        "previous_error": latest.get("error"),
        "previous_conversation_id": latest.get("conversation_id"),
        "scheduled_at": callback_at,
        "recipient_consent_confirmed": True,
        "auto_call_authorized": True,
    }
    result = tasks_collection.update_one(
        guard,
        {
            "$set": {
                "communication_status": "followup_scheduled",
                "next_call_at": callback_at,
                "followup_at": callback_at,
                "followup_consent": True,
                "auto_call_enabled": True,
                "call_type": "followup",
                "retry_count": 0,
                "error": None,
            },
            "$push": {"followup_review_history": review},
        },
    )
    if not result.modified_count:
        raise ValueError("The task changed during scheduling. Review the queue before trying again.")
    return callback_at


def render_followup_review(task):
    if communication_status(task) not in REVIEWABLE_COMMUNICATION_STATUSES:
        return

    record_key = str(task["_id"])
    review_key = "marine_followup_review"
    blocker = followup_review_blocker(task)
    if blocker:
        st.caption(blocker)
        return

    if st.button("Review & Schedule Follow-up", icon=":material/event_repeat:",
                 width="stretch", key=f"review_followup_{record_key}"):
        st.session_state.pop(review_key, None)
        try:
            contact, phone = followup_contact(task)
        except ValueError as error:
            st.warning(str(error))
        except Exception:
            st.error("Unable to verify the recipient. Check the contact directory before retrying.")
        else:
            st.session_state[review_key] = {
                "record_key": record_key, "task": dict(task),
                "phone": phone, "label": contact_label(contact),
            }

    review = st.session_state.get(review_key)
    if not review or review["record_key"] != record_key:
        return

    snapshot = review["task"]
    now = now_ist()
    previous = snapshot.get("followup_at")
    if (isinstance(previous, datetime) and previous > now
            and next_allowed_time(previous) == previous):
        default_time = previous
    else:
        default_time = datetime.combine(now.date() + timedelta(days=1), time(10, 0))

    with st.container(border=True):
        st.markdown("**Review and authorize follow-up**")
        st.caption(f"Recipient: {review['label']} · {review['phone']}")
        if previous:
            st.caption("Previously agreed time: " + format_date(previous))
        st.info("Choose a time the recipient has explicitly agreed to. A previous agreement is not consent for a different time.")
        with st.form(f"review_followup_form_{record_key}"):
            date_col, time_col = st.columns(2)
            day = date_col.date_input("Follow-up date", value=default_time.date(), min_value=now.date())
            at = time_col.time_input("Follow-up time (IST)", value=default_time.time().replace(second=0, microsecond=0), step=60)
            consent = st.checkbox("I confirm the recipient explicitly agreed to receive an AI follow-up call at this exact date and time.")
            authorization = st.checkbox("I authorize this scheduled call, up to two missed-call retries and subsequent explicitly agreed follow-ups.")
            st.caption("Scheduling does not call immediately. The live scheduler must be running at the agreed time.")
            schedule_col, cancel_col = st.columns(2)
            schedule = schedule_col.form_submit_button("Schedule follow-up", type="primary", use_container_width=True)
            cancel = cancel_col.form_submit_button("Cancel", use_container_width=True)
        if cancel:
            st.session_state.pop(review_key, None)
            st.rerun()
        if schedule:
            try:
                if day is None or at is None:
                    raise ValueError("Choose a follow-up date and time.")
                scheduled_at = schedule_reviewed_followup(
                    snapshot, review["phone"], datetime.combine(day, at), consent, authorization
                )
            except ValueError as error:
                st.warning(str(error))
            except Exception:
                st.error("Unable to schedule the follow-up. Check Upcoming Calls before retrying.")
            else:
                st.session_state["marine_review_followup_notice"] = (
                    "Follow-up scheduled for " + format_date(scheduled_at)
                    + ". Review it in Upcoming Calls."
                )
                st.session_state.pop(review_key, None)
                st.rerun()


# =========================================
# SELECTION FUNCTIONS
# =========================================

def reset_confirmation():

    st.session_state["confirm_selected_calls"] = False


def select_all_tasks(task_ids):

    for task_id in task_ids:

        st.session_state[
            f"select_call_{task_id}"
        ] = True

    reset_confirmation()


def clear_selection(task_ids):

    for task_id in task_ids:

        st.session_state[
            f"select_call_{task_id}"
        ] = False

    reset_confirmation()


# =========================================
# CALL QUEUE
# =========================================

def render_call_queue(tasks):

    st.subheader("Call Operations")

    st.caption(
        "Select the tasks you want Marine to communicate."
    )

    eligible = [
        task for task in tasks
        if is_eligible(task)
    ]

    eligible_ids = [
        str(task["_id"])
        for task in eligible
    ]

    if st.session_state.get("clear_calls_after_run"):

        clear_selection(eligible_ids)

        st.session_state[
            "clear_calls_after_run"
        ] = False

    previous_ids = st.session_state.get(
        "previous_eligible_ids", []
    )

    if set(previous_ids) != set(eligible_ids):

        reset_confirmation()

        st.session_state[
            "previous_eligible_ids"
        ] = eligible_ids

    # Search and filter

    left, right = st.columns([2, 1])

    search = left.text_input(
        "Search Calls",
        placeholder="Search by task or contact...",
        key="call_queue_search",
        on_change=reset_confirmation
    )

    status_filter = right.selectbox(

        "Filter by Status",

        [
            "All",
            "Pending",
            "Calling",
            "Awaiting Analysis",
            "Analyzing",
            "Needs Review",
            "Failed"
        ],

        key="call_queue_filter",

        on_change=reset_confirmation
    )

    queue = [

        task for task in tasks

        if (
            is_eligible(task)

            or communication_status(task) in [
                "calling",
                "awaiting_analysis",
                "analyzing",
                "verification_required",
                "failed", "no_answer"
            ]
        )
    ]

    if status_filter != "All":

        filter_map = {
            "Pending": "not_informed",
            "Calling": "calling",
            "Awaiting Analysis": "awaiting_analysis",
            "Analyzing": "analyzing",
            "Needs Review": "verification_required",
            "Failed": "failed"
        }

        queue = [

            task for task in queue

            if communication_status(task) == filter_map[status_filter]
            or (status_filter == "Failed" and communication_status(task) == "no_answer")
        ]

    if search:

        queue = [
            task for task in queue
            if matches_search(task, search)
        ]

    visible_eligible_ids = [

        str(task["_id"])

        for task in queue

        if is_eligible(task)
    ]

    # Selection toolbar

    with st.container(border=True):

        st.markdown("**Select Calls**")

        st.caption(
            f"{len(eligible)} tasks available "
            "for manual calling."
        )

        a, b = st.columns(2)

        a.button(

            "Select All Visible",

            icon=":material/checklist:",

            width="stretch",

            on_click=select_all_tasks,

            args=(visible_eligible_ids,),

            disabled=not visible_eligible_ids
        )

        b.button(

            "Clear Selection",

            icon=":material/deselect:",

            width="stretch",

            on_click=clear_selection,

            args=(eligible_ids,)
        )

        selected_ids = [

            task_id

            for task_id in visible_eligible_ids

            if st.session_state.get(
                f"select_call_{task_id}", False
            )
        ]

        previous_selection = st.session_state.get(
            "previous_selected_call_ids", []
        )

        if set(previous_selection) != set(selected_ids):

            reset_confirmation()

            st.session_state[
                "previous_selected_call_ids"
            ] = selected_ids

        st.html(f"""
            <div style="
                padding:14px 16px;
                border-radius:12px;
                background:light-dark(#E6F5F7,#153B49);
                margin:8px 0;
            ">

                <strong style="color:var(--ocean)">
                    {len(selected_ids)} calls selected
                </strong>

                <div style="
                    color:var(--marine-muted);
                    font-size:12px;
                    margin-top:4px;
                ">
                    Only selected and visible tasks
                    will receive calls.
                </div>

            </div>
        """)

        confirm = st.checkbox(

            "I confirm the selected recipients have agreed to receive AI calls "
            "and authorize Marine to initiate these calls.",

            key="confirm_selected_calls",

            disabled=not selected_ids
        )

        left, right = st.columns(2)

        with left:

            if st.button(

                "Start Selected Calls",

                icon=":material/call:",

                type="primary",

                width="stretch",

                disabled=(
                    not confirm
                    or not selected_ids
                )
            ):

                with st.spinner(
                    "Marine is initiating selected calls..."
                ):

                    try:

                        result = execute_pending_calls(
                            selected_ids
                        )

                    except Exception:

                        result = [
                            "Operation interrupted. "
                            "Refresh call status before retrying."
                        ]

                st.session_state[
                    "marine_call_results"
                ] = result

                st.session_state[
                    "clear_calls_after_run"
                ] = True

                st.rerun()

        with right:

            if st.button(

                "Refresh Status",

                icon=":material/refresh:",

                width="stretch"
            ):

                with st.spinner(
                    "Checking conversation status..."
                ):

                    try:

                        result = fetch_conversation_status()

                    except Exception:

                        result = [
                            "Unable to refresh call status."
                        ]

                st.session_state[
                    "marine_call_results"
                ] = result

                st.session_state[
                    "clear_calls_after_run"
                ] = True

                st.rerun()

        if "marine_call_results" in st.session_state:

            with st.expander(
                "Latest Operation Results",
                expanded=True
            ):

                for line in st.session_state[
                    "marine_call_results"
                ]:

                    st.write(line)

    # Individual task selection

    st.subheader("Pending & Active Calls")

    if st.session_state.get("marine_review_followup_notice"):
        st.success(st.session_state.pop("marine_review_followup_notice"))

    st.caption(f"{len(queue)} calls found")

    if not queue:

        st.info("No matching calls in the queue.")

    for task in queue:

        task_id = str(task["_id"])

        if is_eligible(task):

            st.checkbox(

                f"Select: {task.get('title', 'Untitled')}",

                key=f"select_call_{task_id}",

                on_change=reset_confirmation
            )

        display_call(task)
        render_followup_review(task)


# =========================================
# UPCOMING CALLS
# =========================================

def render_upcoming_calls(tasks):

    st.subheader("Upcoming Calls")
    if st.session_state.get("marine_schedule_notice"):
        st.info(st.session_state.pop("marine_schedule_notice"))

    st.caption(
        "View planned notification calls, retries "
        "and follow-up conversations."
    )

    scheduled = [

        task for task in tasks

        if isinstance(
            task.get("next_call_at"),
            datetime
        )

        and task.get("status") != "completed"

        and communication_status(task) in ["scheduled", "retry_scheduled", "followup_scheduled", "not_informed"]
    ]

    scheduled.sort(
        key=lambda task: task["next_call_at"]
    )

    st.metric(
        "Planned Calls",
        len(scheduled)
    )

    if not scheduled:

        st.info("No upcoming calls scheduled.")

        return

    for task in scheduled:

        if task.get("auto_call_enabled"):

            st.caption("Automatic calling authorized")
            reviews = task.get("followup_review_history") or []
            if (communication_status(task) == "followup_scheduled"
                    and reviews and reviews[-1].get("scheduled_at") == task.get("next_call_at")
                    and (not task.get("analyzed_at") or reviews[-1].get("reviewed_at") >= task.get("analyzed_at"))):
                st.caption("Follow-up authorized through manual review.")

        else:

            st.caption(
                "Planned timing — automatic calling "
                "not yet authorized"
            )

        display_call(task)
        st.caption("Call purpose: " + str(task.get("call_type", "notify")).title())
        if st.button("Cancel planned call", key=f"cancel_call_{task['_id']}"):
            result = tasks_collection.update_one(
                {"_id": task["_id"], "status": {"$in": ["pending", "assigned", "in_progress"]},
                 "next_call_at": task["next_call_at"],
                 "communication_status": {"$in": ["scheduled", "retry_scheduled", "followup_scheduled", "not_informed"]}},
                {"$set": {"auto_call_enabled": False, "next_call_at": None,
                          "communication_status": "cancelled"}}
            )
            st.session_state["marine_schedule_notice"] = "Planned call cancelled." if result.modified_count else "Call changed; refresh and review."
            st.rerun()

    st.caption("Automatic execution requires the local live scheduler. Keep live mode disabled until backend checks are complete.")


# =========================================
# CONVERSATION HISTORY
# =========================================

def render_history(tasks):

    st.subheader("Conversation History")

    st.caption(
        "Review previous calls, transcripts "
        "and communication outcomes."
    )

    search = st.text_input(

        "Search conversation history",

        placeholder="Search by task or contact...",

        key="call_history_search"
    )

    history_filter = st.selectbox(

        "Filter Conversations",

        [
            "All",
            "Finished",
            "Informed",
            "Awaiting Analysis",
            "Analyzing",
            "Needs Review",
            "Failed"
        ],

        key="call_history_filter"
    )

    history = []
    for task in tasks:
        saved = task.get("call_history") or []
        seen = set()
        for entry in saved:
            # Prefer the corrected current record for its own conversation.
            if entry.get("conversation_id") and entry.get("conversation_id") == task.get("conversation_id"):
                if entry["conversation_id"] not in seen:
                    history.append(task)
                    seen.add(entry["conversation_id"])
                continue
            record = {k: task.get(k) for k in ("title", "name", "employee_id", "description", "priority")}
            record.update(entry)
            record["next_call_at"] = None
            record["followup_at"] = entry.get("followup_at") if entry.get("followup_consent") is True else None
            record["status"] = entry.get("task_status", "unknown")
            record["call_summary"] = entry.get("summary", "")
            record["analysis_outcome"] = entry.get("outcome")
            record["error"] = None
            record["retry_count"] = entry.get("retry_count")
            record["completion_source"] = "assignee_reported" if entry.get("outcome") == "completed" else None
            history.append(record)
            seen.add(entry.get("conversation_id"))
        if (task.get("called_at") or task.get("transcript") or communication_status(task) in ["failed", "verification_required"]) and (not task.get("conversation_id") or task.get("conversation_id") not in seen):
            history.append(task)

    if history_filter != "All":

        filter_map = {
            "Finished": "call_finished",
            "Informed": "informed",
            "Awaiting Analysis": "awaiting_analysis",
            "Analyzing": "analyzing",
            "Needs Review": "verification_required",
            "Failed": "failed"
        }

        history = [

            task for task in history

            if communication_status(task)
            == filter_map[history_filter]
        ]

    if search:

        history = [

            task for task in history

            if matches_search(task, search)
        ]

    history.sort(

        key=lambda task: str(
            task.get("called_at") or ""
        ),

        reverse=True
    )

    st.caption(
        f"{len(history)} conversation records found"
    )

    if not history:

        st.info("No matching conversations found.")

    for task in history:

        display_call(task, historical=True)
        # An informed, still-open task can receive a newly agreed follow-up.
        # Render the controls only for the current task document, never an
        # old historical call record or a verification card in the queue.
        if (communication_status(task) == "informed"
                and any(task is current_task for current_task in tasks)
                and not followup_review_blocker(task)):
            render_followup_review(task)


# =========================================
# MAIN AI CALLS PAGE
# =========================================

def page_calls():

    try:

        tasks = list(
            tasks_collection.find({
                "action": "call"
            })
        )

    except Exception:

        st.error("Unable to load call records.")

        return

    pending = [

        task for task in tasks

        if is_eligible(task)
    ]

    calling = [

        task for task in tasks

        if communication_status(task) == "calling"
    ]

    completed = [

        task for task in tasks

        if communication_status(task) in [
            "call_finished",
            "informed",
            "awaiting_analysis",
            "analyzing",
            "followup_scheduled",
            "opted_out",
            "declined"
        ]
    ]

    failed = [

        task for task in tasks

        if communication_status(task) in [
            "failed",
            "no_answer"
        ]
    ]

    # Page heading

    st.title("AI Calls")

    st.caption(
        "Intelligent communication and automated "
        "voice delegation."
    )

    # Existing hero and animation

    st.html("""
        <div class="marine-hero marine-calls-hero">

            <div class="marine-calls-hero-content">

                <div class="marine-eyebrow">
                    MARINE VOICE INTELLIGENCE
                </div>

                <div class="marine-hero-title">
                    Your tasks. Our voice.
                </div>

                <p class="marine-calls-description">
                    Automate conversations, connect with
                    your team, and manage task communication
                    effortlessly.
                </p>

            </div>

            <div class="marine-voice-visual">

                <div class="marine-voice-ring">

                    <div class="marine-wave">

                        <span></span>
                        <span></span>
                        <span></span>
                        <span></span>
                        <span></span>
                        <span></span>
                        <span></span>

                    </div>

                </div>

            </div>

        </div>
    """)

    st.write("")

    # Statistics

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        call_stat(
            "Ready to Call",
            len(pending),
            "◷",
            "#D97706"
        )

    with c2:

        call_stat(
            "Active Calls",
            len(calling),
            "◉",
            "#0891B2"
        )

    with c3:

        call_stat(
            "Tasks with Finished Calls",
            len(completed),
            "✓",
            "#10B981"
        )

    with c4:

        call_stat(
            "Failed Calls",
            len(failed),
            "×",
            "#EF4444"
        )

    st.write("")

    # Navigation tabs

    queue_tab, upcoming_tab, intelligence_tab, history_tab = st.tabs([

        "Call Queue",

        "Upcoming Calls",

        "AI Call Intelligence",

        "Conversation History"
    ])

    with queue_tab:

        render_call_queue(tasks)

    with upcoming_tab:

        render_upcoming_calls(tasks)

    with intelligence_tab:
        st.subheader("AI Call Intelligence")
        st.caption("Assignee commitments and AI summaries are not independent proof of task completion.")
        analyzed = [task for task in tasks if task.get("call_summary") or any(e.get("summary") for e in (task.get("call_history") or []))]
        st.metric("Tasks with analyzed conversations", len(analyzed))
        if not analyzed:
            st.info("AI summaries will appear after conversations are analyzed.")
        for task in analyzed:
            if task.get("call_summary"):
                display_call(task)
            elif task.get("call_history"):
                entry = next(e for e in reversed(task["call_history"]) if e.get("summary"))
                st.markdown("**" + escape(str(task.get("title", "Untitled"))) + "**")
                st.write(entry.get("summary", ""))
                st.caption("Previous analyzed conversation")

    with history_tab:

        render_history(tasks)