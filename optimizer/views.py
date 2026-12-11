from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .audit import log_action
from .charts import make_allocation_chart, make_ga_convergence_chart
from .export import generate_excel_report, generate_word_report
from .forms import BudgetForm, RegisterForm
from .models import SavedCalculation
from .solvers.approximate import solve_approximate
from .solvers.exact import solve_exact


def _require_auth(request):
    if not request.user.is_authenticated:
        return redirect('login')
    return None


def index(request):
    guard = _require_auth(request)
    if guard:
        return guard
    form = BudgetForm()
    return render(request, 'optimizer/index.html', {'form': form})


def register(request):
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            User = get_user_model()
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                password=form.cleaned_data['password1'],
            )
            login(request, user)
            log_action(
                user,
                action='Регистрация',
                entity_type='Пользователь',
                details=f'Зарегистрирован аккаунт {user.username}',
            )
            return redirect('index')
    else:
        form = RegisterForm()

    return render(request, 'optimizer/register.html', {'form': form})


def solve(request):
    guard = _require_auth(request)
    if guard:
        return guard

    if request.method != 'POST':
        saved = request.session.get('report_data')
        if saved:
            context = {
                'form': BudgetForm(),
                'algorithm': saved.get('algorithm'),
                'exact': saved.get('exact'),
                'approx': saved.get('approx'),
                'diff': saved.get('diff'),
                'budget': saved.get('budget'),
                'profit': saved.get('profit'),
            }
            return render(request, 'optimizer/result.html', context)
        return redirect('index')

    form = BudgetForm(request.POST)
    if not form.is_valid():
        return render(request, 'optimizer/index.html', {'form': form})

    d = form.cleaned_data
    algorithm = d['algorithm']
    profit = {
        'tv': float(d['profit_tv']),
        'radio': float(d['profit_radio']),
        'paper': float(d['profit_paper']),
        'poster': float(d['profit_poster']),
    }
    budget = float(d['total_budget'])
    tv_max = float(d['tv_share_max']) * budget
    poster_max = float(d['poster_share_max']) * budget
    radio_ratio = float(d['radio_ratio'])

    exact = None
    approx = None

    if algorithm in ('both', 'exact'):
        exact = solve_exact(profit, budget, tv_max, poster_max, radio_ratio)
        if exact and exact.get('success'):
            exact['profit'] = float(exact['profit'])
            exact['x'] = {k: float(v) for k, v in exact['x'].items()}
            exact['shares'] = {k: float(v) for k, v in exact['shares'].items()}

    if algorithm in ('both', 'approx'):
        approx = solve_approximate(
            profit,
            budget,
            tv_max,
            poster_max,
            radio_ratio,
            pop_size=d['pop_size'] or 200,
            ngen=d['ngen'] or 150,
            stop_criterion=d['stop_criterion'] or 'generations',
            stagnation_gens=d['stagnation_gens'] or 25,
        )

    diff = None
    if exact and approx and exact.get('success') and approx.get('success'):
        diff = {
            'profit_exact': float(exact['profit']),
            'profit_approx': float(approx['profit']),
            'profit_diff': round(float(exact['profit']) - float(approx['profit']), 2),
            'profit_diff_pct': round(
                (float(exact['profit']) - float(approx['profit'])) / float(exact['profit']) * 100, 4
            ) if exact['profit'] else 0.0,
            'x_diff': {k: round(float(exact['x'][k]) - float(approx['x'][k]), 2) for k in exact['x']},
            'shares_diff': {k: round(float(exact['shares'][k]) - float(approx['shares'][k]), 2) for k in exact['shares']},
        }

    context = {
        'form': form,
        'algorithm': algorithm,
        'exact': exact,
        'approx': approx,
        'diff': diff,
        'budget': budget,
        'profit': profit,
    }

    request.session['report_data'] = {
        'algorithm': algorithm,
        'exact': exact,
        'approx': approx,
        'diff': diff,
        'budget': budget,
        'profit': profit,
    }

    log_action(
        request.user,
        action='Запуск расчёта',
        entity_type='Оптимизация',
        details=f'Режим: {algorithm}, бюджет: {budget}',
    )

    return render(request, 'optimizer/result.html', context)


