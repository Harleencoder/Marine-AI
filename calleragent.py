
import datetime
from zoneinfo import ZoneInfo
import re

from bson import ObjectId
from pymongo import ReturnDocument

from database import tasks_collection, contacts_collection
from contact_store import resolve_task_contact
from config import (
    elevenlabs_client,
    ELEVENLABS_AGENT_ID,
    ELEVENLABS_PHONE_NUMBER_ID
)


MAX_ATTEMPTS = 3
RETRY_DELAY = 60
CALL_START_HOUR = 9
CALL_END_HOUR = 20

ACTIVE = ['pending', 'assigned', 'in_progress']
def now_ist():
    return datetime.datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).replace(tzinfo=None)


# =========================================================
# SAFE API ERROR HANDLING
# =========================================================

def sanitize_error(value):
    text = str(value or '')

    # Hide recognizable API keys.
    text = re.sub(
        r'\bsk_[A-Za-z0-9_-]+',
        '[API KEY HIDDEN]',
        text
    )

    # Hide authorization tokens.
    text = re.sub(
        r'(?i)Bearer\s+\S+',
        'Bearer [HIDDEN]',
        text
    )

    # Hide phone numbers.
    text = re.sub(
        r'(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)',
        '[PHONE HIDDEN]',
        text
    )

    return text[:600]


def get_safe_api_error(exc):
    error_type = type(exc).__name__
    status_code = getattr(exc, 'status_code', None)
    body = getattr(exc, 'body', None)

    parts = [error_type]

    if status_code is not None:
        parts.append(f'HTTP {status_code}')

    if isinstance(body, dict):

        detail = body.get('detail', body)

        if isinstance(detail, dict):

            code = detail.get('code')
            status = detail.get('status')
            message = detail.get('message')
            request_id = detail.get('request_id')

            if code:
                parts.append(
                    f'Code: {sanitize_error(code)}'
                )

            if status:
                parts.append(
                    f'Status: {sanitize_error(status)}'
                )

            if message:
                parts.append(
                    f'Message: {sanitize_error(message)}'
                )

            if request_id:
                parts.append(
                    f'Request ID: {sanitize_error(request_id)}'
                )

        elif isinstance(detail, list):

            for item in detail[:5]:

                if isinstance(item, dict):
                    location = item.get('loc', [])
                    message = item.get('msg', '')
                    error_code = item.get('type', '')

                    parts.append(
                        sanitize_error(
                            f'{location}: {message} ({error_code})'
                        )
                    )

        elif isinstance(detail, str):
            parts.append(sanitize_error(detail))

    elif isinstance(exc, RuntimeError):
        parts.append(sanitize_error(str(exc)))

    return ' | '.join(parts)


# =========================================================
# CALLING HOURS
# =========================================================

def next_allowed_time(value):

    if value.hour < CALL_START_HOUR:

        return value.replace(
            hour=CALL_START_HOUR,
            minute=0,
            second=0,
            microsecond=0
        )

    if value.hour >= CALL_END_HOUR:

        return (
            value + datetime.timedelta(days=1)
        ).replace(
            hour=CALL_START_HOUR,
            minute=0,
            second=0,
            microsecond=0
        )

    return value


# =========================================================
# EXECUTE SELECTED OR SCHEDULED CALLS
# =========================================================

