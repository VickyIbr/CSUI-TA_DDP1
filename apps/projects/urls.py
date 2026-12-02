from django.urls import path

from apps.projects import views, views_recruitment

app_name = 'projects'

urlpatterns = [
    path('', views.project_list_view, name='list'),
    path('create/', views.project_create_view, name='create'),
    path('my-recruitment/', views_recruitment.my_recruitment_view, name='my_recruitment'),
    path('<int:pk>/', views.project_detail_view, name='detail'),
    path('<int:pk>/edit/', views.project_edit_view, name='edit'),
    path('<int:pk>/delete/', views.project_delete_view, name='delete'),
    path('<int:pk>/transition/', views.project_transition_view, name='transition'),
    path('<int:pk>/roles/add/', views.role_add_view, name='role_add'),
    path('<int:pk>/roles/<int:role_id>/delete/', views.role_delete_view, name='role_delete'),
    path('<int:pk>/leave/', views.leave_project_view, name='leave'),
    path('roles/<int:role_id>/apply/', views_recruitment.apply_to_role_view, name='apply'),
    path('roles/<int:role_id>/matches/', views_recruitment.role_matches_view, name='role_matches'),
    path('roles/<int:role_id>/invite/', views_recruitment.invite_to_role_view, name='invite'),
    path('applications/<int:app_id>/withdraw/', views_recruitment.withdraw_application_view, name='withdraw_application'),
    path('applications/<int:app_id>/decide/', views_recruitment.decide_application_view, name='decide_application'),
    path('invitations/<int:inv_id>/respond/', views_recruitment.respond_invitation_view, name='respond_invitation'),
]
