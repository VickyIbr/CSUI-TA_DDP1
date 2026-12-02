from django.contrib import admin

from apps.projects.models import (
    Project,
    ProjectApplication,
    ProjectInvitation,
    ProjectMembership,
    ProjectRole,
    ProjectRoleSkill,
    ProjectStateAudit,
)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'initiator', 'category', 'state', 'is_work_finished', 'created_at')
    list_filter = ('state', 'category', 'is_work_finished')
    search_fields = ('title', 'initiator__username')
    raw_id_fields = ('initiator',)


@admin.register(ProjectRole)
class ProjectRoleAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'slots', 'min_hours_per_week')
    search_fields = ('title', 'project__title')
    raw_id_fields = ('project',)


@admin.register(ProjectRoleSkill)
class ProjectRoleSkillAdmin(admin.ModelAdmin):
    list_display = ('role', 'skill', 'requirement_type', 'min_proficiency')
    list_filter = ('requirement_type',)
    raw_id_fields = ('role', 'skill')


@admin.register(ProjectApplication)
class ProjectApplicationAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'role', 'status', 'created_at')
    list_filter = ('status',)
    raw_id_fields = ('role', 'applicant')


@admin.register(ProjectInvitation)
class ProjectInvitationAdmin(admin.ModelAdmin):
    list_display = ('invitee', 'role', 'invited_by', 'status', 'created_at')
    list_filter = ('status',)
    raw_id_fields = ('role', 'invitee', 'invited_by')


@admin.register(ProjectMembership)
class ProjectMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'project', 'role', 'committed_hours_per_week', 'hours_committed', 'is_active')
    list_filter = ('is_active', 'hours_committed')
    raw_id_fields = ('project', 'role', 'user')


@admin.register(ProjectStateAudit)
class ProjectStateAuditAdmin(admin.ModelAdmin):
    list_display = ('project', 'actor', 'from_state', 'to_state', 'created_at')
    list_filter = ('from_state', 'to_state')
    raw_id_fields = ('project', 'actor')
