from database import tasks_collection, contacts_collection
from contact_store import resolve_assignee
from contact_logic import contact_label
from analytics import retrieve_tasks
from config import gemini_client, GEMINI_MODEL
from google.genai import types
from datetime import datetime, timedelta
from calleragent import next_allowed_time, now_ist
from zoneinfo import ZoneInfo


# =========================================
# TASK SETTINGS
# =========================================

TASK_STATUSES = [
    "pending",
    "assigned",
    "in_progress",
    "completed"
]

PRIORITIES = ["low", "medium", "high"]

ACTIONS = ["call", "message", "email", "others"]


# =========================================
# DATE AND TIME CONVERSION
# =========================================

def parse_datetime(value):

    if not value:
        return None

    if isinstance(value, datetime):
        result = value
    else:
        result = datetime.fromisoformat(value)

    if result.tzinfo is not None:
        result = result.astimezone(
            ZoneInfo("Asia/Kolkata")
        ).replace(tzinfo=None)

    return result


# =========================================
# SAVE TASK
# =========================================

def save_task(task, *, authorize_call=False, call_now=False):

    title = str(task.get("title", "")).strip()
    description = str(task.get("description", "")).strip()
    name = str(task.get("name") or "").strip().lower()
    action = str(task.get("action", "call")).lower()
    priority = str(task.get("priority", "medium")).lower()

    if not title or not description:
        return "Please provide all required task details."

    try:
        contact = resolve_assignee(contacts_collection, employee_id=task.get("employee_id"), name=name)
    except ValueError as error:
        return str(error)
    name = contact["name"]
    employee_id = contact["employee_id"]

    if action not in ACTIONS:
        return "Invalid action."

    if priority not in PRIORITIES:
        return "Invalid priority."

    now = now_ist()

    try:

        deadline = parse_datetime(task.get("deadline"))

        next_call_at = parse_datetime(
            task.get("next_call_at")
        )

    except (ValueError, TypeError):

        return "Invalid deadline or call date and time."

    if deadline and deadline <= now:
        return "The deadline must be in the future."

    if authorize_call is True:
        if action != "call":
            return "Automatic calling is only available for call tasks."
        if call_now is True:
            next_call_at = now
        elif not next_call_at or next_call_at < now:
            return "Please select a future call time."
        next_call_at = next_allowed_time(next_call_at)
    elif call_now:
        return "Please authorize automatic calling first."

    authorized = authorize_call is True and action == "call"

    if next_call_at and next_call_at < now:
        return "The scheduled call time cannot be in the past."

    if deadline and next_call_at and next_call_at > deadline:
        return "The notification call must be before the deadline."

    if action != "call":
        next_call_at = None

    document = {

        "title": title,

        "description": description,

        "name": name,

        "employee_id": employee_id,

        "contact_record_id": contact["_id"],

        "action": action,

        "priority": priority,

        "deadline": deadline,

        "status": "pending",

        "communication_status": "scheduled" if authorized else "not_informed",

        "next_call_at": next_call_at,

        "call_type": "notify",

        "retry_count": 0,

        "auto_call_enabled": authorized,

        "conversation_id": None,

        "transcript": [],

        "call_summary": "",

        "call_history": [],

        "created_at": now,

        "completed_at": None,

        "user_original_text": task.get(
            "user_original_text", ""
        )
    }

    tasks_collection.insert_one(document)

    deadline_text = (
        deadline.strftime("%d %b %Y, %I:%M %p")
        if deadline
        else "Not specified"
    )

    call_text = (
        next_call_at.strftime("%d %b %Y, %I:%M %p")
        if next_call_at
        else "Manual selection"
    )

    authorization_text = (
        "Automatic calling authorized. The live scheduler will process this task."
        if authorized else "No call has been initiated or authorized yet."
    )

    return f"""
**Task Saved Successfully**

- **Title:** {title}
- **Assigned to:** {contact_label(contact)}
- **Description:** {description}
- **Action:** {action.title()}
- **Priority:** {priority.title()}
- **Deadline:** {deadline_text}
- **Call Time:** {call_text}
- **Task Status:** Pending

{authorization_text}
"""


# =========================================
# UPDATE TASK
# =========================================

