"""Marine Analytics Engine — read-only workspace statistics."""
from __future__ import annotations
from datetime import datetime, timedelta
from database import contacts_collection, tasks_collection
from calleragent import now_ist


def _count_tasks(filter_query):
    return tasks_collection.count_documents(filter_query)


def _list_tasks(filter_query):
    return list(tasks_collection.find(filter_query).sort('created_at', -1))


def _start_of_today():
    return now_ist().replace(hour=0, minute=0, second=0, microsecond=0)


def _start_of_tomorrow():
    return _start_of_today() + timedelta(days=1)


def _start_of_yesterday():
    return _start_of_today() - timedelta(days=1)


def _and(*queries):
    return {'$and': list(queries)}


LEGACY_FINISHED = {'action': 'call', 'status': 'completed', 'communication_status': {'$exists': False}, 'completion_source': None}
COMPLETED = _and({'status': 'completed'}, {'$nor': [LEGACY_FINISHED]})
PENDING = {'status': 'pending'}
OPEN = {'status': {'$in': ['pending', 'assigned', 'in_progress', 'calling', 'failed']}}
ACTIVE = {'action': 'call', '$or': [{'communication_status': 'calling'}, {'status': 'calling', 'communication_status': {'$exists': False}}]}
FAILED = {'action': 'call', '$or': [{'communication_status': {'$in': ['failed', 'no_answer']}}, {'status': 'failed', 'communication_status': {'$exists': False}}]}
FINISHED = {'action': 'call', '$or': [{'communication_status': {'$in': ['informed', 'call_finished', 'awaiting_analysis', 'analyzing', 'followup_scheduled', 'declined', 'opted_out']}}, LEGACY_FINISHED]}


def _upcoming():
    return _and(OPEN, {'action': 'call', 'auto_call_enabled': True, 'communication_status': {'$in': ['scheduled', 'retry_scheduled', 'followup_scheduled']}, 'next_call_at': {'$type': 'date'}})


def _overdue():
    return _and(OPEN, {'deadline': {'$type': 'date', '$lt': now_ist()}})


def _contact_missing():
    return _and(FAILED, {'error': {'$regex': 'contact not found', '$options': 'i'}})


def count_total_tasks(): return _count_tasks({})
def count_pending_tasks(): return _count_tasks(PENDING)
def count_assigned_tasks(): return _count_tasks({'status': 'assigned'})
def count_in_progress_tasks(): return _count_tasks({'status': 'in_progress'})
def count_completed_tasks(): return _count_tasks(COMPLETED)
def count_legacy_finished_tasks(): return _count_tasks(LEGACY_FINISHED)
def count_overdue_tasks(): return _count_tasks(_overdue())
def count_upcoming_calls(): return _count_tasks(_upcoming())
def count_calling_tasks(): return _count_tasks(ACTIVE)
def count_failed_calls(): return _count_tasks(FAILED)
def count_analyzed_tasks(): return _count_tasks({'last_analyzed_conversation_id': {'$type': 'string', '$ne': ''}})
def count_review_required(): return _count_tasks({'communication_status': 'verification_required'})
def count_total_contacts(): return contacts_collection.count_documents({})
def count_call_tasks(): return _count_tasks({'action': 'call'})
def count_message_tasks(): return _count_tasks({'action': 'message'})
def count_email_tasks(): return _count_tasks({'action': 'email'})
def count_other_tasks(): return _count_tasks({'action': {'$in': ['other', 'others']}})
def count_total_calls(): return count_call_tasks()  # Compatibility: call-task count, not attempts.


def contact_insights():
    contacts = list(contacts_collection.find({}, {'name': 1}))
    tasks = list(tasks_collection.find({}, {'name': 1}))
    def names(records):
        return {' '.join(str(r['name']).lower().split()) for r in records if r.get('name')}
    contact_names, assigned_names = names(contacts), names(tasks)
    missing = assigned_names - contact_names
    return {'total_contacts': len(contacts), 'assigned_contacts': len(contact_names & assigned_names), 'unassigned_contacts': len(contact_names - assigned_names), 'missing_contact_names': sorted(missing), 'missing_contacts_count': len(missing)}


def _date_query(field, start, end):
    return {field: {'$gte': start, '$lt': end}}


def _calls_between(start, end):
    # Distinct tasks with a recorded call in the interval, not attempt totals.
    return {'action': 'call', '$or': [_date_query('called_at', start, end), {'call_history': {'$elemMatch': _date_query('called_at', start, end)}}]}


def count_today_tasks(): return _count_tasks(_date_query('created_at', _start_of_today(), _start_of_tomorrow()))
def count_today_calls(): return _count_tasks(_calls_between(_start_of_today(), _start_of_tomorrow()))
def count_yesterday_calls(): return _count_tasks(_calls_between(_start_of_yesterday(), _start_of_today()))
def count_contact_not_found_calls(): return _count_tasks(_contact_missing())


def _rate(numerator, denominator):
    return round(100 * numerator / denominator, 2) if denominator else 0.0


def success_rate():
    # Latest communication state proxy, not a provider answer-rate metric.
    finished = _count_tasks(FINISHED)
    return _rate(finished, finished + count_failed_calls())


def completion_rate():
    return _rate(count_completed_tasks(), count_total_tasks())


