import json

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db.migrations.executor import MigrationExecutor
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase

from .models import Task


class RouteTests(TestCase):
    """ПР 1–2."""

    def test_health(self):
        r = self.client.get('/health/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'status': 'ok'})

    def test_index_and_about(self):
        self.assertIn('/tasks/', self.client.get('/').json()['endpoints'])
        self.assertEqual(self.client.get('/about/').json()['name'], 'Task Manager')

    def test_echo_returns_body(self):
        body = {'a': 1, 'list': [1, 2], 'text': 'привет'}
        r = Client(enforce_csrf_checks=True).post('/echo/', json.dumps(body), content_type='application/json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), body)

    def test_echo_bad_json(self):
        r = self.client.post('/echo/', '{"a": ', content_type='application/json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()['error'], 'invalid_json')

    def test_echo_only_post(self):
        self.assertEqual(self.client.get('/echo/').status_code, 405)

    def test_csrf_still_on_elsewhere(self):
        client = Client(enforce_csrf_checks=True)
        r = client.post('/admin/login/', {'username': 'x', 'password': 'y'})
        self.assertEqual(r.status_code, 403)

    def test_unknown_address_json(self):
        r = self.client.get('/nope/')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()['error'], 'not_found')


class TaskApiTests(TestCase):
    """ПР 2–3: tasks from the database."""

    def setUp(self):
        call_command('seed_tasks', verbosity=0)

    def test_seed_has_twelve(self):
        self.assertEqual(Task.objects.count(), 12)
        call_command('seed_tasks', verbosity=0)
        self.assertEqual(Task.objects.count(), 12)

    def test_list_and_filter(self):
        r = self.client.get('/tasks/')
        self.assertEqual(r.json()['count'], 12)
        done = self.client.get('/tasks/', {'status': 'done', 'priority': 'high'}).json()['results']
        self.assertEqual({t['title'] for t in done}, {'Установить Django', 'Создать проект taskmanager'})
        self.assertEqual(self.client.get('/tasks/', {'status': 'lost'}).status_code, 400)

    def test_detail_and_404(self):
        task = Task.objects.get(title='Модель Task')
        r = self.client.get(f'/tasks/{task.pk}/')
        self.assertEqual(r.json()['status'], 'in_progress')
        r = self.client.get('/tasks/99999/')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()['error'], 'not_found')

    def test_orm_crud(self):
        task = Task.objects.create(title='Новая')
        self.assertEqual((task.status, task.priority), ('todo', 'medium'))
        Task.objects.filter(pk=task.pk).update(status='done')
        self.assertEqual(Task.objects.get(pk=task.pk).status, 'done')
        task.delete()
        self.assertFalse(Task.objects.filter(title='Новая').exists())
        first, last = Task.objects.order_by('created_at').first(), Task.objects.order_by('created_at').last()
        self.assertLessEqual(first.created_at, last.created_at)


class AdminTests(TestCase):
    """ПР 4: the admin with filters and search."""

    def setUp(self):
        call_command('seed_tasks', verbosity=0)
        self.admin = User.objects.create_superuser('boss', 'boss@example.com', 'Test-pass-123')

    def test_admin_needs_login(self):
        self.assertEqual(self.client.get('/admin/tasks/task/').status_code, 302)

    def test_admin_list_search_filter(self):
        self.client.force_login(self.admin)
        r = self.client.get('/admin/tasks/task/', {'q': 'миграции', 'status__exact': 'todo', 'priority__exact': 'high'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Применить миграции')
        self.assertNotContains(r, 'Настроить админку')


class PriorityMigrationTests(TransactionTestCase):
    """СРСП 1: adding priority keeps the tasks that existed before."""

    def test_existing_tasks_survive(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('tasks', '0001_initial')])
        old = executor.loader.project_state([('tasks', '0001_initial')]).apps.get_model('tasks', 'Task')
        old.objects.create(title='Старая задача', status='done')
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate([('tasks', '0002_task_priority')])
        task = Task.objects.get(title='Старая задача')
        self.assertEqual((task.status, task.priority), ('done', 'medium'))
