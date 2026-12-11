import csv
import io
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .audit import log_action
from .models import AuditLog, SavedCalculation

User = get_user_model()


def _staff_required(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, 'Доступ в панель администратора разрешён только администраторам.')
        return redirect('index')
    return None


def admin_dashboard(request, tab='users'):
    denied = _staff_required(request)
    if denied:
        return denied

    if tab not in ('users', 'calculations', 'monitoring', 'audit'):
        tab = 'users'

    user_query = request.GET.get('q', '').strip()
    users_qs = (
        User.objects.annotate(calc_count=Count('saved_calculations'))
        .order_by('-date_joined')
    )
    if user_query:
        users_qs = users_qs.filter(username__icontains=user_query)

    calculations_qs = SavedCalculation.objects.select_related('user').order_by('-created_at')

    action_filter = request.GET.get('action_type', '').strip()
    audit_qs = AuditLog.objects.select_related('user').order_by('-created_at')
    if action_filter:
        audit_qs = audit_qs.filter(action__icontains=action_filter)

    flagged_calcs = []
    for c in calculations_qs[:50]:
        reasons = []
        if c.budget >= 1_000_000:
            reasons.append(f'Крупный бюджет ({c.budget:g})')
        if c.exact_profit and c.approx_profit and c.exact_profit > 0:
            gap_pct = abs(c.exact_profit - c.approx_profit) / c.exact_profit * 100
            if gap_pct >= 10.0:
                reasons.append(f'Отклонение ГА {gap_pct:.2f}%')
        if reasons:
            flagged_calcs.append({'calc': c, 'reasons': ', '.join(reasons)})

    total_users = User.objects.count()
    blocked_users = User.objects.filter(is_active=False).count()
    active_30d = User.objects.filter(last_login__gte=timezone.now() - timedelta(days=30)).count()
    total_calcs = SavedCalculation.objects.count()

    context = {
        'active_tab': tab,
        'users_list': users_qs[:100],
        'user_query': user_query,
        'calculations_list': calculations_qs[:100],
        'audit_list': audit_qs[:200],
        'flagged_calcs': flagged_calcs,
        'action_filter': action_filter,
        'stats': {
            'total_users': total_users,
            'blocked_users': blocked_users,
            'active_30d': active_30d,
            'total_calcs': total_calcs,
            'flagged_count': len(flagged_calcs),
        },
    }
    return render(request, 'optimizer/admin_panel.html', context)


@require_POST
def admin_toggle_user_active(request, user_id):
    denied = _staff_required(request)
    if denied:
        return denied

    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, 'Нельзя заблокировать собственный аккаунт.')
        return redirect('admin_panel_tab', tab='users')

    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    state_label = 'активирован' if target.is_active else 'заблокирован'

    log_action(
        request.user,
        action='Изменение статуса аккаунта',
        entity_type='Пользователь',
        details=f'Пользователь «{target.username}» {state_label}',
    )
    messages.success(request, f'Аккаунт «{target.username}» {state_label}.')
    return redirect('admin_panel_tab', tab='users')


@require_POST
def admin_toggle_staff(request, user_id):
    denied = _staff_required(request)
    if denied:
        return denied

    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, 'Нельзя снять права администратора с самого себя.')
        return redirect('admin_panel_tab', tab='users')

    target.is_staff = not target.is_staff
    target.save(update_fields=['is_staff'])
    role_label = 'назначен администратором' if target.is_staff else 'переведён в обычные пользователи'

    log_action(
        request.user,
        action='Изменение роли',
        entity_type='Пользователь',
        details=f'Пользователь «{target.username}» {role_label}',
    )
    messages.success(request, f'Пользователь «{target.username}» {role_label}.')
    return redirect('admin_panel_tab', tab='users')


@require_POST
def admin_reset_password(request, user_id):
    denied = _staff_required(request)
    if denied:
        return denied

    target = get_object_or_404(User, pk=user_id)
    new_password = (request.POST.get('new_password') or '').strip()
    if len(new_password) < 8:
        messages.error(request, 'Новый пароль должен содержать не менее 8 символов.')
        return redirect('admin_panel_tab', tab='users')

    target.set_password(new_password)
    target.save(update_fields=['password'])

    log_action(
        request.user,
        action='Сброс пароля',
        entity_type='Пользователь',
        details=f'Администратор задал новый пароль для «{target.username}»',
    )
    messages.success(request, f'Пароль для «{target.username}» обновлён.')
    return redirect('admin_panel_tab', tab='users')


@require_POST
def admin_delete_user(request, user_id):
    denied = _staff_required(request)
    if denied:
        return denied

    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, 'Нельзя удалить собственную учётную запись администратора.')
        return redirect('admin_panel_tab', tab='users')

    deleted_name = target.username
    target.delete()
    log_action(
        request.user,
        action='Удаление пользователя',
        entity_type='Пользователь',
        details=f'Удалён пользователь «{deleted_name}» (ID={user_id})',
    )
    messages.success(request, f'Пользователь «{deleted_name}» удалён.')
    return redirect('admin_panel_tab', tab='users')


@require_POST
def admin_delete_calculation(request, calc_id):
    denied = _staff_required(request)
    if denied:
        return denied

    calc = get_object_or_404(SavedCalculation, pk=calc_id)
    title = calc.title
    owner = calc.user.username
    calc.delete()
    log_action(
        request.user,
        action='Удаление расчёта',
        entity_type='Расчёт',
        details=f'Удалён расчёт «{title}» пользователя {owner} (ID={calc_id})',
    )
    messages.success(request, f'Расчёт «{title}» удалён.')
    return redirect('admin_panel_tab', tab='calculations')


def admin_export_audit_csv(request):
    denied = _staff_required(request)
    if denied:
        return denied

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=';')
    writer.writerow(['Время', 'Пользователь', 'Действие', 'Объект', 'Подробности'])

    for row in AuditLog.objects.select_related('user').order_by('-created_at')[:500]:
        writer.writerow([
            row.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            row.user.username if row.user else row.username_snapshot,
            row.action,
            row.entity_type,
            row.details,
        ])

    response = HttpResponse(buf.getvalue().encode('utf-8-sig'), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="audit_log.csv"'
    return response