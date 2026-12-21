import streamlit as st

from html import escape
from collections import Counter
from datetime import datetime, timedelta, time
from calleragent import now_ist

from aiagent_tasks import (
    list_tasks,
    agentic_save,
    save_task,
    parse_datetime,
    PRIORITIES
)

from analytics import retrieve_tasks
from database import contacts_collection, tasks_collection
from contact_logic import contact_label


# =========================================
# DATE FORMATTER
# =========================================

def format_date(value):

    if isinstance(value, datetime):

        return value.strftime(
            "%d %b %Y, %I:%M %p"
        )

    return str(value or "Not specified")


# =========================================
# TASK CARD
# =========================================

def display_task_status(task):
    status = str(task.get("status") or "pending").lower()
    if (task.get("action") == "call" and status == "completed"
            and "communication_status" not in task
            and task.get("completion_source") is None):
        return "legacy_finished"
    return status


def display_communication_status(task):
    return str(task.get("communication_status") or {
        "legacy_finished": "call_finished",
        "calling": "calling",
        "failed": "failed",
        "pending": "not_informed"
    }.get(display_task_status(task), "not_recorded"))


def is_overdue(task):
    deadline = task.get("deadline")
    return (isinstance(deadline, datetime)
            and deadline < now_ist()
            and display_task_status(task) in {
                "pending", "assigned", "in_progress", "calling", "failed"
            })


def delay_risk_state(task):
    if display_task_status(task) not in {"pending", "assigned", "in_progress", "calling", "failed"}:
        return "Not applicable"
    deadline = task.get("deadline")
    expected = task.get("expected_completion_at")
    if isinstance(deadline, datetime) and isinstance(expected, datetime):
        return "At risk" if expected > deadline else "On track"
    return "Not yet assessed"


def is_at_risk(task):
    return delay_risk_state(task) == "At risk"


def task_card(task):

    def field(key, default="—"):

        return escape(
            str(task.get(key) or default)
        )

    status = display_task_status(task)

    priority = str(
        task.get("priority") or "medium"
    ).lower()

    communication = display_communication_status(task)

    status_colors = {
        "pending": "#D97706",
        "assigned": "#0891B2",
        "in_progress": "#8B5CF6",
        "completed": "#10B981",
        "calling": "#0891B2",
        "failed": "#EF4444"
    }

    priority_colors = {
        "low": "#10B981",
        "medium": "#D97706",
        "high": "#EF4444"
    }

    status_color = status_colors.get(
        status, "#64748B"
    )

    priority_color = priority_colors.get(
        priority, "#64748B"
    )

    deadline = task.get("deadline")

    overdue = is_overdue(task)

    overdue_label = (
        '<span style="color:#EF4444;'
        'font-weight:600">Overdue</span>'
        if overdue else ""
    )

    risk = delay_risk_state(task)
    risk_color = {
        "At risk": "#EF4444",
        "On track": "var(--teal)",
    }.get(risk, "var(--marine-muted)")
    summary = escape(str(task.get("call_summary") or "No AI conversation summary yet."))
    expected = escape(format_date(task.get("expected_completion_at")))
    followup = escape(format_date(task.get("followup_at")))

    st.html(f"""
    <div class="task-card">

        <div style="
            display:flex;
            justify-content:space-between;
            align-items:center;
            gap:12px;
            flex-wrap:wrap">

            <strong style="font-size:16px">
                {field('title')}
            </strong>

            <span style="
                color:{status_color};
                background:{status_color}18;
                padding:5px 12px;
                border-radius:20px;
                font-size:12px;
                font-weight:600">

                {escape(status.replace('_', ' ').title())}

            </span>

        </div>

        <div style="
            margin:10px 0;
            color:var(--marine-muted);
            overflow-wrap:anywhere">

            {field('description')}

        </div>

        <div style="
            display:flex;
            gap:20px;
            flex-wrap:wrap;
            font-size:12px;
            color:var(--marine-muted)">

            <span>
                Contact:
                <strong>{escape(contact_label(task))}</strong>
            </span>

            <span>
                Channel:
                <strong>{field('action').title()}</strong>
            </span>

            <span>
                Priority:
                <strong style="color:{priority_color}">
                    {escape(priority.title())}
                </strong>
            </span>

        </div>

        <div style="
            display:flex;
            gap:20px;
            flex-wrap:wrap;
            margin-top:12px;
            font-size:12px;
            color:var(--marine-muted)">

            <span>
                Original deadline:
                <strong>
                    {escape(format_date(deadline))}
                </strong>
            </span>

            {overdue_label}

        </div>

        <div style="
            display:flex;
            gap:20px;
            flex-wrap:wrap;
            margin-top:10px;
            font-size:12px;
            color:var(--marine-muted)">

            <span>
                Communication:
                <strong>
                    {escape(communication.replace('_', ' ').title())}
                </strong>
            </span>

            <span>
                Next Call:
                <strong>
                    {escape(format_date(task.get('next_call_at')))}
                </strong>
            </span>

        </div>

        <div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border)">
            <div style="font-size:11px;font-weight:700;letter-spacing:1px;color:var(--teal);margin-bottom:10px">
                MARINE TASK INTELLIGENCE
            </div>
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;font-size:12px;color:var(--marine-muted)">
                <div>Expected completion<div style="font-weight:600;color:var(--marine-text);margin-top:4px">{expected}</div></div>
                <div>Delay risk<div style="font-weight:600;color:{risk_color};margin-top:4px">{escape(risk)}</div></div>
                <div>Agreed follow-up<div style="font-weight:600;color:var(--marine-text);margin-top:4px">{followup}</div></div>
            </div>
            <div style="margin-top:14px;padding:12px;border:1px solid var(--border);border-radius:12px;background:var(--marine-surface)">
                <div style="font-size:12px;font-weight:600;color:var(--ocean);margin-bottom:6px">AI Conversation Summary</div>
                <div style="font-size:13px;color:var(--marine-text);overflow-wrap:anywhere;white-space:pre-wrap">{summary}</div>
            </div>
        </div>
    </div>
    """)


