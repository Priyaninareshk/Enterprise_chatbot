import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(mongo_uri)

db = client["enterprise_chatbot"]

users_collection = db["users"]

documents_collection = db["documents"]

chat_collection = db["chat_history"]

departments_collection = db["departments"]
