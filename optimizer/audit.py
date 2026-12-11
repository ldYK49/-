from .models import AuditLog


def log_action(user, action: str, entity_type: str = 'Система', details: str = ''):
    username = ''
    actor = None
    if user is not None and getattr(user, 'is_authenticated', False):
        actor = user
        username = user.get_username()
    elif isinstance(user, str):
        username = user

    AuditLog.objects.create(
        user=actor,
        username_snapshot=username or 'Гость',
        action=action,
        entity_type=entity_type,
        details=details,
    )