@require_POST
def save_calculation(request):
    guard = _require_auth(request)
    if guard:
        return guard

    data = request.session.get('report_data')
    if not data:
        messages.error(request, 'Нет данных расчёта для сохранения.')
        return redirect('index')

    title = (request.POST.get('title') or '').strip() or 'Расчёт бюджета'
    exact = data.get('exact')
    approx = data.get('approx')

    calc = SavedCalculation.objects.create(
        user=request.user,
        title=title,
        method=data.get('algorithm') or 'both',
        budget=float(data['budget']),
        exact_profit=float(exact['profit']) if exact and exact.get('success') else None,
        approx_profit=float(approx['profit']) if approx and approx.get('success') else None,
        snapshot={
            'algorithm': data.get('algorithm'),
            'budget': data.get('budget'),
            'profit': data.get('profit'),
            'exact': exact,
            'approx': approx,
            'diff': data.get('diff'),
        },
    )
    log_action(
        request.user,
        action='Сохранение расчёта',
        entity_type='Расчёт',
        details=f'Сохранён расчёт «{calc.title}» (ID={calc.id})',
    )
    messages.success(request, f'Расчёт «{calc.title}» сохранён.')
    return redirect('solve')


def my_calculations(request):
    guard = _require_auth(request)
    if guard:
        return guard

    calcs = SavedCalculation.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'optimizer/my_calculations.html', {'calculations': calcs})


def open_saved_calculation(request, calc_id):
    guard = _require_auth(request)
    if guard:
        return guard

    calc = get_object_or_404(SavedCalculation, pk=calc_id, user=request.user)
    snap = calc.snapshot or {}

    if 'exact' in snap or 'approx' in snap:
        report_data = {
            'algorithm': snap.get('algorithm', calc.method),
            'exact': snap.get('exact'),
            'approx': snap.get('approx'),
            'diff': snap.get('diff'),
            'budget': snap.get('budget', calc.budget),
            'profit': snap.get('profit', {'tv': 0, 'radio': 0, 'paper': 0, 'poster': 0}),
        }
    else:
        # Совместимость со старыми записями, где сохранялись только exact_x / approx_x
        b = calc.budget or 1.0
        exact_x = snap.get('exact_x')
        approx_x = snap.get('approx_x')
        exact_obj = None
        approx_obj = None
        if exact_x and calc.exact_profit is not None:
            exact_obj = {
                'success': True,
                'message': f'Загружено из сохранённого расчёта «{calc.title}»',
                'profit': calc.exact_profit,
                'x': exact_x,
                'shares': {k: round(float(v) / b * 100, 2) for k, v in exact_x.items()},
                'steps': [],
            }
        if approx_x and calc.approx_profit is not None:
            approx_obj = {
                'success': True,
                'message': f'Загружено из сохранённого расчёта «{calc.title}»',
                'profit': calc.approx_profit,
                'x': approx_x,
                'shares': {k: round(float(v) / b * 100, 2) for k, v in approx_x.items()},
                'steps': [],
            }
        report_data = {
            'algorithm': calc.method,
            'exact': exact_obj,
            'approx': approx_obj,
            'diff': None,
            'budget': calc.budget,
            'profit': snap.get('profit', {'tv': 0, 'radio': 0, 'paper': 0, 'poster': 0}),
        }

    request.session['report_data'] = report_data
    messages.info(request, f'Открыт сохранённый расчёт «{calc.title}».')
    return redirect('solve')


@require_POST
def delete_saved_calculation(request, calc_id):
    guard = _require_auth(request)
    if guard:
        return guard

    calc = get_object_or_404(SavedCalculation, pk=calc_id, user=request.user)
    title = calc.title
    calc.delete()
    log_action(
        request.user,
        action='Удаление своего расчёта',
        entity_type='Расчёт',
        details=f'Пользователь удалил свой расчёт «{title}»',
    )
    messages.success(request, f'Расчёт «{title}» удалён.')
    return redirect('my_calculations')


def chart_allocation(request):
    guard = _require_auth(request)
    if guard:
        return guard
    data = request.session.get('report_data')
    if not data:
        return redirect('index')
    png = make_allocation_chart(data.get('exact'), data.get('approx'))
    return HttpResponse(png, content_type='image/png')


def chart_ga(request):
    guard = _require_auth(request)
    if guard:
        return guard
    data = request.session.get('report_data')
    if not data or not data.get('approx'):
        return HttpResponse(status=404)
    png = make_ga_convergence_chart(data['approx'])
    if not png:
        return HttpResponse(status=404)
    return HttpResponse(png, content_type='image/png')


def export_word(request):
    guard = _require_auth(request)
    if guard:
        return guard
    data = request.session.get('report_data')
    if not data:
        return redirect('index')
    buffer = generate_word_report(
        data.get('exact'), data.get('approx'), data.get('diff'), data['budget'], data['profit']
    )
    response = HttpResponse(
        buffer.read(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )
    response['Content-Disposition'] = 'attachment; filename="budget_report.docx"'
    return response


def export_excel(request):
    guard = _require_auth(request)
    if guard:
        return guard
    data = request.session.get('report_data')
    if not data:
        return redirect('index')
    buffer = generate_excel_report(
        data.get('exact'), data.get('approx'), data.get('diff'), data['budget'], data['profit']
    )
    response = HttpResponse(
        buffer.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="budget_report.xlsx"'
    return response