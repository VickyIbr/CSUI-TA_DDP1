"""Domain services for canonical skill normalization and user competence matrices."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils.text import slugify

from apps.talents.models import Skill, SkillAlias, SkillCategory, UserSkill
from apps.talents.validators import validate_http_url


def _unique_skill_slug(name: str) -> str:
    base = slugify(name)[:82] or 'skill'
    candidate = base
    suffix = 2
    while Skill.objects.filter(slug=candidate).exists():
        candidate = f'{base}-{suffix}'[:90]
        suffix += 1
    return candidate


@transaction.atomic
def resolve_or_create_skill(
    raw_name: str,
    category: str = SkillCategory.TECH,
) -> Skill:
    """Resolve an input skill name/alias to a canonical Skill, creating one if unseen."""
    cleaned = ' '.join((raw_name or '').strip().split())
    if not cleaned:
        raise ValidationError('Nama keahlian tidak boleh kosong.')

    normalized = cleaned.lower()
    alias = SkillAlias.objects.select_related('skill').filter(normalized_key=normalized).first()
    if alias is not None:
        return alias.skill

    existing = Skill.objects.filter(normalized_name=normalized).first()
    if existing is not None:
        SkillAlias.objects.get_or_create(
            normalized_key=normalized,
            defaults={'alias_name': existing.name, 'skill': existing},
        )
        return existing

    valid_categories = {choice for choice, _ in SkillCategory.choices}
    chosen_category = category if category in valid_categories else SkillCategory.TECH
    skill = Skill.objects.create(
        name=cleaned[:80],
        normalized_name=normalized[:80],
        slug=_unique_skill_slug(cleaned),
        category=chosen_category,
        is_verified=False,
    )
    SkillAlias.objects.get_or_create(
        normalized_key=normalized[:80],
        defaults={'alias_name': skill.name, 'skill': skill},
    )
    return skill


def search_skills(query: str, limit: int = 10) -> QuerySet[Skill]:
    """Return canonical skills matching name or alias prefixes/substrings."""
    cleaned = (query or '').strip()
    qs = Skill.objects.all()
    if cleaned:
        qs = qs.filter(
            Q(name__icontains=cleaned) | Q(aliases__alias_name__icontains=cleaned)
        ).distinct()
    return qs.order_by('-is_verified', 'name')[:limit]


@transaction.atomic
def upsert_user_skill(
    user,
    raw_skill_name: str,
    proficiency: int = 3,
    proof_url: str = '',
    category: str = SkillCategory.TECH,
) -> UserSkill:
    """Attach or update a canonical skill on a user's competence matrix."""
    if not isinstance(proficiency, int) or isinstance(proficiency, bool):
        raise ValidationError('Tingkat kemahiran harus berupa bilangan bulat 1–5.')
    if proficiency < 1 or proficiency > 5:
        raise ValidationError('Tingkat kemahiran harus berada di antara 1 hingga 5.')

    cleaned_url = validate_http_url(proof_url)
    skill = resolve_or_create_skill(raw_skill_name, category=category)
    user_skill, _ = UserSkill.objects.update_or_create(
        user=user,
        skill=skill,
        defaults={
            'proficiency': proficiency,
            'proof_url': cleaned_url,
        },
    )
    return user_skill


def remove_user_skill(user, user_skill_id: int) -> bool:
    """Delete a UserSkill only if owned by user; return whether a row was removed."""
    deleted_count, _ = UserSkill.objects.filter(id=user_skill_id, user=user).delete()
    return deleted_count > 0