# =========================================
# MANUAL TASK MANAGEMENT
# =========================================

TASK_CALL_LOCKS = ["calling", "scheduled", "retry_scheduled", "followup_scheduled",
                   "awaiting_analysis", "analyzing"]


def task_manage_guard(task, deleting=False):
    """Atomic guard: target one record, protect active/authorized calls."""
    locked = TASK_CALL_LOCKS + (["opted_out"] if deleting else [])
    return {
        "_id": task["_id"],
        "communication_status": {"$nin": locked},
        "status": {"$ne": "calling"},
        "auto_call_enabled": {"$ne": True},
        # Prevent an editor or confirmation from overwriting newer content.
        **{field: task.get(field) for field in (
            "title", "description", "priority", "deadline", "next_call_at",
            "employee_id", "contact_record_id",
        )},
    }


def task_manage_locked(task, deleting=False):
    return (
        task.get("status") == "calling"
        or task.get("communication_status") in TASK_CALL_LOCKS
        or task.get("auto_call_enabled") is True
        or (deleting and task.get("communication_status") == "opted_out")
    )


def task_edit_fields(task, title, description, priority, deadline_text):
    title = title.strip()
    description = description.strip()
    priority = priority.strip().lower()
    if not title or not description:
        raise ValueError("Task title and description are required.")
    if priority not in PRIORITIES:
        raise ValueError("Choose a valid priority.")
    original_deadline = task.get("deadline")
    original_text = original_deadline.isoformat(sep=" ") if isinstance(original_deadline, datetime) else str(original_deadline or "")
    if deadline_text.strip() == original_text:
        deadline = original_deadline  # Keep an unchanged overdue deadline intact.
    else:
        try:
            deadline = parse_datetime(deadline_text.strip())
        except (ValueError, TypeError) as error:
            raise ValueError("Enter the deadline as YYYY-MM-DD HH:MM, or leave it blank.") from error
        if deadline and deadline <= now_ist():
            raise ValueError("A new deadline must be in the future.")
        next_call = task.get("next_call_at")
        if deadline and isinstance(next_call, datetime) and deadline < next_call:
            raise ValueError("The deadline cannot be before the scheduled call.")
    return {"title": title, "description": description, "priority": priority, "deadline": deadline}


