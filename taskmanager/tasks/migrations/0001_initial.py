from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name='Task',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200, verbose_name='название')),
                ('description', models.TextField(blank=True, verbose_name='описание')),
                ('status', models.CharField(
                    choices=[('todo', 'К выполнению'), ('in_progress', 'В работе'), ('done', 'Готово')],
                    default='todo', max_length=20, verbose_name='статус')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='создана')),
            ],
            options={'verbose_name': 'задача', 'verbose_name_plural': 'задачи', 'ordering': ['-created_at']},
        ),
    ]
