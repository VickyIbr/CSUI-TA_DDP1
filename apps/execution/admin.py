from django.contrib import admin

from apps.execution.models import Milestone, PeerReview


@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'assignee', 'due_date', 'is_done', 'created_at')
    list_filter = ('is_done',)
    search_fields = ('title', 'project__title')
    raw_id_fields = ('project', 'assignee', 'created_by')


@admin.register(PeerReview)
class PeerReviewAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'reviewer',
        'reviewee',
        'reliability',
        'communication',
        'contribution',
        'is_revealed',
        'submitted_at',
    )
    list_filter = ('is_revealed',)
    raw_id_fields = ('project', 'reviewer', 'reviewee')
