"""Run this before app.py to verify Atlas without exposing credentials."""
import os
from pathlib import Path
from dotenv import load_dotenv
from pymongo.errors import PyMongoError
from db import connect_db

load_dotenv(Path(__file__).resolve().parent / '.env')
uri = os.getenv('MONGODB_URI','')
if not uri or 'YOUR_CLUSTER' in uri or 'USERNAME:PASSWORD' in uri:
    raise SystemExit('Configure MONGODB_URI in backend/.env first.')
try:
    database = connect_db(uri, os.getenv('MONGODB_DB','ruralrise_premium'))
    print('MongoDB connected. Database and indexes ready.')
    database.client.close()
except RuntimeError as error:
    raise SystemExit(str(error)) from None
except PyMongoError as error:
    raise SystemExit('Connection failed. Check URI, user, IP access list and internet. (' + type(error).__name__ + ')') from None
