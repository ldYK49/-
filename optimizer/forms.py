from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


class RegisterForm(forms.Form):
    username = forms.CharField(
        label='Имя пользователя',
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': 'Введите имя пользователя'}),
    )
    password1 = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'placeholder': 'Введите пароль'}),
    )
    password2 = forms.CharField(
        label='Подтверждение пароля',
        widget=forms.PasswordInput(attrs={'placeholder': 'Повторите пароль'}),
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError('Пользователь с таким именем уже существует.')
        return username

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password1')
        p2 = cleaned_data.get('password2')

        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'Пароли не совпадают.')

        if p1:
            try:
                validate_password(p1)
            except ValidationError as exc:
                self.add_error('password1', exc)

        return cleaned_data


class BudgetForm(forms.Form):
    ALGORITHM_CHOICES = [
        ('both', 'Оба метода (симплекс + генетический алгоритм)'),
        ('exact', 'Только точный метод (симплекс)'),
        ('approx', 'Только приближённый метод (генетический алгоритм)'),
    ]

    STOP_CRITERIA_CHOICES = [
        ('generations', 'Фиксированное число поколений'),
        ('stagnation', 'Остановка при стагнации (нет улучшений N поколений)'),
    ]

    profit_tv = forms.FloatField(
        label='Прибыль ТВ (на 1 ден. ед.)', initial=10, min_value=0
    )
    profit_radio = forms.FloatField(
        label='Прибыль Радио', initial=3, min_value=0
    )
    profit_paper = forms.FloatField(
        label='Прибыль Газеты', initial=7, min_value=0
    )
    profit_poster = forms.FloatField(
        label='Прибыль Афиши', initial=4, min_value=0
    )
    total_budget = forms.FloatField(
        label='Общий бюджет (ден. ед.)', initial=500000, min_value=0
    )
    tv_share_max = forms.FloatField(
        label='Макс. доля ТВ (0–1)', initial=0.4, min_value=0, max_value=1
    )
    poster_share_max = forms.FloatField(
        label='Макс. доля Афиш (0–1)', initial=0.2, min_value=0, max_value=1
    )
    radio_ratio = forms.FloatField(
        label='Мин. отношение Радио/ТВ', initial=0.5, min_value=0
    )

    algorithm = forms.ChoiceField(
        label='Алгоритм решения',
        choices=ALGORITHM_CHOICES,
        initial='both',
    )
    pop_size = forms.IntegerField(
        label='Размер популяции (ГА)',
        initial=200,
        min_value=10,
        max_value=5000,
        required=False,
    )
    ngen = forms.IntegerField(
        label='Макс. число поколений (ГА)',
        initial=150,
        min_value=1,
        max_value=5000,
        required=False,
    )
    stop_criterion = forms.ChoiceField(
        label='Критерий остановки (ГА)',
        choices=STOP_CRITERIA_CHOICES,
        initial='generations',
        required=False,
    )
    stagnation_gens = forms.IntegerField(
        label='Поколений без улучшений для остановки',
        initial=25,
        min_value=1,
        max_value=1000,
        required=False,
    )