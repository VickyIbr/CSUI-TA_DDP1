from django.urls import path

from apps.execution import views

app_name = 'execution'

urlpatterns = [
    path('<int:project_id>/', views.workspace_view, name='workspace'),
    path('<int:project_id>/milestones/create/', views.milestone_create_view, name='milestone_create'),
    path('milestones/<int:milestone_id>/toggle/', views.milestone_toggle_view, name='milestone_toggle'),
    path('<int:project_id>/review/open/', views.open_review_view, name='open_review'),
    path('<int:project_id>/review/submit/', views.peer_review_submit_view, name='peer_review_submit'),
    path('<int:project_id>/finish/', views.mark_finished_view, name='mark_finished'),
]
