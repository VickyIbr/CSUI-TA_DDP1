from django.contrib import admin

from apps.accounts.models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'display_name',
        'slug',
        'npm',
        'role',
        'short_faculty',
        'study_program',
        'weekly_available_hours',
        's_rep',
        'review_count',
        'updated_at',
    )
    search_fields = (
        'user__username',
        'user__email',
        'display_name',
        'slug',
        'npm',
        'nip',
        'kd_org',
    )
    list_filter = ('role', 'short_faculty', 'program_type')
    raw_id_fields = ('user',)