def call_performance():
    finished, failed = _count_tasks(FINISHED), count_failed_calls()
    return {'total_call_tasks': count_call_tasks(), 'pending_calls': _count_tasks({'action': 'call', 'status': 'pending', 'auto_call_enabled': {'$ne': True}, '$or': [{'communication_status': {'$exists': False}}, {'communication_status': 'not_informed'}], 'next_call_at': None}), 'active_calls': count_calling_tasks(), 'completed_calls': finished, 'failed_calls': failed, 'resolved_calls': finished + failed, 'calls_today': count_today_calls(), 'calls_yesterday': count_yesterday_calls(), 'contact_not_found': count_contact_not_found_calls(), 'success_rate': _rate(finished, finished + failed), 'upcoming_calls': count_upcoming_calls(), 'analyzed_tasks': count_analyzed_tasks(), 'review_required': count_review_required()}


def list_today_tasks(): return _list_tasks(_date_query('created_at', _start_of_today(), _start_of_tomorrow()))
def list_completed_today(): return _list_tasks(_and(COMPLETED, _date_query('completed_at', _start_of_today(), _start_of_tomorrow())))
def list_failed_calls(): return _list_tasks(FAILED)
def list_contact_not_found(): return _list_tasks(_contact_missing())
def list_pending_tasks(): return _list_tasks(PENDING)
def list_assigned_tasks(): return _list_tasks({'status': 'assigned'})
def list_in_progress_tasks(): return _list_tasks({'status': 'in_progress'})
def list_completed_tasks(): return _list_tasks(COMPLETED)
def list_overdue_tasks(): return _list_tasks(_overdue())
def list_upcoming_calls(): return list(tasks_collection.find(_upcoming()).sort('next_call_at', 1))
def list_yesterday_calls(): return _list_tasks(_calls_between(_start_of_yesterday(), _start_of_today()))
def list_all_tasks(): return _list_tasks({})
def retrieve_tasks(condition=None): return _list_tasks(condition or {})


def dashboard_stats():
    return {'total_tasks': count_total_tasks(), 'pending_tasks': count_pending_tasks(), 'assigned_tasks': count_assigned_tasks(), 'in_progress_tasks': count_in_progress_tasks(), 'calling_tasks': count_calling_tasks(), 'completed_tasks': count_completed_tasks(), 'legacy_finished_tasks': count_legacy_finished_tasks(), 'overdue_tasks': count_overdue_tasks(), 'upcoming_calls': count_upcoming_calls(), 'analyzed_tasks': count_analyzed_tasks(), 'review_required': count_review_required(), 'failed_calls': count_failed_calls(), 'total_contacts': count_total_contacts(), 'call_tasks': count_call_tasks(), 'message_tasks': count_message_tasks(), 'email_tasks': count_email_tasks(), 'other_tasks': count_other_tasks(), 'today_tasks': count_today_tasks(), 'today_calls': count_today_calls(), 'yesterday_calls': count_yesterday_calls(), 'contact_not_found': count_contact_not_found_calls(), 'success_rate': success_rate(), 'completion_rate': completion_rate()}


def predictive_insights():
    """Read-only assessment of recorded commitments, not a prediction model."""
    now = now_ist()
    active = list(tasks_collection.find({'status': {'$in': ['pending', 'assigned', 'in_progress']}}, {'title': 1, 'name': 1, 'deadline': 1, 'expected_completion_at': 1, 'communication_status': 1, 'priority': 1, 'status': 1}))
    commitments, attention = [], []
    counts = dict(at_risk=0, on_track=0, overdue=0, not_assessed=0)
    for task in active:
        deadline, expected = task.get('deadline'), task.get('expected_completion_at')
        known = isinstance(deadline, datetime) and isinstance(expected, datetime)
        risk = 'Overdue' if isinstance(deadline, datetime) and deadline < now else ('At risk' if known and expected > deadline else 'On track' if known else 'Not assessed')
        counts[risk.lower().replace(' ', '_')] += 1
        row = {'Task': task.get('title', 'Untitled'), 'Assignee': task.get('name', ''), 'Deadline': deadline, 'Expected completion': expected, 'Health': risk}
        if isinstance(expected, datetime):
            commitments.append(row)
        reasons = []
        if risk in ('Overdue', 'At risk'): reasons.append(risk)
        if isinstance(expected, datetime) and expected < now: reasons.append('Expected completion passed; unconfirmed')
        if task.get('communication_status') in ('verification_required', 'failed', 'no_answer'): reasons.append('Communication needs review')
        if reasons: attention.append({'Task': row['Task'], 'Assignee': row['Assignee'], 'Attention': '; '.join(reasons)})
    commitments.sort(key=lambda row: row['Expected completion'])
    followups = list(tasks_collection.find(_and(_upcoming(), {'communication_status': 'followup_scheduled'}), {'title': 1, 'name': 1, 'next_call_at': 1}).sort('next_call_at', 1))
    recent = list(tasks_collection.find({'call_summary': {'$type': 'string', '$ne': ''}}, {'title': 1, 'name': 1, 'call_summary': 1, 'called_at': 1, 'status': 1}).sort('called_at', -1).limit(5))
    return {**counts, 'known_commitments': len(commitments), 'commitments': commitments, 'attention': attention, 'followups': followups, 'recent': recent}
