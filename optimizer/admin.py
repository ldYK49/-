from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

User = get_user_model()

admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = (
        'username',
        'date_joined',
        'last_login',
        'is_active',
        'is_staff',
        'is_superuser',
    )
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'date_joined')
    search_fields = ('username', 'email')
    ordering = ('-date_joined',)
    date_hierarchy = 'date_joined'
    readonly_fields = ('date_joined', 'last_login')

    fieldsets = (
        ('Учётные данные', {'fields': ('username', 'password')}),
        ('Права и статус', {'fields': ('is_active', 'is_staff', 'is_superuser')}),
        ('Даты активности', {'fields': ('date_joined', 'last_login')}),
    )

    def delete_queryset(self, request, queryset):
        # Не даём случайно удалить активную учётную запись самого администратора
        safe_queryset = queryset.exclude(pk=request.user.pk)
        super().delete_queryset(request, safe_queryset)