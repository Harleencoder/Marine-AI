import json
from pymongo import MongoClient
from pymongo.server_api import ServerApi
from config import MONGODB_URI,DB_Name

#Datbase References to perform direct CRUD Operations
mongo_client = MongoClient(MONGODB_URI, server_api=ServerApi('1'))
db = mongo_client[DB_Name]
tasks_collection = db['tasks']
contacts_collection = db['contacts']


class DBHelper:

    def __init__(self , db_name = 'Delegate_AI_Project'):
        self.client = MongoClient(MONGODB_URI, server_api=ServerApi('1'))
        self.db = self.client[db_name]
        print('[DBHelper] Connection Created')

    def select_collection(self , collection_name = 'Save_Contacts'):
        self.collection = self.db[collection_name]
        print('[DBHelper]Collection Selected',collection_name)

    def save(self , document):
        inserted_id = self.collection.insert_one(document)
        print('[DBHelper] Document Saved. Id is',inserted_id)

    def save_many(self , documents):
            inserted_id = self.collection.insert_many(documents)
            print('[DBHelper] Documents Saved.')

     # retrieve can be anyname of your choice eg: fetch, query
    def retrieve(self, condition=None):
        # result = self.collection.find()
        result = self.collection.find(condition)
        print('[DBHelper] Documents Retrieved. result is:', result)

        # for document in result:
        #     print(document)

        return result

    def update(self, condition=None, document_to_update=None):
        result = self.collection.update_one(
            condition,
            {
                '$set': document_to_update
            }
        )
        print('[DBHelper] Document Updated', result.modified_count)
        return result


    def delete(self, condition):
        result = self.collection.delete_one(condition)
        print('[DBHelper] Document Deleted', result.deleted_count)
        return result


# This is outside of class
# kind of extra function to save contacts

def save_contacts():
    """Import JSON contacts through the same Employee ID validation as the UI."""
    from contact_store import insert_contact

    with open("contacts.json", encoding="utf-8") as file:
        contacts_to_save = json.load(file)["contacts"]
    for contact in contacts_to_save:
        try:
            insert_contact(contacts_collection, contact)
        except ValueError as error:
            print("Contact skipped:", error)
