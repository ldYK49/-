import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

CHANNELS_KEYS = ['tv', 'radio', 'paper', 'poster']
CHANNELS_LABELS = ['Телевидение', 'Радио', 'Газеты', 'Афиши']


def _fig_to_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format='png', dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def make_allocation_chart(exact: dict | None, approx: dict | None) -> bytes:
    """Распределение бюджета (ден. ед.) по каналам для доступных методов."""
    has_exact = bool(exact and exact.get('success'))
    has_approx = bool(approx and approx.get('success'))

    fig, ax = plt.subplots(figsize=(8, 4.2))
    x_idx = np.arange(len(CHANNELS_LABELS))

    exact_vals = [float(exact['x'][k]) for k in CHANNELS_KEYS] if has_exact else [0.0] * 4
    approx_vals = [float(approx['x'][k]) for k in CHANNELS_KEYS] if has_approx else [0.0] * 4

    bars_list = []
    if has_exact and has_approx:
        width = 0.36
        bars1 = ax.bar(x_idx - width / 2, exact_vals, width, label='Точный (симплекс)', color='#2980b9')
        bars2 = ax.bar(x_idx + width / 2, approx_vals, width, label='ГА (приближённый)', color='#27ae60')
        bars_list = [bars1, bars2]
    elif has_exact:
        bars1 = ax.bar(x_idx, exact_vals, 0.5, label='Точный (симплекс)', color='#2980b9')
        bars_list = [bars1]
    elif has_approx:
        bars2 = ax.bar(x_idx, approx_vals, 0.5, label='ГА (приближённый)', color='#27ae60')
        bars_list = [bars2]
    else:
        ax.bar(x_idx, [0.0] * 4, 0.5)

    ax.set_title('Распределение рекламного бюджета по каналам', fontsize=12, fontweight='bold')
    ax.set_ylabel('Сумма, ден. ед.')
    ax.set_xticks(x_idx)
    ax.set_xticklabels(CHANNELS_LABELS)
    if has_exact or has_approx:
        ax.legend()
    ax.grid(axis='y', linestyle='--', alpha=0.4)

    for bars in bars_list:
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.annotate(
                    f'{h:,.0f}'.replace(',', ' '),
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 3),
                    textcoords='offset points',
                    ha='center', va='bottom', fontsize=8
                )

    return _fig_to_bytes(fig)


def make_ga_convergence_chart(approx: dict | None) -> bytes | None:
    """График сходимости генетического алгоритма по поколениям."""
    if not approx or not approx.get('success'):
        return None
    history = approx.get('history')
    if not history or not history.get('gen'):
        return None

    fig, ax = plt.subplots(figsize=(8, 3.8))
    gens = history['gen']
    ax.plot(gens, history['max'], label='Лучшая приспособленность (max)', color='#27ae60', linewidth=2)
    ax.plot(gens, history['avg'], label='Средняя приспособленность (avg)', color='#e67e22', linewidth=1.5, linestyle='--')

    ax.set_title('Динамика генетического алгоритма по поколениям', fontsize=12, fontweight='bold')
    ax.set_xlabel('Поколение')
    ax.set_ylabel('Значение целевой функции')
    ax.legend()
    ax.grid(True, linestyle='--', alpha=0.4)

    return _fig_to_bytes(fig)