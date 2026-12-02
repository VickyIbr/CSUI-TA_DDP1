from django.contrib import admin

from apps.portfolio.models import PortfolioPage


@admin.register(PortfolioPage)
class PortfolioPageAdmin(admin.ModelAdmin):
    list_display = ('user', 'mode', 'updated_at')
    list_filter = ('mode',)
    search_fields = ('user__username', 'user__profile__slug')
    raw_id_fields = ('user',)