def update_task(title, updated_fields):

    allowed_fields = {
        "title",
        "description",
        "priority",
        "deadline"
    }

    if not updated_fields:
        return "Please specify the fields to update."

    if set(updated_fields) - allowed_fields:
        return (
            "Only title, description, priority and deadline "
            "can be updated through this assistant."
        )

    matches = list(
        tasks_collection.find({"title": title}).limit(2)
    )

    if not matches:
        return f"No task found with title **{title}**."

    if len(matches) > 1:
        return "Multiple tasks have this title. Update manually."

    task = matches[0]

    if task.get("communication_status") == "calling":
        return "Cannot update a task during an active call."

    fields = dict(updated_fields)

    if "priority" in fields:

        fields["priority"] = str(
            fields["priority"]
        ).lower()

        if fields["priority"] not in PRIORITIES:
            return "Invalid priority."

    for key in ["title", "description"]:

        if key in fields:

            fields[key] = str(fields[key]).strip()

            if not fields[key]:
                return f"{key.title()} cannot be empty."

    if "deadline" in fields:

        try:

            fields["deadline"] = parse_datetime(
                fields["deadline"]
            )

        except (ValueError, TypeError):

            return "Invalid deadline."

        deadline = fields["deadline"]

        if deadline and deadline <= now_ist():
            return "The deadline must be in the future."

        next_call = task.get("next_call_at")

        if deadline and next_call and next_call > deadline:
            return "The deadline cannot be before the scheduled call."

    result = tasks_collection.update_one(
        {
            "_id": task["_id"],
            "communication_status": {"$ne": "calling"},
            "status": {"$ne": "calling"}
        },
        {"$set": fields}
    )

    if not result.matched_count:
        return "The task is currently unavailable for editing."

    if result.modified_count:
        return f"**Task Updated Successfully:** {title}"

    return "No changes were required."


# =========================================
# DELETE TASK
# =========================================

def delete_task(title):

    matches = list(
        tasks_collection.find({"title": title}).limit(2)
    )

    if not matches:
        return f"No task found with title **{title}**."

    if len(matches) > 1:
        return "Multiple tasks have this title. Delete manually."

    task = matches[0]

    result = tasks_collection.delete_one({
        "_id": task["_id"],
        "communication_status": {"$ne": "calling"},
        "status": {"$ne": "calling"}
    })

    if result.deleted_count:

        return f"**Task Deleted Successfully:** {title}"

    return "Cannot delete a task during an active call."


# =========================================
# FORMAT TASKS
# =========================================

def format_tasks(tasks):

    if not tasks:
        return "No matching tasks found."

    output = f"### Your Tasks ({len(tasks)})\n\n"

    for index, task in enumerate(tasks, start=1):

        deadline = task.get("deadline")

        deadline_text = (
            deadline.strftime("%d %b %Y, %I:%M %p")
            if isinstance(deadline, datetime)
            else str(deadline or "Not specified")
        )

        output += (
            f"**{index}. {task.get('title', 'Untitled')}**\n\n"

            f"- Assigned to: {contact_label(task)}\n"

            f"- Action: {task.get('action', 'N/A')}\n"

            f"- Priority: {task.get('priority', 'medium')}\n"

            f"- Status: {task.get('status', 'pending')}\n"

            f"- Communication: "
            f"{task.get('communication_status', 'not recorded')}\n"

            f"- Deadline: {deadline_text}\n"

            f"- Description: {task.get('description', 'N/A')}\n\n"

            "---\n\n"
        )

    return output


# =========================================
# LIST TASKS
# =========================================

def list_tasks(status=None):

    condition = {}

    if status and status.lower() != "all":

        condition["status"] = status.lower()

    tasks = retrieve_tasks(condition)

    return format_tasks(tasks)


# =========================================
# SEARCH AND COUNT TASKS
# =========================================

def fetch_tasks(
    status=None,
    action=None,
    time_period=None,
    user_query=None
):

    condition = {}

    if status and status != "all":

        condition["status"] = status.lower()

    if action:

        condition["action"] = action.lower()

    now = now_ist()

    today = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    periods = {

        "today": (
            today,
            today + timedelta(days=1)
        ),

        "yesterday": (
            today - timedelta(days=1),
            today
        ),

        "this morning": (
            today + timedelta(hours=5),
            today + timedelta(hours=12)
        ),

        "this afternoon": (
            today + timedelta(hours=12),
            today + timedelta(hours=17)
        ),

        "this evening": (
            today + timedelta(hours=17),
            today + timedelta(hours=21)
        ),

        "tonight": (
            today + timedelta(hours=21),
            today + timedelta(days=1)
        ),

        "last night": (
            today - timedelta(hours=3),
            today
        )
    }

    if time_period in periods:

        start, end = periods[time_period]

        condition["created_at"] = {
            "$gte": start,
            "$lt": end
        }

    tasks = retrieve_tasks(condition)

    query = (user_query or "").lower()

    wants_count = any(
        word in query
        for word in ["how many", "count", "number of"]
    )

    wants_list = any(
        word in query
        for word in ["show", "list", "display", "which"]
    )

    if wants_count and not wants_list:

        return f"Total matching tasks: {len(tasks)}"

    return format_tasks(tasks)


# =========================================
# GEMINI TOOL DECLARATIONS
# =========================================

string_field = {"type": "string"}

