import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.talents.models import Skill, SkillAlias

SEED_DATA_PATH = Path(__file__).resolve().parents[2] / 'data' / 'seed_skills.json'


class Command(BaseCommand):
    help = 'Seed canonical cross-faculty skills and aliases idempotently.'

    @transaction.atomic
    def handle(self, *args, **options):
        entries = json.loads(SEED_DATA_PATH.read_text(encoding='utf-8'))
        created_count = 0

        for entry in entries:
            name = entry['name'].strip()
            normalized = name.lower()
            skill, created = Skill.objects.update_or_create(
                normalized_name=normalized,
                defaults={
                    'name': name,
                    'slug': slugify(name)[:90] or normalized,
                    'category': entry['category'],
                    'is_verified': True,
                },
            )
            if created:
                created_count += 1

            aliases = {name, *entry.get('aliases', [])}
            for raw_alias in aliases:
                alias_clean = raw_alias.strip()
                if not alias_clean:
                    continue
                SkillAlias.objects.update_or_create(
                    normalized_key=alias_clean.lower(),
                    defaults={
                        'alias_name': alias_clean,
                        'skill': skill,
                    },
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {len(entries)} canonical skills ({created_count} newly created).'
            )
        )
