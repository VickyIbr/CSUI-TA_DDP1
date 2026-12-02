"""Services for saving sanitized public portfolios and fetching verified projects."""

from apps.portfolio.models import PortfolioMode, PortfolioPage
from apps.portfolio.sanitizer import PortfolioValidationError, sanitize_portfolio_html


def get_or_create_portfolio(user) -> PortfolioPage:
    """Return existing PortfolioPage or lazily initialize a default PROFILE_CARD page."""
    portfolio, _ = PortfolioPage.objects.get_or_create(
        user=user,
        defaults={'mode': PortfolioMode.PROFILE_CARD},
    )
    return portfolio


def save_portfolio_page(user, mode: str, raw_html: str = '') -> PortfolioPage:
    """Validate and synchronously sanitize HTML before persisting the portfolio page."""
    valid_modes = {choice for choice, _ in PortfolioMode.choices}
    chosen_mode = mode if mode in valid_modes else PortfolioMode.PROFILE_CARD
    if chosen_mode not in valid_modes:
        raise PortfolioValidationError('Mode portofolio tidak valid.')

    sanitized = sanitize_portfolio_html(raw_html) if raw_html else ''
    portfolio = get_or_create_portfolio(user)
    portfolio.mode = chosen_mode
    portfolio.raw_html = raw_html or ''
    portfolio.sanitized_html = sanitized
    portfolio.save(update_fields=['mode', 'raw_html', 'sanitized_html', 'updated_at'])
    return portfolio


def get_verified_projects_for_user(user):
    """Fetch completed projects via apps.projects with graceful fallback."""
    try:
        from apps.projects.services import get_user_verified_projects
    except ImportError:
        return []
    return list(get_user_verified_projects(user))
