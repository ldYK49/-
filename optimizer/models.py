from django.conf import settings
from django.db import models


class SavedCalculation(models.Model):
    METHOD_CHOICES = [
        ('both', 'Симплекс + ГА'),
        ('exact', 'Симплекс-метод'),
        ('approx', 'Генетический алгоритм'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='saved_calculations',
        verbose_name='Пользователь',
    )
    title = models.CharField('Название расчёта', max_length=150, default='Расчёт бюджета')
    method = models.CharField('Метод', max_length=20, choices=METHOD_CHOICES, default='both')
    budget = models.FloatField('Бюджет')
    exact_profit = models.FloatField('Прибыль (симплекс)', null=True, blank=True)
    approx_profit = models.FloatField('Прибыль (ГА)', null=True, blank=True)
    snapshot = models.JSONField('Снимок данных', default=dict, blank=True)
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Сохранённый расчёт'
        verbose_name_plural = 'Сохранённые расчёты'

    def __str__(self):
        return f'{self.title} ({self.user.username})'


class AuditLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        verbose_name='Пользователь',
    )
    username_snapshot = models.CharField('Имя пользователя', max_length=150, blank=True)
    action = models.CharField('Действие', max_length=120)
    entity_type = models.CharField('Объект', max_length=60, default='Система')
    details = models.TextField('Подробности', blank=True)
    created_at = models.DateTimeField('Время', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Запись журнала аудита'
        verbose_name_plural = 'Журнал аудита'

    def __str__(self):
        return f'{self.created_at:%Y-%m-%d %H:%M} — {self.action}'