def manage_task_card(task):
    record_key = str(task["_id"])
    state_key = "marine_task_manage_action"
    edit_col, delete_col = st.columns(2)
    if edit_col.button("Edit task", icon=":material/edit:", width="stretch",
                       key=f"task_edit_{record_key}"):
        st.session_state[state_key] = (record_key, "edit", dict(task))
    if delete_col.button("Delete task", icon=":material/delete:", width="stretch",
                         key=f"task_delete_{record_key}"):
        st.session_state[state_key] = (record_key, "delete", dict(task))

    action = st.session_state.get(state_key)
    if not action or action[0] != record_key:
        return
    # Use the record as it appeared when the action was opened.
    # MongoDB guards reject any relevant changes made in the meantime.
    latest_task = task
    task = action[2]

    deleting = action[1] == "delete"
    if task_manage_locked(latest_task, deleting=deleting):
        if deleting and latest_task.get("communication_status") == "opted_out":
            st.warning("This task records a recipient's opt-out. Keep it to preserve their calling preference.")
        else:
            st.warning("Wait for active calls/analysis to finish or cancel any scheduled automatic call in AI Calls before changing this task.")
        if st.button("Close", key=f"task_manage_locked_close_{record_key}"):
            st.session_state.pop(state_key, None)
            st.rerun()
        return

    if not deleting:
        with st.form(f"task_edit_form_{record_key}"):
            st.markdown("**Edit task**")
            st.caption(f"Assigned to: {contact_label(task)} · Channel and call authorization remain unchanged.")
            title = st.text_input("Task Title", value=str(task.get("title") or ""))
            description = st.text_area("Task Description", value=str(task.get("description") or ""))
            priority_choices = [p.title() for p in PRIORITIES]
            current_priority = str(task.get("priority") or "medium").title()
            priority = st.selectbox("Priority", priority_choices,
                                    index=priority_choices.index(current_priority) if current_priority in priority_choices else 1)
            deadline = task.get("deadline")
            deadline_value = deadline.isoformat(sep=" ") if isinstance(deadline, datetime) else str(deadline or "")
            deadline_text = st.text_input("Deadline (optional)", value=deadline_value,
                                          placeholder="YYYY-MM-DD HH:MM",
                                          help="Use the local workspace time. Leave blank for no deadline.")
            save_col, cancel_col = st.columns(2)
            save = save_col.form_submit_button("Save changes", type="primary", use_container_width=True)
            cancel = cancel_col.form_submit_button("Cancel", use_container_width=True)
        if cancel:
            st.session_state.pop(state_key, None)
            st.rerun()
        if save:
            try:
                fields = task_edit_fields(task, title, description, priority, deadline_text)
                result = tasks_collection.update_one(task_manage_guard(task), {"$set": fields})
            except ValueError as error:
                st.warning(str(error))
            except Exception:
                st.error("Unable to update the task. Check the library before retrying.")
            else:
                if not result.matched_count:
                    st.warning("This task has changed, started a call or is no longer available. Reopen it.")
                else:
                    st.session_state["marine_task_manage_notice"] = "Task updated successfully."
                    st.session_state.pop(state_key, None)
                    st.rerun()
        return

    with st.container(border=True):
        st.warning(f"Delete '{task.get('title') or 'Untitled'}'? Its stored task details and call history will be removed. This cannot be undone.")
        confirmed = st.checkbox("I confirm deletion of this task.", key=f"task_delete_confirm_{record_key}")
        confirm_col, cancel_col = st.columns(2)
        if cancel_col.button("Cancel", width="stretch", key=f"task_delete_cancel_{record_key}"):
            st.session_state.pop(state_key, None)
            st.rerun()
        if confirm_col.button("Confirm delete", type="primary", disabled=not confirmed,
                              key=f"task_delete_execute_{record_key}", width="stretch"):
            try:
                result = tasks_collection.delete_one(task_manage_guard(task, deleting=True))
            except Exception:
                st.error("Unable to delete the task. Check the library before retrying.")
            else:
                if not result.deleted_count:
                    st.warning("This task has changed, is protected, or no longer exists. Reopen the library.")
                else:
                    st.session_state["marine_task_manage_notice"] = "Task deleted successfully."
                    st.session_state.pop(state_key, None)
                    st.rerun()


