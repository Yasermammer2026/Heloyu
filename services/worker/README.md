# Worker

The Celery worker and Celery Beat share the backend codebase in [`services/api`](../api). There is no separate worker project.

Both run from the same `heloyu-api` image as the API, with different commands (see `compose.yaml`):

```bash
celery -A heloyu.worker worker --loglevel INFO   # executes tasks
celery -A heloyu.worker beat --loglevel INFO     # schedules periodic tasks
```

Tasks live next to the business module that owns them (`heloyu/modules/<module>/tasks.py`) and are registered in `heloyu/infrastructure/celery_app.py`.
