import streamlit as st
from html import escape
from datetime import datetime, timedelta

from aiagent_contacts import (
    agentic_contacts,
    list_contact,
    search_contact,
    save_contact,
    get_phone
)

from contact_logic import (
    CSV_TEMPLATE, contact_label, task_contact_counts,
    normalize_name, normalize_phone, normalize_email,
)
from contact_store import import_contacts_csv, assign_employee_id, duplicate_phone

from database import (
    contacts_collection,
    tasks_collection
)


# =========================================
# STATISTICS CARD
# =========================================

def contact_stat(label, value, icon, color):

    st.html(f"""
        <div class="marine-compact-stat">
            <div class="compact-stat-heading">
                <span style="color:{color};">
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
# CONTACT CARD
# =========================================

def display_contact(contact, task_counts):

    name = contact.get("name", "Unknown").title()

    phone = get_phone(contact)

    initials = "".join(
        word[0] for word in name.split()[:2]
    ).upper()

    assigned_tasks = task_counts.get(
        contact.get("employee_id"), 0
    )

    email = contact.get("email", "")

    email_html = ""

    if email:
        email_html = f"""
            <div class="marine-contact-detail">
                {escape(str(email))}
            </div>
        """

    st.html(f"""
        <div class="marine-contact-card">

            <div class="marine-contact-header">

                <div class="marine-contact-avatar">
                    {escape(initials)}
                </div>

                <div class="marine-contact-identity">

                    <div class="marine-contact-name">
                        {escape(name)}
                    </div>
                    <div class="marine-contact-detail">
                        Employee ID: {escape(str(contact.get("employee_id") or "Not assigned"))}
                    </div>

                    <div class="marine-contact-detail">
                        {escape(str(phone))}
                    </div>

                    {email_html}

                </div>

            </div>

            <div class="marine-contact-footer">

                <span>Assigned Tasks</span>

                <strong>{assigned_tasks}</strong>

            </div>

        </div>
    """)


# =========================================
# MANUAL CONTACT MANAGEMENT
# =========================================

CONTACT_CALL_LOCKS = ["calling", "scheduled", "retry_scheduled", "followup_scheduled",
                      "awaiting_analysis", "analyzing"]


def contact_has_pending_call(contact):
    """Do not modify recipients with an active or authorized communication."""
    references = [{"contact_record_id": contact["_id"]}]
    if contact.get("employee_id"):
        references.append({"employee_id": contact["employee_id"]})
    if contact.get("name"):
        references.append({"name": contact["name"], "employee_id": {"$in": [None, ""]}})
    return tasks_collection.find_one({
        "$and": [
            {"$or": references},
            {"$or": [
                {"communication_status": {"$in": CONTACT_CALL_LOCKS}},
                {"status": "calling"},
                {"auto_call_enabled": True},
            ]},
        ]
    }) is not None


def contact_snapshot_guard(contact):
    # Target only the selected MongoDB record, and reject stale submissions.
    return {"_id": contact["_id"], **{
        field: contact.get(field)
        for field in ("employee_id", "name", "phone_no", "phone", "email")
    }}


def contact_edit_fields(contact, name, phone, email):
    name = normalize_name(name)
    if not name:
        raise ValueError("Full name is required.")
    phone = normalize_phone(phone)
    email = normalize_email(email)
    if duplicate_phone(contacts_collection, phone, exclude=contact["_id"]):
        raise ValueError("This phone number belongs to another contact.")
    return {"name": name, "phone_no": phone, "email": email}


def manage_contact_card(contact):
    """Manual controls for one contact, keyed by its immutable database ID."""
    record_key = str(contact["_id"])
    state_key = "marine_contact_manage_action"
    edit_col, delete_col = st.columns(2)
    if edit_col.button("Edit", icon=":material/edit:", width="stretch",
                       key=f"contact_edit_{record_key}"):
        st.session_state[state_key] = (record_key, "edit", dict(contact))
    if delete_col.button("Delete", icon=":material/delete:", width="stretch",
                         key=f"contact_delete_{record_key}"):
        st.session_state[state_key] = (record_key, "delete", dict(contact))

    action = st.session_state.get(state_key)
    if not action or action[0] != record_key:
        return
    # Use the record as it appeared when the action was opened.
    # MongoDB guards reject any relevant changes made in the meantime.
    contact = action[2]

    if action[1] == "edit":
        with st.form(f"contact_edit_form_{record_key}"):
            st.markdown("**Edit contact**")
            st.caption(f"Employee ID: {contact.get('employee_id') or 'Not assigned'} (unchanged)")
            name = st.text_input("Full Name", value=str(contact.get("name") or "").title())
            phone = st.text_input("Phone Number", value=str(get_phone(contact) or ""))
            email = st.text_input("Email (optional)", value=str(contact.get("email") or ""))
            save_col, cancel_col = st.columns(2)
            save = save_col.form_submit_button("Save changes", type="primary", use_container_width=True)
            cancel = cancel_col.form_submit_button("Cancel", use_container_width=True)
        if cancel:
            st.session_state.pop(state_key, None)
            st.rerun()
        if save:
            try:
                fields = contact_edit_fields(contact, name, phone, email)
                if contact_has_pending_call(contact):
                    st.warning("This contact has an active, scheduled or analyzing call. Wait for it to finish or cancel the scheduled call first.")
                    return
                result = contacts_collection.update_one(
                    contact_snapshot_guard(contact),
                    {"$set": fields, "$unset": {"phone": ""}},
                )
            except ValueError as error:
                st.warning(str(error))
            except Exception:
                st.error("Unable to update the contact. Check the directory before retrying.")
            else:
                if not result.matched_count:
                    st.warning("The contact has changed or was removed. Reopen the editor and try again.")
                else:
                    st.session_state["marine_contact_manage_notice"] = "Contact updated successfully."
                    st.session_state.pop(state_key, None)
                    st.rerun()
        return

    with st.container(border=True):
        st.warning(f"Delete {contact_label(contact)}? This cannot be undone. Existing task records will not be deleted.")
        confirmed = st.checkbox("I confirm deletion of this contact.",
                               key=f"contact_delete_confirm_{record_key}")
        confirm_col, cancel_col = st.columns(2)
        if cancel_col.button("Cancel", width="stretch", key=f"contact_delete_cancel_{record_key}"):
            st.session_state.pop(state_key, None)
            st.rerun()
        if confirm_col.button("Confirm delete", type="primary", disabled=not confirmed,
                              width="stretch", key=f"contact_delete_execute_{record_key}"):
            try:
                if contact_has_pending_call(contact):
                    st.warning("Cannot delete a contact with an active, scheduled or analyzing call. Wait or cancel the scheduled call first.")
                    return
                result = contacts_collection.delete_one(contact_snapshot_guard(contact))
            except Exception:
                st.error("Unable to delete the contact. Check the directory before retrying.")
            else:
                if not result.deleted_count:
                    st.warning("The contact has changed or no longer exists. Reopen the directory.")
                else:
                    st.session_state["marine_contact_manage_notice"] = "Contact deleted successfully."
                    st.session_state.pop(state_key, None)
                    st.rerun()


# =========================================
# AI CONTACT ASSISTANT
# =========================================

def process_contact_request(prompt, direct_result=None):

    st.session_state.marine_contact_messages.append({
        "role": "user",
        "content": prompt
    })

    try:

        if direct_result is not None:

            result = direct_result

        else:

            with st.spinner(
                "Marine is processing your request..."
            ):

                result = agentic_contacts(
                    input_list=[
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                )

    except Exception as error:

        print("CONTACT AGENT ERROR:", error)

        result = (
            "Unable to complete your request. "
            "Please check the Contact Directory "
            "before retrying."
        )

    st.session_state.marine_contact_messages.append({
        "role": "assistant",
        "content": str(result)
    })

    st.rerun()


# =========================================
# MAIN CONTACTS PAGE
# =========================================

def page_contacts():

    if "marine_contact_messages" not in st.session_state:

        st.session_state.marine_contact_messages = []

    contacts = list(
        contacts_collection.find().sort("name", 1)
    )

    tasks = list(tasks_collection.find({}, {"name": 1, "employee_id": 1, "contact_record_id": 1}))
    task_counts, _ = task_contact_counts(contacts, tasks)
    assigned_contacts = len(task_counts)

    recent_contacts = 0

    cutoff = datetime.now() - timedelta(days=7)

    for contact in contacts:

        created_at = contact.get("created_at")

        if isinstance(created_at, datetime):

            comparison_cutoff = cutoff

            if created_at.tzinfo is not None:
                comparison_cutoff = datetime.now(
                    created_at.tzinfo
                ) - timedelta(days=7)

            if created_at >= comparison_cutoff:
                recent_contacts += 1

    # =====================================
    # PAGE HEADER
    # =====================================

    st.title("Contacts")

    st.caption(
        "Manage your network and simplify communication."
    )

    # =====================================
    # HERO SECTION
    # =====================================

    st.html("""
        <div class="marine-hero marine-contacts-hero">

            <div class="marine-contacts-hero-content">

                <div class="marine-eyebrow">
                    MARINE CONTACT INTELLIGENCE
                </div>

                <div class="marine-hero-title">
                    Connections that matter.
                </div>

                <p class="marine-contacts-description">
                    Build your network, organize your
                    contacts, and make every delegation
                    effortless.
                </p>

            </div>

            <div class="marine-network-visual">

                <div class="marine-network-orbit"></div>

                <div class="marine-network-center">
                    M
                </div>

                <div class="marine-network-node node-one">
                    <span></span>
                </div>

                <div class="marine-network-node node-two">
                    <span></span>
                </div>

                <div class="marine-network-node node-three">
                    <span></span>
                </div>

                <div class="marine-network-node node-four">
                    <span></span>
                </div>

            </div>

        </div>
    """)

    st.write("")

    # =====================================
    # STATISTICS
    # =====================================

    c1, c2, c3 = st.columns(3)

    with c1:

        contact_stat(
            "Total Contacts",
            len(contacts),
            "◉",
            "#0891B2"
        )

    with c2:

        contact_stat(
            "Assigned Contacts",
            assigned_contacts,
            "✓",
            "#10B981"
        )

    with c3:

        contact_stat(
            "Recent Contacts",
            recent_contacts,
            "+",
            "#0D9488"
        )

    st.write("")

    # =====================================
    # PAGE TABS
    # =====================================

    assistant_tab, directory_tab, add_tab, csv_tab = st.tabs([
        "AI Contact Assistant",
        "Contact Directory",
        "Add Contact",
        "Import CSV"
    ])

    # =====================================
    # AI CONTACT ASSISTANT
    # =====================================

    with assistant_tab:

        st.subheader("Manage contacts with AI")

        st.caption(
            "Add, find, update and organize your "
            "contacts using natural language."
        )

        with st.container(border=True):

            st.markdown("**Quick Actions**")

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Show All Contacts",
                    icon=":material/group:",
                    use_container_width=True
                ):

                    process_contact_request(
                        "Show all contacts",
                        direct_result=list_contact()
                    )

                if st.button(
                    "Find a Contact",
                    icon=":material/search:",
                    use_container_width=True
                ):

                    st.info(
                        "Try: Find contact with ID EMP001"
                    )

            with col2:

                if st.button(
                    "Add a Contact",
                    icon=":material/person_add:",
                    use_container_width=True
                ):

                    st.info(
                        "Try: Save employee EMP001 named "
                        "Alex with phone number..."
                    )

                if st.button(
                    "Update Contact",
                    icon=":material/edit:",
                    use_container_width=True
                ):

                    st.info(
                        "Try: Update EMP001's phone "
                        "number to..."
                    )

        st.write("")

        left, right = st.columns([4, 1])

        with left:

            st.markdown("**Conversation**")

        with right:

            if st.button(
                "Clear Chat",
                icon=":material/delete:",
                use_container_width=True
            ):

                st.session_state.marine_contact_messages = []

                st.rerun()

        if not st.session_state.marine_contact_messages:

            with st.chat_message(
                "assistant",
                avatar=":material/auto_awesome:"
            ):

                st.markdown(
                    "Hello! I'm your Marine Contact Assistant. "
                    "I can help you save, search, update "
                    "and manage your contacts."
                )

        for message in (
            st.session_state.marine_contact_messages
        ):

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

        user_input = st.chat_input(
            "Ask Marine to manage your contacts...",
            key="marine_contact_chat"
        )

        if user_input:

            process_contact_request(user_input)

    # =====================================
    # CONTACT DIRECTORY
    # =====================================

    with directory_tab:

        st.subheader("Contact Directory")

        st.caption(
            "Browse, edit or delete your saved contacts."
        )
        if st.session_state.get("marine_contact_manage_notice"):
            st.success(st.session_state.pop("marine_contact_manage_notice"))

        search = st.text_input(
            "Search contacts",
            placeholder="Search by Employee ID, name, phone or email...",
            label_visibility="collapsed",
            key="marine_contact_search"
        )

        sort_option = st.selectbox(
            "Sort contacts",
            [
                "Name: A to Z",
                "Name: Z to A",
                "Employee ID",
                "Most Assigned Tasks"
            ]
        )

        filtered_contacts = contacts.copy()

        if search:

            query = search.lower().strip()

            filtered_contacts = [
                contact for contact in filtered_contacts
                if query in str(
                    contact.get("name", "")
                ).lower()
                or query in str(contact.get("employee_id") or "").lower()
                or query in str(
                    get_phone(contact)
                ).lower()
                or query in str(
                    contact.get("email", "")
                ).lower()
            ]

        if sort_option == "Name: Z to A":

            filtered_contacts.sort(
                key=lambda c: c.get("name", ""),
                reverse=True
            )

        elif sort_option == "Employee ID":
            filtered_contacts.sort(key=lambda c: str(c.get("employee_id") or ""))

        elif sort_option == "Most Assigned Tasks":

            filtered_contacts.sort(
                key=lambda c: task_counts.get(
                    c.get("employee_id"), 0
                ),
                reverse=True
            )

        legacy = {str(c["_id"]): c for c in contacts if not c.get("employee_id")}
        if legacy:
            with st.expander("Assign Employee IDs to existing contacts"):
                st.info("Your previous contacts are preserved. Enter their actual Employee IDs before assigning new tasks to them.")
                with st.form("legacy_contact_id"):
                    selected = st.selectbox("Existing contact", list(legacy),
                        format_func=lambda key: f"{contact_label(legacy[key])} — {get_phone(legacy[key])}",
                        index=None, placeholder="Select a contact")
                    new_id = st.text_input("Employee ID", placeholder="EMP001")
                    if st.form_submit_button("Assign Employee ID"):
                        if selected is None:
                            st.warning("Select an existing contact.")
                        else:
                            try:
                                assign_employee_id(contacts_collection, legacy[selected]["_id"], new_id)
                            except ValueError as error:
                                st.warning(str(error))
                            except Exception:
                                st.error("Unable to assign Employee ID. Check the directory before retrying.")
                            else:
                                st.session_state["legacy_contact_notice"] = "Employee ID assigned."
                                st.rerun()
        if st.session_state.get("legacy_contact_notice"):
            st.success(st.session_state.pop("legacy_contact_notice"))

        st.caption(
            f"{len(filtered_contacts)} contacts found"
        )

        if not filtered_contacts:

            st.info("No matching contacts found.")

        for index in range(
            0, len(filtered_contacts), 2
        ):

            columns = st.columns(2)

            for column, contact in zip(
                columns,
                filtered_contacts[index:index + 2]
            ):

                with column:

                    display_contact(
                        contact,
                        task_counts
                    )
                    manage_contact_card(contact)

    # =====================================
    # MANUAL ADD CONTACT
    # =====================================

    with add_tab:

        st.subheader("Add a New Contact")

        st.caption(
            "Save contact details directly without "
            "using the AI assistant."
        )

        with st.container(border=True):

            with st.form(
                "marine_add_contact",
                clear_on_submit=False
            ):

                employee_id = st.text_input(
                    "Employee ID",
                    placeholder="EMP001"
                )

                name = st.text_input(
                    "Full Name",
                    placeholder="Enter contact name"
                )

                phone = st.text_input(
                    "Phone Number",
                    placeholder="+91XXXXXXXXXX"
                )

                email = st.text_input("Email (optional)", placeholder="name@example.com")

                submitted = st.form_submit_button(
                    "Save Contact",
                    type="primary",
                    icon=":material/person_add:",
                    use_container_width=True
                )

                if submitted:

                    if not employee_id.strip() or not name.strip() or not phone.strip():

                        st.warning(
                            "Please enter Employee ID, name and phone number."
                        )

                    else:

                        try:

                            result = save_contact({
                                "employee_id": employee_id,
                                "name": name,
                                "phone": phone,
                                "email": email
                            })

                            if "Contact Saved Successfully" in result:

                                st.session_state[
                                    "marine_contact_notice"
                                ] = result

                                st.rerun()

                            else:

                                st.warning(result)

                        except Exception as error:

                            print("SAVE CONTACT ERROR:", error)

                            st.error(
                                "Unable to save contact. "
                                "Check the directory before retrying."
                            )

            if "marine_contact_notice" in st.session_state:

                st.success(
                    st.session_state.pop(
                        "marine_contact_notice"
                    )
                )
    with csv_tab:
        st.subheader("Import Contacts from CSV")
        st.caption("Employee ID, Name and Phone are required; Email is optional. Duplicate IDs and saved phone numbers are skipped.")
        st.download_button(
            "Download Example CSV",
            data=CSV_TEMPLATE,
            file_name="contacts_template.csv",
            mime="text/csv",
            icon=":material/download:",
        )
        uploaded = st.file_uploader("Upload your CSV file", type=["csv"], key="contacts_csv")
        if st.button("Import Contacts", type="primary", disabled=uploaded is None,
                     icon=":material/upload:"):
            st.session_state.pop("contacts_csv_report", None)
            try:
                st.session_state["contacts_csv_report"] = import_contacts_csv(
                    contacts_collection, uploaded.getvalue()
                )
            except ValueError as error:
                st.error(str(error))
            except Exception:
                st.error("Import stopped due to a database error. Some rows may have been saved. Check the Contact Directory before retrying.")
            else:
                st.rerun()

        report = st.session_state.get("contacts_csv_report")
        if report:
            added = sum(row["Status"] == "Added" for row in report)
            invalid = sum(row["Status"] == "Invalid" for row in report)
            duplicates = sum(row["Status"] == "Duplicate" for row in report)
            if added:
                st.success(f"{added} contact(s) added successfully.")
            if invalid or duplicates:
                st.warning(f"{invalid} invalid and {duplicates} duplicate record(s) skipped.")
            a, b, c = st.columns(3)
            a.metric("Added", added)
            b.metric("Invalid", invalid)
            c.metric("Duplicate", duplicates)
            st.dataframe(report, hide_index=True, width="stretch")
            if st.button("Clear Import Report"):
                st.session_state.pop("contacts_csv_report", None)
                st.rerun()
