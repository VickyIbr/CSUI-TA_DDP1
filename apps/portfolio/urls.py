from django.urls import path

from apps.portfolio import views

app_name = 'portfolio'

urlpatterns = [
    path('edit/', views.portfolio_editor_view, name='editor'),
    path('raw/<slug:slug>/', views.portfolio_sandbox_raw_view, name='raw'),
]
