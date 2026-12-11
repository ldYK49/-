import random
import numpy as np
from deap import base, creator, tools


def solve_approximate(
    profit,
    budget,
    tv_max,
    poster_max,
    radio_ratio,
    pop_size=200,
    ngen=150,
    cxpb=0.7,
    mutpb=0.2,
    stop_criterion='generations',
    stagnation_gens=25,
):
    pop_size = int(pop_size or 200)
    ngen = int(ngen or 150)
    stagnation_gens = int(stagnation_gens or 25)

    random.seed(42)
    if not hasattr(creator, 'FitnessMax'):
        creator.create('FitnessMax', base.Fitness, weights=(1.0,))
    if not hasattr(creator, 'Individual'):
        creator.create('Individual', list, fitness=creator.FitnessMax)

    def random_individual():
        w = [random.random() for _ in range(4)]
        s = sum(w)
        return creator.Individual([x / s for x in w])

    def evaluate(individual):
        s = sum(individual)
        if s == 0:
            return (0.0,)
        x = [v / s * budget for v in individual]
        raw_value = (
            profit['tv'] * x[0]
            + profit['radio'] * x[1]
            + profit['paper'] * x[2]
            + profit['poster'] * x[3]
        )
        penalty = 0.0
        if x[0] > tv_max:
            penalty += (x[0] - tv_max) * 100
        if x[3] > poster_max:
            penalty += (x[3] - poster_max) * 100
        if x[1] < radio_ratio * x[0]:
            penalty += (radio_ratio * x[0] - x[1]) * 100
        if sum(x) > budget + 1e-6:
            penalty += (sum(x) - budget) * 100
        return (float(raw_value - penalty),)

    def mutate(individual):
        for i in range(len(individual)):
            if random.random() < 0.3:
                individual[i] = max(0.0, individual[i] + random.gauss(0, 0.05))
        s = sum(individual)
        if s > 0:
            for i in range(len(individual)):
                individual[i] /= s
        return (individual,)

    def mate(ind1, ind2):
        for i in range(len(ind1)):
            if random.random() < 0.5:
                ind1[i], ind2[i] = ind2[i], ind1[i]
        s1, s2 = sum(ind1), sum(ind2)
        if s1 > 0:
            for i in range(len(ind1)):
                ind1[i] /= s1
        if s2 > 0:
            for i in range(len(ind2)):
                ind2[i] /= s2
        return ind1, ind2

    toolbox = base.Toolbox()
    toolbox.register('individual', random_individual)
    toolbox.register('population', tools.initRepeat, list, toolbox.individual)
    toolbox.register('evaluate', evaluate)
    toolbox.register('mate', mate)
    toolbox.register('mutate', mutate)
    toolbox.register('select', tools.selTournament, tournsize=3)

    def get_fitness_details(ind):
        s = sum(ind)
        x = [v / s * budget for v in ind] if s > 0 else [0, 0, 0, 0]
        raw_value = (
            profit['tv'] * x[0]
            + profit['radio'] * x[1]
            + profit['paper'] * x[2]
            + profit['poster'] * x[3]
        )
        penalties = []
        total_penalty = 0.0
        if x[0] > tv_max + 1e-2:
            p = (x[0] - tv_max) * 100
            penalties.append(f"превышен лимит ТВ на {round(x[0] - tv_max, 2)} (штраф: {round(p, 2)})")
            total_penalty += p
        if x[3] > poster_max + 1e-2:
            p = (x[3] - poster_max) * 100
            penalties.append(f"превышен лимит Афиш на {round(x[3] - poster_max, 2)} (штраф: {round(p, 2)})")
            total_penalty += p
        if x[1] < radio_ratio * x[0] - 1e-2:
            p = (radio_ratio * x[0] - x[1]) * 100
            penalties.append(
                f"мало Радио (нужно {round(radio_ratio * x[0], 2)}, а есть {round(x[1], 2)}; штраф: {round(p, 2)})"
            )
            total_penalty += p
        final_value = raw_value - total_penalty
        penalty_text = "Нарушений нет" if not penalties else "; ".join(penalties)
        return {
            'alloc': f"ТВ:{round(x[0])}, Радио:{round(x[1])}, Газеты:{round(x[2])}, Афиши:{round(x[3])}",
            'raw': round(float(raw_value), 2),
            'penalty': round(float(total_penalty), 2),
            'final': round(float(final_value), 2),
            'penalty_text': penalty_text,
        }

    test_individuals = [random_individual() for _ in range(3)]
    fitness_examples = [get_fitness_details(ind) for ind in test_individuals]

    # --- ИНИЦИАЛИЗАЦИЯ И ЭВОЛЮЦИЯ С КРИТЕРИЕМ ОСТАНОВКИ ---
    pop = toolbox.population(n=pop_size)
    invalid_ind = [ind for ind in pop if not ind.fitness.valid]
    for ind, fit in zip(invalid_ind, map(toolbox.evaluate, invalid_ind)):
        ind.fitness.values = fit

    hof = tools.HallOfFame(1)
    hof.update(pop)

    def record_stats(population):
        fits = [ind.fitness.values[0] for ind in population]
        return float(np.max(fits)), float(np.mean(fits))

    cur_max, cur_avg = record_stats(pop)
    log_records = [{'gen': 0, 'max': cur_max, 'avg': cur_avg}]

    best_so_far = cur_max
    no_improve_count = 0
    stop_reason = f"Достигнуто заданное число поколений ({ngen})"
    actual_gens = 0

    for gen in range(1, ngen + 1):
        actual_gens = gen
        offspring = toolbox.select(pop, len(pop))
        offspring = list(map(toolbox.clone, offspring))

        # Скрещивание
        for i in range(0, len(offspring) - 1, 2):
            if random.random() < cxpb:
                toolbox.mate(offspring[i], offspring[i + 1])
                del offspring[i].fitness.values
                del offspring[i + 1].fitness.values

        # Мутация
        for ind in offspring:
            if random.random() < mutpb:
                toolbox.mutate(ind)
                del ind.fitness.values

        # Переоценка изменённых особей
        changed = [ind for ind in offspring if not ind.fitness.valid]
        for ind, fit in zip(changed, map(toolbox.evaluate, changed)):
            ind.fitness.values = fit

        pop[:] = offspring
        hof.update(pop)

        cur_max, cur_avg = record_stats(pop)
        log_records.append({'gen': gen, 'max': cur_max, 'avg': cur_avg})

        if stop_criterion == 'stagnation':
            if cur_max > best_so_far + 1e-3:
                best_so_far = cur_max
                no_improve_count = 0
            else:
                no_improve_count += 1

            if no_improve_count >= stagnation_gens:
                stop_reason = (
                    f"Остановка по стагнации на {gen}-м поколении "
                    f"(нет улучшений {stagnation_gens} поколений подряд)"
                )
                break

    history = {
        'gen': [r['gen'] for r in log_records],
        'max': [round(r['max'], 2) for r in log_records],
        'avg': [round(r['avg'], 2) for r in log_records],
    }

    best = hof[0]
    s = sum(best)
    x = [v / s * budget for v in best] if s > 0 else [0.0, 0.0, 0.0, 0.0]
    best_details = get_fitness_details(best)

    # Корректировка к допустимой области ограничений
    if x[0] > tv_max:
        x[0] = tv_max
    if x[3] > poster_max:
        x[3] = poster_max
    if x[1] < radio_ratio * x[0]:
        x[1] = radio_ratio * x[0]
    total = sum(x)
    if total > budget and total > 0:
        x = [v * (budget / total) for v in x]

    profit_value = (
        profit['tv'] * x[0]
        + profit['radio'] * x[1]
        + profit['paper'] * x[2]
        + profit['poster'] * x[3]
    )

    # Формируем срез поколений для таблицы
    step_data = []
    total_logged = len(log_records) - 1
    step = max(1, total_logged // 10) if total_logged > 0 else 1
    prev_max = None
    for idx in range(0, len(log_records), step):
        rec = log_records[idx]
        c_max = rec['max']
        c_avg = rec['avg']
        note = "Старт" if prev_max is None else ("Найдено лучше" if c_max > prev_max + 1 else "Стагнация")
        prev_max = c_max
        step_data.append({
            'gen': rec['gen'],
            'max': round(c_max, 2),
            'avg': round(c_avg, 2),
            'note': note,
        })
    if log_records and step_data[-1]['gen'] != log_records[-1]['gen']:
        last = log_records[-1]
        step_data.append({
            'gen': last['gen'],
            'max': round(last['max'], 2),
            'avg': round(last['avg'], 2),
            'note': "Финал",
        })

    steps = [
        {
            'title': 'Шаг 1. Инициализация и оценка (Приспособленность)',
            'text': f'Создано {pop_size} случайных решений. Каждое оценивается по формуле: Прибыль - Штрафы.',
            'data': 'Примеры оценки случайных особей в 0-м поколении:',
            'fitness_examples': fitness_examples,
        },
        {
            'title': 'Шаг 2. Динамика эволюции (Отбор, Скрещивание, Мутация)',
            'text': f'Критерий остановки: {stop_reason}. Выполнено поколений: {actual_gens} из {ngen}.',
            'table': step_data,
        },
        {
            'title': 'Шаг 3. Итоговый победитель',
            'text': 'Алгоритм выбрал особь с максимальной приспособленностью.',
            'data': (
                f"Распределение победителя до коррекции: {best_details['alloc']}\n"
                f"Сырая прибыль: {best_details['raw']}\n"
                f"Штрафы: {best_details['penalty_text']}\n"
                f"Итоговый Fitness: {best_details['final']}"
            ),
        },
    ]

    return {
        'success': True,
        'x': {
            'tv': round(float(x[0]), 2),
            'radio': round(float(x[1]), 2),
            'paper': round(float(x[2]), 2),
            'poster': round(float(x[3]), 2),
        },
        'shares': {
            'tv': round(float(x[0] / budget * 100), 2) if budget else 0.0,
            'radio': round(float(x[1] / budget * 100), 2) if budget else 0.0,
            'paper': round(float(x[2] / budget * 100), 2) if budget else 0.0,
            'poster': round(float(x[3] / budget * 100), 2) if budget else 0.0,
        },
        'profit': round(float(profit_value), 2),
        'steps': steps,
        'history': history,
        'population': pop_size,
        'generations': actual_gens,
        'max_generations': ngen,
        'stop_criterion': stop_criterion,
        'stop_reason': stop_reason,
        'message': f'Генетический алгоритм завершен ({stop_reason})',
    }