"""MongoDB connection and index setup. No SQL needed."""
from pymongo import MongoClient, ASCENDING


def connect_db(uri, database_name):
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command('ping')
        database = client[database_name]
        indexes = database.users.index_information()
        for name, spec in indexes.items():
            if spec.get('key') == [('username', 1)] and spec.get('unique') and not spec.get('sparse') and not spec.get('partialFilterExpression'):
                raise RuntimeError('Legacy username index found. See INSTRUCTIONS.md: existing database migration.')
        email_indexes = [spec for spec in indexes.values() if spec.get('key') == [('email', 1)]]
        if not any(spec.get('unique') for spec in email_indexes):
            if email_indexes:
                raise RuntimeError('A non-unique email index exists. See INSTRUCTIONS.md: existing database migration.')
            database.users.create_index('email', unique=True, partialFilterExpression={'email': {'$type': 'string'}})
        database.events.create_index([('event_date', ASCENDING), ('event_time', ASCENDING)])
        database.events.create_index('teacher_id')
        return database
    except Exception:
        client.close()
        raise
