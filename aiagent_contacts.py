from database import contacts_collection
from config import gemini_client, GEMINI_MODEL
from google.genai import types

import re


from contact_logic import (
    normalize_name, normalize_phone, normalize_employee_id, normalize_email,
    get_phone, contact_label
)
from contact_store import insert_contact, duplicate_phone


def save_contact(contact):
    try:
        saved = insert_contact(contacts_collection, contact)
    except ValueError as error:
        return str(error)
    return (
        "**Contact Saved Successfully**\n\n"
        f"**Employee ID:** {saved['employee_id']}\n\n"
        f"**Name:** {saved['name'].title()}\n\n"
        f"**Phone:** {saved['phone_no']}\n\n"
        f"**Email:** {saved['email'] or 'Not provided'}"
    )


def update_contact(employee_id, updated_fields):
    try:
        employee_id = normalize_employee_id(employee_id)
        contact = contacts_collection.find_one({"employee_id": employee_id})
        if not contact:
            return f"No contact found for Employee ID {employee_id}."
        if set(updated_fields) - {"name", "phone", "phone_no", "email"}:
            return "Employee ID cannot be changed. Only name, phone and email can be updated."
        fields = {}
        if "name" in updated_fields:
            fields["name"] = normalize_name(updated_fields["name"])
            if not fields["name"]:
                return "Contact name cannot be empty."
        if "phone" in updated_fields or "phone_no" in updated_fields:
            fields["phone_no"] = normalize_phone(updated_fields.get("phone", updated_fields.get("phone_no")))
            if duplicate_phone(contacts_collection, fields["phone_no"], contact["_id"]):
                return "This phone number belongs to another contact."
        if "email" in updated_fields:
            fields["email"] = normalize_email(updated_fields["email"])
    except ValueError as error:
        return str(error)
    if not fields:
        return "Please specify the information to update."
    update = {"$set": fields}
    if "phone_no" in fields:
        update["$unset"] = {"phone": ""}
    result = contacts_collection.update_one({"employee_id": employee_id, "_id": contact["_id"]}, update)
    if result.modified_count:
        return "**Contact Updated Successfully**\n\n" + f"**Employee ID:** {employee_id}\n\n" + "\n\n".join(
            f"**{key.replace('_', ' ').title()}:** {value}" for key, value in fields.items()
        )
    return "The contact already contains this information."


def delete_contact(employee_id, phone):
    try:
        employee_id = normalize_employee_id(employee_id)
        phone = normalize_phone(phone)
        contact = contacts_collection.find_one({"employee_id": employee_id})
        if not contact:
            return "Contact not found."
        if normalize_phone(get_phone(contact)) != phone:
            return "The phone number does not match the contact."
    except ValueError as error:
        return str(error)
    result = contacts_collection.delete_one({"employee_id": employee_id, "_id": contact["_id"]})
    if result.deleted_count:
        return f"**Contact Deleted Successfully**\n\n**Contact:** {contact_label(contact)}"
    return "Contact could not be deleted."


def format_contacts(contacts):
    return "\n\n---\n\n".join(
        f"**{contact_label(c)}**\n\n**Phone:** {get_phone(c)}"
        + (f"\n\n**Email:** {c['email']}" if c.get("email") else "")
        for c in contacts
    )


def list_contact():
    contacts = list(contacts_collection.find().sort("name", 1))
    return "**Your Contacts**\n\n" + format_contacts(contacts) if contacts else "No contacts found."


def search_contact(query):
    query = query.strip()
    if not query:
        return "Please provide an Employee ID, name, phone number or email."
    contacts = list(contacts_collection.find({"$or": [
        {field: {"$regex": re.escape(query), "$options": "i"}}
        for field in ("employee_id", "name", "phone_no", "phone", "email")
    ]}))
    return f"**{len(contacts)} Contact(s) Found**\n\n" + format_contacts(contacts) if contacts else "No matching contacts found."


# =========================================
# GEMINI FUNCTION DECLARATIONS
# =========================================

tools = types.Tool(

    function_declarations=[

        types.FunctionDeclaration(
            name="save_contact",
            description="Save a new contact with a real, unique Employee ID.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "employee_id": {"type": "string"},
                    "email": {"type": "string"},
                    "name": {
                        "type": "string"
                    },
                    "phone": {
                        "type": "string"
                    }
                },
                "required": ["employee_id", "name", "phone"]
            }
        ),

        types.FunctionDeclaration(
            name="update_contact",
            description="Update a contact using its Employee ID.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "employee_id": {"type": "string"},
                    "updated_fields": {
                        "type": "object",
                        "properties": {
                            "name": {
                                "type": "string"
                            },
                            "phone": {
                                "type": "string"
                            },
                            "email": {
                                "type": "string"
                            }
                        }
                    }
                },
                "required": ["employee_id", "updated_fields"]
            }
        ),

        types.FunctionDeclaration(
            name="delete_contact",
            description=(
                "Delete a contact only when the user "
                "explicitly requests deletion and provides "
                "both the Employee ID and phone number."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string"
                    },
                    "phone": {
                        "type": "string"
                    }
                },
                "required": ["employee_id", "phone"]
            }
        ),

        types.FunctionDeclaration(
            name="list_contact",
            description="Display all saved contacts.",
            parameters_json_schema={
                "type": "object",
                "properties": {}
            }
        ),

        types.FunctionDeclaration(
            name="search_contact",
            description="Search contacts by Employee ID, name, phone or email.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string"
                    }
                },
                "required": ["query"]
            }
        )
    ]
)


# =========================================
# MARINE CONTACT AI AGENT
# =========================================

def agentic_contacts(input_list):

    user_text = input_list[-1]["content"]

    response = gemini_client.models.generate_content(

        model=GEMINI_MODEL,

        contents=user_text,

        config=types.GenerateContentConfig(

            system_instruction=(
                "You are Marine Contact Intelligence, "
                "a professional contact management assistant. "
                "Help users save, search, list, update and "
                "delete contacts. Never invent names or "
                "phone numbers or Employee IDs. Ask for missing information. Require Employee ID for saving, updating and deleting contacts; names may be shared. "
                "Only modify contacts when explicitly requested."
            ),

            tools=[tools],

            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True
                )
            )
        )
    )

    if not response.function_calls:

        return (
            response.text
            or "Please provide more information."
        )

    function_call = response.function_calls[0]

    function_name = function_call.name

    arguments = dict(function_call.args or {})

    print("FUNCTION CHOSEN:", function_name)

    if function_name == "save_contact":

        return save_contact(arguments)

    elif function_name == "update_contact":

        return update_contact(
            employee_id=arguments.get("employee_id"),
            updated_fields=arguments["updated_fields"]
        )

    elif function_name == "delete_contact":

        return delete_contact(
            employee_id=arguments.get("employee_id"),
            phone=arguments["phone"]
        )

    elif function_name == "list_contact":

        return list_contact()

    elif function_name == "search_contact":

        return search_contact(
            query=arguments["query"]
        )

    return "Sorry, I could not process your request."