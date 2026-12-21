"""Shared contact validation and Employee ID identity helpers."""
import csv
import datetime
import io
import re

CSV_TEMPLATE = "Employee ID,Name,Phone,Email\nEMP001,Rahul,9876543210,rahul1@example.com\nEMP002,Rahul,9876543211,rahul2@example.com\n"


def normalize_name(name):
    return " ".join(str(name or "").strip().lower().split())


def normalize_employee_id(value):
    value = str(value or "").strip().upper()
    if not value or len(value) > 100 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Employee ID is required (maximum 100 characters, no control characters).")
    return value


def normalize_phone(phone):
    phone = re.sub(r"[\s\-()]", "", str(phone or ""))
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    elif re.fullmatch(r"[0-9]{10}", phone):
        phone = "+91" + phone
    elif re.fullmatch(r"91[0-9]{10}", phone):
        phone = "+" + phone
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise ValueError("Please provide a valid phone number with its country code.")
    return phone


def normalize_email(email):
    email = str(email or "").strip()
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Please provide a valid email address or leave it blank.")
    return email


def get_phone(contact):
    return contact.get("phone_no") or contact.get("phone", "")


def contact_label(contact):
    return f"{str(contact.get('name') or 'Unknown').title()} ({contact.get('employee_id') or 'ID not assigned'})"


def validate_contact(contact):
    employee_id = normalize_employee_id(contact.get("employee_id"))
    name = normalize_name(contact.get("name"))
    if not name:
        raise ValueError("Please provide a contact name.")
    return {
        "employee_id": employee_id,
        "name": name,
        "phone_no": normalize_phone(get_phone(contact)),
        "email": normalize_email(contact.get("email")),
        "created_at": datetime.datetime.now(),
    }


def parse_contacts_csv(data):
    """Parse the entire CSV before making writes. Return (line, contact, error) records."""
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("Please upload a UTF-8 CSV file.") from error
    reader = csv.reader(io.StringIO(content, newline=""), strict=True)
    try:
        header = next(reader, None)
        if not header:
            raise ValueError("The CSV is empty.")
        header = [" ".join(h.strip().lower().split()) for h in header]
        required = {"employee id", "name", "phone"}
        if not required.issubset(header) or len(set(header)) != len(header):
            raise ValueError("CSV headers must include Employee ID, Name, and Phone, with no repeated headers. Email is optional.")
        records = []
        for row in reader:
            line = reader.line_num
            if not row or not any(cell.strip() for cell in row):
                continue
            if len(row) != len(header):
                records.append((line, {}, "Incorrect number of columns."))
                continue
            values = dict(zip(header, row))
            contact = {
                "employee_id": values["employee id"],
                "name": values["name"],
                "phone": values["phone"],
                "email": values.get("email", ""),
            }
            records.append((line, contact, None))
    except csv.Error as error:
        raise ValueError(f"Malformed CSV near line {reader.line_num}: {error}") from error
    if not records:
        raise ValueError("No contact records found in the CSV.")
    return records


def task_contact_counts(contacts, tasks):
    """Only count assignments linked to a verified Employee ID."""
    ids = {c["employee_id"]: c.get("_id") for c in contacts if c.get("employee_id")}
    counts = {}
    missing = set()
    for task in tasks:
        employee_id = task.get("employee_id")
        if employee_id and employee_id in ids and task.get("contact_record_id") is not None and ids[employee_id] == task.get("contact_record_id"):
            counts[employee_id] = counts.get(employee_id, 0) + 1
        else:
            missing.add(contact_label(task))
    return counts, missing