status_field = {
    "type": "string",
    "enum": TASK_STATUSES + ["calling", "failed", "all"]
}

tools = [

    types.FunctionDeclaration(

        name="save_task",

        description="Create a new task for a contact identified by their name or explicitly supplied Employee ID; the system checks name ambiguity.",

        parameters_json_schema={

            "type": "object",

            "properties": {

                "title": string_field,

                "description": string_field,

                "name": {
                    "type": "string",
                    "description": "The employee's actual full name, e.g. Test Rahul. Use this field when the user gives a name."
                },

                "employee_id": {
                    "type": "string",
                    "description": "Only an actual Employee ID explicitly supplied by the user, e.g. TEST002. Omit this field when only a person's name is supplied. Never put the person's name here."
                },

                "action": {
                    "type": "string",
                    "enum": ACTIONS
                },

                "priority": {
                    "type": "string",
                    "enum": PRIORITIES
                },

                "deadline": {
                    "type": "string",
                    "description": "Local ISO date and time."
                },

                "next_call_at": {
                    "type": "string",
                    "description": "Requested notification call time."
                }
            },

            "required": [
                "title",
                "description",
                "action"
            ]
        }
    ),

    types.FunctionDeclaration(

        name="update_task",

        description="Update task title, description, priority or deadline.",

        parameters_json_schema={

            "type": "object",

            "properties": {

                "title": string_field,

                "updated_fields": {

                    "type": "object",

                    "properties": {

                        "title": string_field,

                        "description": string_field,

                        "priority": {
                            "type": "string",
                            "enum": PRIORITIES
                        },

                        "deadline": string_field
                    }
                }
            },

            "required": ["title", "updated_fields"]
        }
    ),

    types.FunctionDeclaration(

        name="delete_task",

        description="Delete a task only when explicitly requested.",

        parameters_json_schema={

            "type": "object",

            "properties": {
                "title": string_field
            },

            "required": ["title"]
        }
    ),

    types.FunctionDeclaration(

        name="list_tasks",

        description="List saved tasks.",

        parameters_json_schema={

            "type": "object",

            "properties": {
                "status": status_field
            }
        }
    ),

    types.FunctionDeclaration(

        name="fetch_tasks",

        description="Search, filter or count tasks.",

        parameters_json_schema={

            "type": "object",

            "properties": {

                "status": status_field,

                "action": {
                    "type": "string",
                    "enum": ACTIONS
                },

                "time_period": string_field
            }
        }
    )
]


# =========================================
# GEMINI TASK AGENT
# =========================================

def agentic_save(input_list):

    user_text = input_list[-1]["content"]

    now = now_ist()

    instructions = f"""
You are Marine Task Intelligence.

Current local date and time:
{now.strftime('%Y-%m-%d %H:%M:%S')}

Rules:

- Create tasks only when requested.
- Put a person's name in the name field, never in employee_id. If the user supplies only a name, omit employee_id entirely. For example, "Assign Test Rahul to prepare a report" means name="Test Rahul" and no employee_id.
- Include employee_id only when the user explicitly supplies an actual ID. For example, "Assign employee TEST002" means employee_id="TEST002". If they supply both the name and ID, include both.
- Never invent IDs or choose between duplicate names. Let the tool check whether a name matches multiple contacts; do not guess.
- Use medium priority unless specified.
- Convert explicitly provided dates and times
  into ISO format: YYYY-MM-DDTHH:MM:SS.
- Do not invent deadlines or scheduled call times.
- Ask for clarification if a date or time is ambiguous.
- Do not claim that a saved task has been communicated.
- Saving a task does not initiate or authorize calls.
- Use assigned and in_progress for the new task statuses.
- Use filters only when requested.
- Never delete or update unless explicitly requested.
"""

    response = gemini_client.models.generate_content(

        model=GEMINI_MODEL,

        contents=user_text,

        config=types.GenerateContentConfig(

            system_instruction=instructions,

            tools=[
                types.Tool(
                    function_declarations=tools
                )
            ],

            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True
                )
            )
        )
    )

    if not response.function_calls:

        return response.text or "Please provide more details."

    function_call = response.function_calls[0]

    name = function_call.name

    arguments = dict(function_call.args or {})

    print("FUNCTION CHOSEN:", name)

    if name == "save_task":

        arguments["user_original_text"] = user_text

        return save_task(arguments)

    elif name == "update_task":

        return update_task(
            arguments["title"],
            arguments["updated_fields"]
        )

    elif name == "delete_task":

        return delete_task(arguments["title"])

    elif name == "list_tasks":

        return list_tasks(
            arguments.get("status")
        )

    elif name == "fetch_tasks":

        return fetch_tasks(

            status=arguments.get("status"),

            action=arguments.get("action"),

            time_period=arguments.get("time_period"),

            user_query=user_text
        )

    return "Unable to process your request."