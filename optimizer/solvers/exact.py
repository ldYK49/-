from scipy.optimize import linprog


def solve_exact(profit, budget, tv_max, poster_max, radio_ratio):
    c = [-profit['tv'], -profit['radio'], -profit['paper'], -profit['poster']]

    A_ub = [
        [1, 1, 1, 1],
        [1, 0, 0, 0],
        [0, 0, 0, 1],
        [radio_ratio, -1, 0, 0],
    ]
    b_ub = [budget, tv_max, poster_max, 0]

    bounds = [(0, None)] * 4
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method='highs')

    if not res.success:
        return {'success': False, 'message': res.message}

    x = res.x
    profit_value = -res.fun

    # --- ШАГ 1: Постановка ---
    steps = [{
        'title': 'Шаг 1. Формирование матрицы ограничений',
        'text': 'Алгоритм перевел текстовые условия задачи в математические неравенства:',
        'data': (
            f'1) Общий бюджет: x1 + x2 + x3 + x4 ≤ {budget}\n'
            f'2) Лимит на ТВ: x1 ≤ {tv_max}\n'
            f'3) Лимит на афиши: x4 ≤ {poster_max}\n'
            f'4) Радио ≥ ½ ТВ: {radio_ratio}*x1 - x2 ≤ 0\n'
            f'Все переменные x1..x4 ≥ 0.'
        )
    }]

    # --- ШАГ 2: Детальный анализ по каждому каналу ---
    channel_analysis = []

    # ТВ
    tv_status = 'исчерпан' if abs(x[0] - tv_max) < 1e-4 else 'не исчерпан'
    channel_analysis.append(
        f'Телевидение (x1): выделено {round(x[0], 2)}. Лимит {tv_status}. (Прибыльность: {profit["tv"]})'
    )

    # Радио
    radio_status = 'достигнут минимум' if abs(x[1] - radio_ratio * x[0]) < 1e-4 else 'выше минимума'
    channel_analysis.append(
        f'Радио (x2): выделено {round(x[1], 2)}. Обязательный минимум {radio_status}. (Прибыльность: {profit["radio"]})'
    )

    # Газеты
    paper_status = 'свободный канал (забрал остаток)' if abs(x[2] - (budget - sum(x[:2]) - x[3])) < 1e-2 else 'ограничен'
    channel_analysis.append(
        f'Газеты (x3): выделено {round(x[2], 2)}. Статус: {paper_status}. (Прибыльность: {profit["paper"]})'
    )

    # Афиши
    poster_status = 'исчерпан' if abs(x[3] - poster_max) < 1e-4 else 'не исчерпан'
    if x[3] == 0:
        poster_status = 'отказ от финансирования (слишком низкая рентабельность)'
    channel_analysis.append(
        f'Афиши (x4): выделено {round(x[3], 2)}. Статус: {poster_status}. (Прибыльность: {profit["poster"]})'
    )

    steps.append({
        'title': 'Шаг 2. Детальный анализ распределения по каналам',
        'text': 'Симплекс-метод проверил все «углы» пространства решений и нашел оптимум:',
        'data': "\n".join(channel_analysis)
    })

    # --- ШАГ 3: Анализ ограничений ---
    active_constraints = []
    if abs(x[0] - tv_max) < 1e-4:
        active_constraints.append('Лимит на ТВ исчерпан (x1 = tv_max)')
    if abs(x[3] - poster_max) < 1e-4:
        active_constraints.append('Лимит на афиши исчерпан (x4 = poster_max)')
    if abs(x[1] - radio_ratio * x[0]) < 1e-4:
        active_constraints.append('Достигнут минимум по радио (x2 = 0.5 * x1)')
    if abs(sum(x) - budget) < 1e-4:
        active_constraints.append('Общий бюджет израсходован полностью')

    if not active_constraints:
        active_constraints.append('Ни одно из ограничений не блокирует рост (очень маловероятно для этой задачи)')

    steps.append({
        'title': 'Шаг 3. Анализ «узких мест» (активных ограничений)',
        'text': 'Алгоритм определил, какие ресурсы сдерживают дальнейший рост прибыли:',
        'data': "\n".join(f'• {c}' for c in active_constraints)
    })

    return {
        'success': True,
        'x': {'tv': round(x[0], 2), 'radio': round(x[1], 2), 'paper': round(x[2], 2), 'poster': round(x[3], 2)},
        'shares': {
            'tv': round(x[0] / budget * 100, 2), 'radio': round(x[1] / budget * 100, 2),
            'paper': round(x[2] / budget * 100, 2), 'poster': round(x[3] / budget * 100, 2)
        },
        'profit': round(profit_value, 2),
        'steps': steps,
        'message': 'Оптимальное решение найдено (симплекс-метод)'
    }