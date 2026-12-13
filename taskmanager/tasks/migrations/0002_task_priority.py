from django.db import migrations, models


class Migration(migrations.Migration):
    """СРСП 1: a new column with a default, so every existing task stays and gets "medium"."""

    dependencies = [('tasks', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='task',
            name='priority',
            field=models.CharField(
                choices=[('low', 'Низкий'), ('medium', 'Средний'), ('high', 'Высокий')],
                default='medium', max_length=10, verbose_name='приоритет'),
        ),
    ]
