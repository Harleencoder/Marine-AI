import time
import argparse

from datetime import datetime

from database import tasks_collection

from calleragent import (
    execute_pending_calls,
    fetch_conversation_status,
    next_allowed_time,
    now_ist
)

from transcript_analyzer import (
    process_pending_analyses
)


CHECK_INTERVAL = 30


# =========================================
# FIND DUE CALLS
# =========================================

def get_due_calls():

    return list(tasks_collection.find({

        "action": "call",

        "status": {
            "$in": [
                "pending",
                "assigned",
                "in_progress"
            ]
        },

        "auto_call_enabled": True,

        "communication_status": {
            "$in": [
                "scheduled",
                "retry_scheduled",
                "followup_scheduled"
            ]
        },

        "next_call_at": {
            "$lte": now_ist(),
            "$type": "date"
        }
    }))


# =========================================
# AUTOMATION CYCLE
# =========================================

def run_cycle(live=False):

    now = now_ist()

    print("\n" + "-" * 50)

    print(
        "Checking tasks:",
        now.strftime("%d-%m-%Y %H:%M:%S")
    )

    # STEP 1: Refresh ongoing calls

    if live:

        print("\n[1] Refreshing conversation status...")

        updates = fetch_conversation_status()

        for update in updates:

            print(update)

    # STEP 2: Analyze completed conversations

    if live:

        print("\n[2] Analyzing conversations...")

        analyses = process_pending_analyses()

        for analysis in analyses:

            print(analysis)

    else:

        pending = tasks_collection.count_documents({

            "communication_status": "awaiting_analysis"
        })

        print(
            "Conversations awaiting analysis:",
            pending
        )

    # STEP 3: Find scheduled calls

    due_calls = get_due_calls()

    print(
        "\n[3] Scheduled calls due:",
        len(due_calls)
    )

    if not due_calls:

        return

    for task in due_calls:

        print(

            "Task:", task.get("title"),

            "| Contact:", task.get("name"),

            "| Type:", task.get("call_type", "notify")
        )

    # Preview mode

    if not live:

        print("Preview mode: No calls initiated.")

        return

    # Check calling hours

    now = now_ist()

    allowed_time = next_allowed_time(now)

    if allowed_time > now:

        print(

            "Outside calling hours. Next permitted time:",

            allowed_time.strftime("%d-%m-%Y %I:%M %p")
        )

        return

    # STEP 4: Execute authorized calls

    print("\n[4] Executing scheduled calls...")

    task_ids = [

        str(task["_id"])

        for task in due_calls
    ]

    results = execute_pending_calls(

        task_ids,

        automatic=True
    )

    for result in results:

        print(result)


# =========================================
# START SCHEDULER
# =========================================

def start_scheduler(live=False):

    print("=" * 50)

    print("MARINE AUTOMATION SCHEDULER")

    print(
        "Mode:",
        "LIVE" if live else "PREVIEW"
    )

    print("Checking tasks every 30 seconds")

    print("Calling hours: 9 AM to 8 PM")

    print("Gemini Transcript Intelligence: Connected")

    print("Press Ctrl+C to stop")

    print("=" * 50)

    try:

        while True:

            try:

                run_cycle(live=live)

            except Exception as exc:

                print(

                    "Scheduler error:",

                    type(exc).__name__,

                    str(exc)
                )

            time.sleep(CHECK_INTERVAL)

    except KeyboardInterrupt:

        print("\nMarine Scheduler stopped.")


# =========================================
# ENTRY POINT
# =========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--live",

        action="store_true",

        help="Enable authorized automatic calls"
    )

    args = parser.parse_args()

    start_scheduler(live=args.live)