# =========================================
# MANUAL TASK CREATION
# =========================================

def manual_task_form():

    if st.session_state.pop("marine_reset_call_authorization", False):
        st.session_state.pop("manual_call_authorization", None)

    def reset_authorization():
        st.session_state["manual_call_authorization"] = False

    st.subheader("Create New Task")

    st.caption(
        "Assign work, set deadlines and plan communication."
    )

    try:

        contacts = list(
            contacts_collection.find({})
            .sort("name", 1)
        )

    except Exception:

        st.error("Unable to load saved contacts.")
        return

    contacts_by_id = {c["employee_id"]: c for c in contacts if c.get("employee_id")}
    if not contacts_by_id:
        st.warning("Please add a contact with an Employee ID before creating a task.")
        return

    with st.container(border=True):

        title = st.text_input(
            "Task Title",
            placeholder="Enter task title",
            on_change=reset_authorization,
                key="manual_task_title"
        )

        description = st.text_area(
            "Task Description",
            placeholder="Describe the assigned work...",
            on_change=reset_authorization,
                key="manual_task_description"
        )

        col1, col2 = st.columns(2)

        with col1:

            employee_id = st.selectbox(
                "Assign To",
                list(contacts_by_id),
                index=None,
                placeholder="Select a contact",
                format_func=lambda value: contact_label(contacts_by_id[value]),
                on_change=reset_authorization,
                key="manual_task_contact"
            )

        with col2:

            priority = st.selectbox(
                "Priority",
                ["Low", "Medium", "High"],
                index=1,
                on_change=reset_authorization,
                key="manual_task_priority"
            )

        st.markdown("#### Deadline")

        col1, col2 = st.columns(2)

        with col1:

            deadline_date = st.date_input(
                "Deadline Date",
                value=(
                    now_ist().date()
                    + timedelta(days=1)
                ),
                min_value=now_ist().date(),
                on_change=reset_authorization,
                key="manual_deadline_date"
            )

        with col2:

            deadline_time = st.time_input(
                "Deadline Time",
                value=time(18, 0),
                on_change=reset_authorization,
                key="manual_deadline_time"
            )

        action = st.selectbox(
            "Communication Channel",
            ["Call", "Message", "Email", "Others"],
            on_change=reset_authorization,
                key="manual_task_action"
        )

        next_call_at = None
        call_mode = None
        authorize_call = False

        if action == "Call":

            st.divider()

            st.markdown("#### Call Preferences")

            call_mode = st.radio(
                "When should Marine call?",
                [
                    "Select and call later",
                    "Call now",
                    "Schedule call"
                ],
                on_change=reset_authorization,
                key="manual_call_mode"
            )

            if call_mode == "Schedule call":

                col1, col2 = st.columns(2)

                with col1:

                    call_date = st.date_input(
                        "Call Date",
                        min_value=now_ist().date(),
                        on_change=reset_authorization,
                        key="manual_call_date"
                    )

                with col2:

                    call_time = st.time_input(
                        "Call Time",
                        value=time(17, 0),
                        on_change=reset_authorization,
                        key="manual_call_time"
                    )

                next_call_at = datetime.combine(
                    call_date,
                    call_time
                )

            elif call_mode == "Call now":

                st.info(
                    "The call will be queued for the next live scheduler cycle "
                    "during calling hours (9 AM to 8 PM)."
                )

            else:

                st.caption(
                    "Select this task from the AI Calls page."
                )

            if call_mode in ("Call now", "Schedule call"):
                st.caption(
                    "The live scheduler must be running. Calls outside "
                    "9 AM–8 PM move to the next permitted time."
                )
                authorize_call = st.checkbox(
                    "I confirm the recipient has agreed to receive AI calls, "
                    "and authorize this call, up to two missed-call retries "
                    "and agreed follow-up calls.",
                    key="manual_call_authorization"
                )
                st.caption("Gemini analyzes finished conversations and can schedule agreed follow-ups when authorized.")

        else:

            st.caption(
                "This channel records the task only. "
                "Automatic delivery is not implemented."
            )

        st.divider()

        if st.button(
            "Create Task",
            icon=":material/add_task:",
            type="primary",
            width="stretch",
            key="manual_create_task"
        ):

            if not title.strip():

                st.error("Please enter a task title.")
                return

            if not description.strip():

                st.error("Please enter a description.")
                return

            if not employee_id:

                st.error("Please select a contact.")
                return

            deadline = datetime.combine(
                deadline_date,
                deadline_time
            )

            automatic = action == "Call" and call_mode in (
                "Call now", "Schedule call"
            )
            if automatic and not authorize_call:
                st.error("Please confirm call authorization before saving.")
                return

            task = {

                "title": title,

                "description": description,

                "employee_id": employee_id,

                "action": action.lower(),

                "priority": priority.lower(),

                "deadline": deadline,

                "next_call_at": next_call_at
            }

            try:

                result = save_task(
                    task,
                    authorize_call=automatic and authorize_call,
                    call_now=automatic and call_mode == "Call now"
                )

                if result.strip().startswith(
                    "**Task Saved Successfully**"
                ):

                    st.session_state[
                        "marine_task_notice"
                    ] = result

                    st.session_state["marine_reset_call_authorization"] = True
                    st.rerun()

                else:

                    st.error(result)

            except Exception:

                st.error(
                    "Unable to save the task. Check the "
                    "Task Library before retrying."
                )


