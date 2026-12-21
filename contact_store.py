"""Database-backed contact operations shared by the AI and manual/CSV forms."""
from pymongo.errors import DuplicateKeyError
from contact_logic import (
    validate_contact, normalize_employee_id, normalize_name,
    parse_contacts_csv,
)


class DuplicateContact(ValueError):
    pass


def ensure_employee_index(collection):
    # Legacy contacts may be missing employee_id. Keep them intact until the
    # user assigns their real IDs. Every new contact must have one.
    collection.create_index(
        "employee_id", name="unique_employee_id", unique=True,
        partialFilterExpression={"employee_id": {"$type": "string", "$gt": ""}},
    )


def duplicate_phone(collection, phone, exclude=None):
    query = {"$or": [{"phone_no": phone}, {"phone": phone}]}
    if exclude is not None:
        query["_id"] = {"$ne": exclude}
    return collection.find_one(query)


def insert_contact(collection, contact, *, index_ready=False):
    document = validate_contact(contact)
    if not index_ready:
        ensure_employee_index(collection)
    if collection.find_one({"employee_id": document["employee_id"]}):
        raise DuplicateContact(f"Employee ID {document['employee_id']} already exists.")
    if duplicate_phone(collection, document["phone_no"]):
        raise DuplicateContact("This phone number is already saved.")
    try:
        collection.insert_one(document)
    except DuplicateKeyError as error:
        raise DuplicateContact(f"Employee ID {document['employee_id']} already exists.") from error
    return document


def assign_employee_id(collection, contact_id, value):
    """Assign a real ID to a legacy contact; never overwrite an existing ID."""
    employee_id = normalize_employee_id(value)
    ensure_employee_index(collection)
    if collection.find_one({"employee_id": employee_id}):
        raise DuplicateContact(f"Employee ID {employee_id} already exists.")
    try:
        result = collection.update_one(
            {"_id": contact_id, "$or": [{"employee_id": {"$exists": False}},
                                       {"employee_id": None}, {"employee_id": ""}]},
            {"$set": {"employee_id": employee_id}},
        )
    except DuplicateKeyError as error:
        raise DuplicateContact(f"Employee ID {employee_id} already exists.") from error
    if not result.modified_count:
        raise ValueError("This contact already has an Employee ID or no longer exists.")
    return employee_id


def import_contacts_csv(collection, data):
    records = parse_contacts_csv(data)
    ensure_employee_index(collection)
    report = []
    for line, contact, parse_error in records:
        row = {"CSV line": line, "Employee ID": str(contact.get("employee_id", "")).strip(),
               "Name": contact.get("name", "")}
        if parse_error:
            report.append({**row, "Status": "Invalid", "Details": parse_error})
            continue
        try:
            saved = insert_contact(collection, contact, index_ready=True)
        except DuplicateContact as error:
            report.append({**row, "Status": "Duplicate", "Details": str(error)})
        except ValueError as error:
            report.append({**row, "Status": "Invalid", "Details": str(error)})
        else:
            report.append({**row, "Employee ID": saved["employee_id"], "Status": "Added", "Details": "Saved"})
    return report


def matching_names(collection, name):
    return list(collection.find({"name": normalize_name(name)}).limit(6))


def ambiguity_message(matches):
    name = str(matches[0].get("name", "this name")).title()
    choices = ", ".join(str(c.get("employee_id") or "ID not assigned") for c in matches[:5])
    more = ", and more" if len(matches) > 5 else ""
    return (
        f"Multiple contacts have this name: {name}. "
        f"Matching Employee IDs: {choices}{more}. "
        "Please repeat your task request with the correct Employee ID."
    )


def resolve_assignee(collection, employee_id=None, name=None):
    """New tasks use IDs. Name-only requests are accepted only if unambiguous."""
    if employee_id:
        employee_id = normalize_employee_id(employee_id)
        contact = collection.find_one({"employee_id": employee_id})
        if not contact:
            # An AI tool call can mistakenly put a person's name in the ID field.
            # Use an exact name lookup only to offer clarification, never to
            # silently assign a task for a nonexistent ID.
            matches = matching_names(collection, employee_id)
            if len(matches) > 1:
                raise ValueError(ambiguity_message(matches))
            if len(matches) == 1:
                candidate_id = matches[0].get("employee_id")
                if candidate_id:
                    raise ValueError(
                        f"{employee_id.title()} is a contact name, not a valid Employee ID. "
                        f"Please repeat your task request with Employee ID {candidate_id}."
                    )
                raise ValueError("This contact has no Employee ID. Assign one in the Contact Directory first.")
            raise ValueError(f"No contact found for Employee ID {employee_id}. Please check the ID and repeat your task request.")
        if name and normalize_name(name) != normalize_name(contact.get("name")):
            raise ValueError("The name does not match the Employee ID. Please check the contact.")
    else:
        if not normalize_name(name):
            raise ValueError("Please provide the Employee ID or contact name.")
        matches = matching_names(collection, name)
        if not matches:
            raise ValueError("No matching contact found. Please add the contact first.")
        if len(matches) > 1:
            raise ValueError(ambiguity_message(matches))
        contact = matches[0]
    if not contact.get("employee_id"):
        raise ValueError("This contact has no Employee ID. Assign one in the Contact Directory first.")
    return contact


def resolve_task_contact(collection, task):
    """Never call a contact based only on a name or a recycled Employee ID."""
    employee_id = task.get("employee_id")
    record_id = task.get("contact_record_id")
    if not employee_id or record_id is None:
        return None
    return collection.find_one({"employee_id": employee_id, "_id": record_id})