def execute_pending_calls(
    selected_task_ids=None,
    automatic=False
):

    if not selected_task_ids:
        return ['No tasks selected. No calls initiated.']

    try:

        ids = list(
            dict.fromkeys(
                ObjectId(str(i))
                for i in selected_task_ids
            )
        )

    except Exception:
        return ['Invalid task selection.']

    results = []

    for task_id in ids:

        now = now_ist()

        if next_allowed_time(now) != now:
            results.append(
                'Calling hours are 9 AM to 8 PM.'
            )
            break

        condition = {
            '_id': task_id,
            'action': 'call'
        }

        if automatic:

            condition.update({
                'status': {'$in': ACTIVE},
                'auto_call_enabled': True,
                'communication_status': {
                    '$in': [
                        'scheduled',
                        'retry_scheduled',
                        'followup_scheduled'
                    ]
                },
                'next_call_at': {
                    '$type': 'date',
                    '$lte': now
                },
                'retry_count': {'$in': [0, 1, 2]}
            })

        else:

            condition.update({
                'status': 'pending',
                'auto_call_enabled': {'$ne': True},
                'communication_status': {
                    '$in': [None, 'not_informed']
                },
                'conversation_id': None,
                'called_at': None,
                '$or': [
                    {'next_call_at': None},
                    {'next_call_at': {'$lte': now}}
                ]
            })

        task = tasks_collection.find_one_and_update(
            condition,
            {
                '$set': {
                    'communication_status': 'calling',
                    'conversation_id': None,
                    'transcript': [],
                    'call_summary': '',
                    'error': None,
                    'call_claimed_at': now,
                    'next_call_at': None
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not task:
            continue

        guard = {
            '_id': task_id,
            'communication_status': 'calling',
            'conversation_id': None,
            'call_claimed_at': task['call_claimed_at']
        }

        title = task.get('title', 'Untitled')

        name = ' '.join(
            str(task.get('name', '')).lower().split()
        )

        contact = resolve_task_contact(contacts_collection, task)
        employee_id = task.get('employee_id')
        phone = (
            contact.get('phone_no') or contact.get('phone')
        ) if contact else None
        # Preserve legacy opt-outs conservatively when the old record had no ID.
        # Do not transfer a verified opt-out to a different employee with the same name.
        opted_out = tasks_collection.find_one({
            'communication_status': 'opted_out',
            '$or': [
                {'employee_id': employee_id},
                {'employee_id': {'$in': [None, '']}, 'name': name}
            ]
        }) if employee_id else None

        if (
            not phone
            or (contact and contact.get('call_opt_out'))
            or opted_out
        ):

            error = ('Contact unavailable, Employee ID verification required, or opted out.')

            tasks_collection.update_one(
                guard,
                {
                    '$set': {
                        'communication_status':
                            'verification_required',
                        'auto_call_enabled': False,
                        'error': error
                    }
                }
            )

            results.append(f'{title}: {error}')
            continue

        name = ' '.join(str(contact.get('name', name)).lower().split())
        call_type = task.get('call_type', 'notify')

        summary = (
            f"Call purpose: {call_type}\n"
            f"Task: {title}\n"
            f"Description: {task.get('description', '')}\n"
            f"Priority: {task.get('priority', 'medium')}"
        )

        deadline = task.get('deadline')

        if isinstance(deadline, datetime.datetime):

            summary += (
                '\nDeadline: '
                + deadline.strftime('%d %B %Y at %I:%M %p')
            )

        summary += (
            '\nIdentify yourself as an AI assistant. '
            'Respect requests to stop calling. '
        )

        if call_type == 'followup':

            summary += (
                'Ask about task progress and an agreed '
                'follow-up time.'
            )

        else:

            summary += (
                'Inform the assignee about the task '
                'and ask for an agreed follow-up time.'
            )

        try:

            # Supply the voice agent with the actual local clock at call
            # initiation. The backend still validates the agreed time.
            local_now = now_ist()
            summary += (
                '\nCurrent date and time at call initiation: '
                + local_now.strftime('%A, %d %B %Y at %I:%M:%S %p')
                + ' IST (Asia/Kolkata, UTC+05:30).'
                '\nUse this Indian Standard Time date and clock as the '
                'reference for today, tomorrow and requested times. '
                'Do not use a different timezone or an assumed current time. '
                'Do not tell the recipient a time has already passed unless '
                'the time and date clearly precede this reference. '
                'If AM/PM or the requested date is ambiguous, ask for '
                'clarification. If the requested time is close to the '
                'current time, record the preference for backend validation '
                'rather than claiming it has passed. '
                'Confirm the exact date and time of an agreed follow-up. '
                'Calls are permitted from 9 AM until before 8 PM IST. '
                'An agreed time is a preference subject to backend validation '
                'and authorization; do not claim that a call has been scheduled.'
            )

            print('[Marine] Initiating outbound call...')

            response = (
                elevenlabs_client
                .conversational_ai
                .twilio
                .outbound_call(
                    agent_id=ELEVENLABS_AGENT_ID,
                    agent_phone_number_id=(
                        ELEVENLABS_PHONE_NUMBER_ID
                    ),
                    to_number=phone,
                    conversation_initiation_client_data={
                        'dynamic_variables': {
                            'contact_name': name,
                            'task_summary': summary
                        }
                    }
                )
            )

            cid = getattr(
                response,
                'conversation_id',
                None
            )

            if (
                not cid
                or getattr(response, 'success', True) is False
            ):

                raise RuntimeError(
                    'Unconfirmed provider response'
                )

            tasks_collection.update_one(
                guard,
                {
                    '$set': {
                        'conversation_id': cid,
                        'called_at': now_ist(),
                        'call_type': call_type
                    }
                }
            )

            print('[Marine] Call initiated successfully.')

            results.append(
                f'Call initiated: {title} to {name.title()}'
            )

        except Exception as exc:

            diagnostic = get_safe_api_error(exc)

            error = (
                'Verify provider before retrying: '
                + diagnostic
            )

            print('[Marine] Outbound Call Error')
            print(diagnostic)

            tasks_collection.update_one(
                guard,
                {
                    '$set': {
                        'communication_status':
                            'verification_required',
                        'auto_call_enabled': False,
                        'error': error
                    },
                    '$push': {
                        'call_history': {
                            'called_at': now,
                            'call_type': call_type,
                            'outcome': 'verification_required',
                            'summary': error
                        }
                    }
                }
            )

            results.append(
                f'{title}: Manual verification required. '
                f'{diagnostic}'
            )

    return results or ['No eligible calls found.']


# =========================================================
# MISSED CALL DETECTION
# =========================================================

def is_missed_call(conversation):

    metadata = getattr(
        conversation,
        'metadata',
        None
    )

    reasons = [
        getattr(
            metadata,
            'termination_reason',
            None
        ),
        getattr(
            getattr(metadata, 'error', None),
            'reason',
            None
        )
    ]

    known = {
        'no answer',
        'no answer from callee',
        'busy',
        'user busy',
        'callee busy',
        'call not answered'
    }

    return any(
        re.sub(
            r'[^a-z0-9]+',
            ' ',
            str(reason or '').lower()
        ).strip() in known

        for reason in reasons
    )


# =========================================================
# FETCH CONVERSATION STATUS AND TRANSCRIPT
# =========================================================

def fetch_conversation_status():

    results = []
    now = now_ist()

    # Interrupted operations must not be repeated automatically.

    for state, field in [
        ('calling', 'call_claimed_at'),
        ('analyzing', 'analysis_started_at')
    ]:

        query = {
            'communication_status': state,
            field: {
                '$lt': now - datetime.timedelta(minutes=15)
            }
        }

        if state == 'calling':
            query['conversation_id'] = None

        tasks_collection.update_many(
            query,
            {
                '$set': {
                    'communication_status':
                        'verification_required',
                    'auto_call_enabled': False,
                    'next_call_at': None,
                    'error':
                        'Interrupted operation. '
                        'Manual review required.'
                }
            }
        )

    active = tasks_collection.find({
        'action': 'call',
        '$or': [
            {'communication_status': 'calling'},
            {
                'status': 'calling',
                'communication_status': {'$exists': False}
            }
        ]
    })

    for task in active:

        title = task.get('title', 'Untitled')
        cid = task.get('conversation_id')

        if not cid:

            results.append(
                f'{title}: Awaiting call reference.'
            )

            continue

        try:

            conversation = (
                elevenlabs_client
                .conversational_ai
                .conversations
                .get(conversation_id=cid)
            )

            if conversation.status not in ['done', 'failed']:
                started = task.get('called_at') or task.get('call_claimed_at')
                checked = now_ist()
                if (isinstance(started, datetime.datetime)
                        and checked - started >= datetime.timedelta(minutes=15)):
                    error = ('Provider outcome unresolved after 15 minutes. '
                             'Manual verification required; automatic redial disabled.')
                    guard = {
                        '_id': task['_id'],
                        'conversation_id': cid,
                        'status': task.get('status'),
                        'communication_status': task.get('communication_status'),
                        'auto_call_enabled': task.get('auto_call_enabled')
                    }
                    status = 'pending' if task.get('status') == 'calling' else task.get('status', 'pending')
                    changed = tasks_collection.update_one(guard, {
                        '$set': {'status': status,
                                 'communication_status': 'verification_required',
                                 'auto_call_enabled': False,
                                 'next_call_at': None,
                                 'error': error},
                        '$push': {'call_history': {
                            'conversation_id': cid,
                            'called_at': task.get('called_at'),
                            'reviewed_at': checked,
                            'call_type': task.get('call_type', 'notify'),
                            'provider_status': str(conversation.status),
                            'outcome': 'verification_required',
                            'communication_status': 'verification_required',
                            'task_status': status,
                            'summary': error,
                            'next_call_at': None
                        }}
                    })
                    if changed.modified_count:
                        results.append(f'{title}: Verification Required (stale provider status)')
                else:
                    results.append(f'{title}: {conversation.status}')
                continue

            transcript = [
                {
                    'role': message.role,
                    'message': message.message
                }
                for message in conversation.transcript or []
            ]

            spoke = any(
                message['role'] == 'user'
                and str(message['message'] or '').strip()
                for message in transcript
            )

            ended = now_ist()

            status = (
                'pending'
                if task.get('status') == 'calling'
                else task.get('status', 'pending')
            )

            guard = {
                '_id': task['_id'],
                'conversation_id': cid,
                'status': task.get('status'),
                'auto_call_enabled': task.get(
                    'auto_call_enabled'
                ),
                'communication_status': task.get(
                    'communication_status'
                )
            }

            fields = {
                'status': status,
                'transcript': transcript,
                'call_ended_at': ended,
                'next_call_at': None,
                'error': None,
                'termination_reason': getattr(
                    getattr(conversation, 'metadata', None),
                    'termination_reason',
                    None
                )
            }

            missed = (
                is_missed_call(conversation)
                and not spoke
            )

            if missed:

                retries = int(
                    task.get('retry_count') or 0
                )

                if (
                    task.get('auto_call_enabled')
                    and status in ACTIVE
                    and retries < MAX_ATTEMPTS - 1
                ):

                    fields.update(
                        communication_status='retry_scheduled',
                        retry_count=retries + 1,
                        next_call_at=next_allowed_time(
                            ended + datetime.timedelta(
                                minutes=RETRY_DELAY
                            )
                        ),
                        error='Previous call was not answered.'
                    )

                else:

                    fields.update(
                        communication_status=(
                            'failed'
                            if retries >= MAX_ATTEMPTS - 1
                            else 'no_answer'
                        ),
                        auto_call_enabled=False,
                        error=(
                            'Maximum attempts reached.'
                            if retries >= MAX_ATTEMPTS - 1
                            else 'No answer. Retry not authorized.'
                        )
                    )

            elif (
                conversation.status == 'done'
                and spoke
                and status in ACTIVE
            ):

                fields['communication_status'] = (
                    'awaiting_analysis'
                )

            else:

                fields.update(
                    communication_status='verification_required',
                    auto_call_enabled=False,
                    error=(
                        'Call outcome uncertain. '
                        'Check provider before retrying.'
                    )
                )

            update = {'$set': fields}

            if fields['communication_status'] != 'awaiting_analysis':

                update['$push'] = {
                    'call_history': {
                        'conversation_id': cid,
                        'call_type': task.get(
                            'call_type',
                            'notify'
                        ),
                        'called_at': task.get('called_at'),
                        'ended_at': ended,
                        'transcript': transcript,
                        'summary': fields.get('error') or '',
                        'outcome': (
                            'no_answer'
                            if missed
                            else 'verification_required'
                        ),
                        'communication_status': (
                            fields['communication_status']
                        ),
                        'task_status': status,
                        'next_call_at': fields['next_call_at']
                    }
                }

            if tasks_collection.update_one(
                guard,
                update
            ).modified_count:

                results.append(
                    f"{title}: "
                    f"{fields['communication_status'].replace('_', ' ').title()}"
                )

        except Exception as exc:

            diagnostic = get_safe_api_error(exc)

            print('[Marine] Conversation Refresh Error')
            print(diagnostic)

            results.append(
                f'{title}: Unable to refresh status '
                f'({diagnostic})'
            )

    return results or ['No active calls to refresh.']