# =========================================
# AI TASK ASSISTANT
# =========================================

def render_assistant():

    with st.container(
        border=True,
        key="marine_task_assistant"
    ):

        left, right = st.columns(
            [4, 1],
            vertical_alignment="center"
        )

        left.subheader("Task Delegation Assistant")

        if right.button(
            "Clear chat",
            icon=":material/delete_sweep:",
            key="marine_clear_task_chat"
        ):

            st.session_state.task_messages = []
            st.rerun()

        if not st.session_state.task_messages:

            st.html("""
            <div class="ai-welcome"
                 style="padding:24px 12px">

                <div class="ai-orb"
                     style="font-size:36px">
                    ✦
                </div>

                <div class="ai-welcome-title">
                    What would you like to delegate?
                </div>

                <div class="ai-welcome-description">
                    Create tasks using natural language.
                    Include the assignee, deadline,
                    priority and communication channel.
                </div>

            </div>
            """)

        a, b = st.columns(2)

        prompt = None
        direct_status = None

        if a.button(
            "Show all tasks",
            icon=":material/list:",
            width="stretch",
            key="marine_show_tasks"
        ):

            prompt = "Show all tasks"
            direct_status = "all"

        if b.button(
            "View pending tasks",
            icon=":material/schedule:",
            width="stretch",
            key="marine_pending_tasks"
        ):

            prompt = "Show pending tasks"
            direct_status = "pending"

        st.caption(
            "Example: Assign Rahul to prepare a report "
            "by tomorrow at 6 PM with high priority."
        )

        with st.container(
            height=320
            if st.session_state.task_messages
            else "content",
            border=False
        ):

            for message in st.session_state.task_messages:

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

        typed = st.chat_input(
            "Describe a task to delegate...",
            key="task_chat"
        )

        if typed:

            direct_status = None

        prompt = typed or prompt

        if prompt:

            st.session_state.task_messages.append({

                "role": "user",

                "content": prompt
            })

            with st.spinner(
                "Marine is processing your request..."
            ):

                try:

                    if direct_status is not None:

                        result = list_tasks(
                            status=direct_status
                        )

                    else:

                        result = agentic_save(

                            input_list=[{

                                "role": "user",

                                "content": prompt
                            }]
                        )

                    if isinstance(result, tuple):

                        result = "".join(
                            map(str, result)
                        )

                    result = str(
                        result or "No response received."
                    )

                except Exception as exc:

                    if getattr(exc, "code", None) == 503:

                        result = (
                            "Gemini is temporarily busy. "
                            "Please try again later."
                        )

                    else:

                        result = (
                            "Unable to complete the request. "
                            "Check the Task Library before retrying."
                        )

            st.session_state.task_messages.append({

                "role": "assistant",

                "content": result
            })

            st.rerun()

        st.caption(
            "Powered by Marine Intelligence · Gemini AI"
        )


