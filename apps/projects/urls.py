from django.urls import path
from .views import ProjectListView, ProjectDetailView, ProjectCreateView, ApplyView, ProjectManagementView

app_name = 'projects'

urlpatterns = [
    path('', ProjectListView.as_view(), name='list'),
    path('create/', ProjectCreateView.as_view(), name='create'),
    path('<slug:slug>/', ProjectDetailView.as_view(), name='detail'),
    path('<slug:slug>/roles/<int:role_id>/apply/', ApplyView.as_view(), name='apply'),
    path('<slug:slug>/manage/', ProjectManagementView.as_view(), name='manage'),
]