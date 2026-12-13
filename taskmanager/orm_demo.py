# ORM commands from ПР 3 and СРСП 1.
# Run: python manage.py shell -c "exec(open('orm_demo.py', encoding='utf-8').read())"
# or paste the lines into python manage.py shell one by one.
from tasks.models import Task

# ПР 3. Create five tasks
for i, status in enumerate(['todo', 'todo', 'in_progress', 'done', 'done'], start=1):
    Task.objects.create(title=f'Задача {i}', description='Создана в Django Shell', status=status)
print('Всего задач:', Task.objects.count())

# Read: one task (get) and a filtered list (filter)
print('get:', Task.objects.get(title='Задача 1'))
print('status=done:', list(Task.objects.filter(status='done').values_list('title', flat=True)))

# Sort by created_at (oldest first)
print('по дате:', list(Task.objects.order_by('created_at').values_list('title', flat=True)[:5]))

# Update one task and delete another
t = Task.objects.get(title='Задача 2')
t.status = 'in_progress'
t.save()
print('Задача 2 теперь:', Task.objects.get(pk=t.pk).status)
Task.objects.filter(title='Задача 5').delete()
print('Задача 5 существует:', Task.objects.filter(title='Задача 5').exists())

# СРСП 1. Two conditions + sort by date (newest first)
qs = Task.objects.filter(status='todo', priority='high').order_by('-created_at')
print('todo + high:', list(qs.values_list('title', flat=True)))
print('SQL:', qs.query)