# =========================================
# TASK LIBRARY
# =========================================

def render_library(tasks):

    st.subheader("Task Library")

    if st.session_state.get("marine_task_manage_notice"):
        st.success(st.session_state.pop("marine_task_manage_notice"))

    st.caption(
        "Search, filter and monitor your saved tasks."
    )

    a, b, c = st.columns([2, 1, 1])

    query = a.text_input(
        "Search tasks",
        placeholder="Title, contact or description",
        key="marine_task_search"
    ).strip().casefold()

    status = b.selectbox(

        "Status",

        [
            "All",
            "Pending",
            "Assigned",
            "In Progress",
            "Completed",
            "Legacy Finished",
            "Calling",
            "Failed",
            "Overdue",
            "At Risk"
        ],

        key="marine_task_status"
    )

    action = c.selectbox(

        "Channel",

        [
            "All",
            "Call",
            "Message",
            "Email",
            "Others"
        ],

        key="marine_task_action"
    )

    if tasks is None:
        return

    filtered = []

    for task in tasks:

        task_status = display_task_status(task)

        deadline = task.get("deadline")

        if status == "Overdue":

            if not is_overdue(task):

                continue

        elif status == "At Risk":

            if not is_at_risk(task):
                continue

        elif status != "All":

            if task_status != status.lower().replace(" ", "_"):

                continue

        if action != "All":

            if str(task.get("action", "")).lower() not in ({"other", "others"} if action == "Others" else {action.lower()}):

                continue

        search_text = " ".join(

            str(task.get(key, ""))

            for key in [
                "title",
                "description",
                "name",
                "employee_id"
            ]

        ).casefold()

        if query and query not in search_text:

            continue

        filtered.append(task)

    st.caption(
        f"{len(filtered)} of {len(tasks)} tasks"
    )

    if not filtered:

        st.info("No matching tasks found.")

    registered = None
    for task in filtered:

        task_card(task)
        manage_task_card(task)
        if (not task.get("employee_id")
                and display_task_status(task) not in ("completed", "legacy_finished", "calling")
                and task.get("communication_status") not in ("calling", "analyzing", "awaiting_analysis", "opted_out")):
            with st.expander("Verify employee for this existing task"):
                st.caption("Select the actual assignee before making another call. This will not authorize automatic calls.")
                if registered is None:
                    try:
                        registered = {c["employee_id"]: c for c in contacts_collection.find({"employee_id": {"$type": "string", "$ne": ""}})}
                    except Exception:
                        st.error("Unable to load contacts.")
                        registered = {}
                selected_id = st.selectbox("Employee ID", list(registered),
                    format_func=lambda value: contact_label(registered[value]), index=None,
                    key=f"legacy_task_employee_{task['_id']}")
                confirmed = st.checkbox("I verified this is the original assignee.",
                    key=f"legacy_task_confirm_{task['_id']}")
                if st.button("Link verified employee", disabled=not selected_id or not confirmed,
                             key=f"legacy_task_link_{task['_id']}"):
                    contact = registered[selected_id]
                    guard = {"_id": task["_id"], "communication_status": {"$nin": ["calling", "analyzing", "awaiting_analysis", "opted_out"]},
                             "status": {"$nin": ["calling", "completed"]},
                             "$or": [{"employee_id": {"$exists": False}}, {"employee_id": None}, {"employee_id": ""}]}
                    fields = {"employee_id": selected_id, "contact_record_id": contact["_id"], "name": contact["name"],
                              "auto_call_enabled": False, "next_call_at": None}
                    # Existing in-progress/finished communication history is preserved.
                    if task.get("communication_status") in (None, "scheduled", "verification_required", "retry_scheduled", "followup_scheduled"):
                        fields["communication_status"] = "not_informed" if not task.get("called_at") else "verification_required"
                    result = tasks_collection.update_one(guard, {"$set": fields})
                    if result.modified_count:
                        st.rerun()
                    else:
                        st.warning("Task is already linked or cannot be changed in its current communication state.")

    st.caption(
        "Use Edit task or Delete task on a record to make manual changes. "
        "The AI Task Assistant remains available."
    )


