from django.contrib.auth import views as auth_views
from django.urls import path
from . import views, admin_panel_views

urlpatterns = [
    path('', views.index, name='index'),
    path('solve/', views.solve, name='solve'),
    path('save-calculation/', views.save_calculation, name='save_calculation'),
    path('my-calculations/', views.my_calculations, name='my_calculations'),
    path('my-calculations/<int:calc_id>/open/', views.open_saved_calculation, name='open_saved_calculation'),
    path('my-calculations/<int:calc_id>/delete/', views.delete_saved_calculation, name='delete_saved_calculation'),
    path('register/', views.register, name='register'),
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='optimizer/login.html',
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('chart/allocation.png', views.chart_allocation, name='chart_allocation'),
    path('chart/ga.png', views.chart_ga, name='chart_ga'),
    path('export/word/', views.export_word, name='export_word'),
    path('export/excel/', views.export_excel, name='export_excel'),

    # Панель администратора
    path('admin-panel/', admin_panel_views.admin_dashboard, name='admin_panel'),
    path('admin-panel/<str:tab>/', admin_panel_views.admin_dashboard, name='admin_panel_tab'),
    path('admin-panel/users/<int:user_id>/toggle/', admin_panel_views.admin_toggle_user_active, name='admin_toggle_user'),
    path('admin-panel/users/<int:user_id>/staff/', admin_panel_views.admin_toggle_staff, name='admin_toggle_staff'),
    path('admin-panel/users/<int:user_id>/reset-password/', admin_panel_views.admin_reset_password, name='admin_reset_password'),
    path('admin-panel/users/<int:user_id>/delete/', admin_panel_views.admin_delete_user, name='admin_delete_user'),
    path('admin-panel/calculations/<int:calc_id>/delete/', admin_panel_views.admin_delete_calculation, name='admin_delete_calculation'),
    path('admin-panel/audit/export.csv', admin_panel_views.admin_export_audit_csv, name='admin_export_audit_csv'),
]