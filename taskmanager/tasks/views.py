"""Plain Django views returning JSON (ПР 1–2), reading tasks from the database (ПР 3)."""
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Task


def as_json(data, status=200, safe=True):
    """JsonResponse that keeps Cyrillic readable instead of \\uXXXX escapes."""
    return JsonResponse(data, status=status, safe=safe, json_dumps_params={'ensure_ascii': False})


def error(status, code, detail):
    return as_json({'error': code, 'detail': detail}, status=status)


@require_GET
def health(request):
    """ПР 1: the server is up."""
    return as_json({'status': 'ok'})


@require_GET
def index(request):
    return as_json({
        'project': 'taskmanager',
        'endpoints': ['/health/', '/about/', '/tasks/', '/tasks/<id>/', '/echo/', '/admin/'],
    })


@require_GET
def about(request):
    return as_json({
        'name': 'Task Manager',
        'description': 'Учебный проект курса Backend Framework Django: задачи со статусом и приоритетом.',
    })


@require_GET
def task_list(request):
    """GET /tasks/?status=todo&priority=high — newest first."""
    tasks = Task.objects.all()
    for field, choices in (('status', Task.Status.values), ('priority', Task.Priority.values)):
        value = request.GET.get(field)
        if value:
            if value not in choices:
                return error(400, 'invalid_filter', f'{field}: допустимо {", ".join(choices)}')
            tasks = tasks.filter(**{field: value})
    data = [t.as_dict() for t in tasks]
    return as_json({'count': len(data), 'results': data})


@require_GET
def task_detail(request, task_id):
    task = Task.objects.filter(pk=task_id).first()
    if task is None:
        return error(404, 'not_found', f'Задача {task_id} не найдена')
    return as_json(task.as_dict())


@csrf_exempt  # ПР 2: only this study route is exempt; CSRF stays on for everything else
@require_POST
def echo(request):
    """POST /echo/ returns the JSON body unchanged; broken JSON gives 400."""
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return error(400, 'invalid_json', f'Тело запроса не является JSON: {exc}')
    return as_json(data, safe=False)


def not_found(request, exception=None):
    return error(404, 'not_found', 'Такого адреса нет')
