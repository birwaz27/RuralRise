"""Run with: python -m unittest -v test_app
Uses a temporary mock MongoDB, not the real Atlas account.
"""
import unittest
from datetime import date, timedelta
import mongomock
from app import create_app, today


class WebsiteTests(unittest.TestCase):
    def setUp(self):
        self.db = mongomock.MongoClient()['test_ruralrise']
        self.db.users.create_index('email', unique=True)
        self.app = create_app(self.db, {'TESTING':True,'SECRET_KEY':'test-only-not-real-secret-1234567890',
            'ADMIN_EMAIL':'admin@example.com','ADMIN_PASSWORD':'test-admin-password','SESSION_COOKIE_SECURE':False})
        self.client = self.app.test_client()

    def post(self, path, **fields):
        with self.client.session_transaction() as s:
            s['csrf_token'] = 'test-token'
        return self.client.post(path, data={**fields,'csrf_token':'test-token'})

    def login(self, email, password):
        return self.post('/login',email=email,password=password)

    def logout(self):
        self.post('/logout')

    def create_teacher(self, email):
        return self.post('/admin/teachers/new',name='Demo Teacher',email=email,
                         institution='Demo school',password='teacher-test-password')

    def register_player(self):
        return self.post('/register',name='Demo Player',email='player01@example.com',
                         password='player-test-password',confirm_password='player-test-password',role='admin')

    def event_data(self):
        day = date.fromisoformat(today())
        return dict(title='Demo Kabaddi',sport='Kabaddi',event_date=str(day+timedelta(days=10)),
                    event_time='10:00',venue='Demo ground',district='Dakshina Kannada',organizer='Demo club',
                    eligibility='Students',deadline=str(day+timedelta(days=5)),description='Demo event',
                    registration_details='Follow official instructions.',registration_url='',source_url='')

    def test_full_workflow(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertTrue(self.login('admin@example.com','test-admin-password').location.endswith('/admin'))
        self.assertEqual(self.create_teacher('teacher01@example.com').status_code,302)
        self.assertEqual(self.create_teacher('teacher02@example.com').status_code,302)
        self.assertEqual(self.db.users.count_documents({'role':'teacher'}),2)
        self.assertEqual(self.client.get('/admin').status_code,200)
        self.logout()
        self.assertTrue(self.login('teacher01@example.com','teacher-test-password').location.endswith('/teacher'))
        self.assertEqual(self.post('/teacher/events/new',**self.event_data()).status_code,302)
        event = self.db.events.find_one()
        event_id = str(event['_id'])
        self.assertEqual(self.client.get('/teacher').status_code,200)
        self.assertEqual(self.client.get(f'/teacher/events/{event_id}/edit').status_code,200)
        updated = self.event_data(); updated['title']='Updated Kabaddi'
        self.assertEqual(self.post(f'/teacher/events/{event_id}/edit',**updated).status_code,302)
        self.logout()
        self.login('teacher02@example.com','teacher-test-password')
        self.assertNotIn(b'Updated Kabaddi',self.client.get('/teacher').data)
        self.assertEqual(self.client.get(f'/teacher/events/{event_id}/edit').status_code,404)
        self.assertEqual(self.post(f'/events/{event_id}/delete').status_code,404)
        self.logout()
        self.assertEqual(self.register_player().status_code,302)
        self.assertEqual(self.db.users.find_one({'email':'player01@example.com'})['role'],'player')
        self.assertTrue(self.login('player01@example.com','player-test-password').location.endswith('/player'))
        self.assertIn(b'Updated Kabaddi',self.client.get('/player?sport=Kabaddi').data)
        self.assertNotIn(b'Updated Kabaddi',self.client.get('/player?sport=Cricket').data)
        self.assertIn(b'Follow official instructions.',self.client.get(f'/events/{event_id}').data)
        self.assertEqual(self.client.get('/admin').status_code,403)
        self.assertEqual(self.client.get('/teacher/events/new').status_code,403)
        self.logout()
        self.login('admin@example.com','test-admin-password')
        self.assertEqual(self.post(f'/events/{event_id}/delete').status_code,302)
        self.assertEqual(self.db.events.count_documents({}),0)

    def test_duplicate_email_and_password(self):
        self.assertEqual(self.register_player().status_code,302)
        self.assertIn(b'already exists',self.register_player().data)
        self.assertNotEqual(self.db.users.find_one()['password_hash'],'player-test-password')
        self.assertIn(b'Incorrect email address',self.login('player01@example.com','wrong-password').data)
        self.login('player01@example.com','player-test-password')
        self.assertEqual(self.post('/account/password',current_password='player-test-password',
            password='new-test-password',confirm_password='new-test-password').status_code,302)
        self.assertTrue(self.login('player01@example.com','new-test-password').location.endswith('/player'))

    def test_expired_events_retained_but_hidden(self):
        self.login('admin@example.com','test-admin-password')
        self.create_teacher('teacher01@example.com')
        self.logout()
        self.login('teacher01@example.com','teacher-test-password')
        self.post('/teacher/events/new',**self.event_data())
        event = self.db.events.find_one()
        event_id = str(event['_id'])
        yesterday = str(date.fromisoformat(today())-timedelta(days=1))
        self.db.events.update_one({'_id':event['_id']},{'$set':{'deadline':yesterday}})
        self.assertIn(b'Expired',self.client.get('/teacher').data)
        self.logout()
        self.register_player()
        self.login('player01@example.com','player-test-password')
        self.assertNotIn(b'Demo Kabaddi',self.client.get('/player').data)
        self.assertEqual(self.client.get(f'/events/{event_id}').status_code,404)
        self.db.events.update_one({'_id':event['_id']},{'$set':{'deadline':today()}})
        self.assertIn(b'Demo Kabaddi',self.client.get('/player').data)
        self.assertEqual(self.db.events.count_documents({}),1)

    def test_invalid_event_and_csrf(self):
        self.assertEqual(self.client.post('/login',data={}).status_code,400)
        self.login('admin@example.com','test-admin-password'); self.create_teacher('teacher01@example.com'); self.logout()
        self.login('teacher01@example.com','teacher-test-password')
        event = self.event_data(); event['registration_url']='javascript:alert(1)'
        self.assertEqual(self.post('/teacher/events/new',**event).status_code,200)
        event = self.event_data(); event['deadline']='2000-01-01'
        self.assertEqual(self.post('/teacher/events/new',**event).status_code,200)
        self.assertEqual(self.db.events.count_documents({}),0)


if __name__ == '__main__':
    unittest.main()
