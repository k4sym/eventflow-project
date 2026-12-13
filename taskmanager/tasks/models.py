from django.db import models


class Task(models.Model):
    """A to-do item (ПР 3). Priority was added later in its own migration (СРСП 1)."""

    class Status(models.TextChoices):
        TODO = 'todo', 'К выполнению'
        IN_PROGRESS = 'in_progress', 'В работе'
        DONE = 'done', 'Готово'

    class Priority(models.TextChoices):
        LOW = 'low', 'Низкий'
        MEDIUM = 'medium', 'Средний'
        HIGH = 'high', 'Высокий'

    title = models.CharField('название', max_length=200)
    description = models.TextField('описание', blank=True)
    status = models.CharField('статус', max_length=20, choices=Status.choices, default=Status.TODO)
    priority = models.CharField('приоритет', max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    created_at = models.DateTimeField('создана', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'задача'
        verbose_name_plural = 'задачи'

    def __str__(self):
        return self.title

    def as_dict(self):
        return {
            'id': self.pk,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'created_at': self.created_at.isoformat(),
        }