# =========================================
# MAIN PAGE
# =========================================

def page_tasks():

    if "task_messages" not in st.session_state:

        st.session_state.task_messages = []

    st.html("""
    <style>

    .st-key-marine_task_assistant {
        background:var(--marine-surface) !important;
        border-radius:18px !important;
    }

    .st-key-marine_task_assistant
    [data-testid="stChatInput"] {
        border:1px solid var(--border);
        border-radius:14px;
    }

    .st-key-marine_task_assistant
    [data-testid="stChatMessageAvatarUser"] {
        background:#0E7490 !important;
        color:white !important;
    }

    .st-key-marine_task_assistant
    [data-testid="stChatMessageAvatarAssistant"] {
        background:#0D9488 !important;
        color:white !important;
    }

    .st-key-marine_task_workspace .task-card {
        padding:18px 20px !important;
        margin-bottom:6px !important;
    }

    .st-key-marine_task_workspace [role="tab"] {
        font-weight:600;
        padding:8px 16px;
    }

    </style>
    """)

    with st.container(key="marine_task_workspace"):

        st.html("""
        <div class="workspace-header">

            <div>
                <div class="workspace-title">
                    Delegate Tasks
                </div>

                <div class="workspace-subtitle">
                    Turn your instructions into action.
                </div>
            </div>

        </div>

        <div class="marine-hero"
             style="min-height:180px">

            <div class="marine-hero-content">

                <div class="marine-eyebrow">
                    MARINE TASK INTELLIGENCE
                </div>

                <div class="marine-hero-title">
                    You delegate.
                    <span>We handle it.</span>
                </div>

                <div class="marine-hero-description">
                    Create, organise and manage your
                    tasks intelligently.
                </div>

            </div>

        </div>
        """)

        try:

            tasks = list(retrieve_tasks({}))

            counts = Counter(

                display_task_status(task)

                for task in tasks
            )

            labels = [
                "Total Tasks",
                "Pending",
                "Assigned",
                "In Progress",
                "Completed"
            ]

            values = [
                len(tasks),
                counts["pending"],
                counts["assigned"],
                counts["in_progress"],
                counts["completed"]
            ]

            for col, label, value in zip(
                st.columns(5),
                labels,
                values
            ):

                col.metric(label, value)

            st.caption(f"Legacy finished calls: {counts['legacy_finished']} · Overdue tasks: {sum(is_overdue(task) for task in tasks)} · At risk: {sum(is_at_risk(task) for task in tasks)}")

        except Exception:

            tasks = None

            st.error(
                "Unable to load tasks. "
                "Check your database connection."
            )

        if "marine_task_notice" in st.session_state:

            st.success("Task created successfully.")

            with st.expander("View saved task details"):

                st.markdown(
                    st.session_state.pop(
                        "marine_task_notice"
                    )
                )

        assistant, create, library = st.tabs([

            "AI Task Assistant",

            "Create Task",

            "Task Library"
        ])

        with assistant:

            render_assistant()

        with create:

            manual_task_form()

        with library:

            render_library(tasks)