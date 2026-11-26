from django.core.management.base import BaseCommand
from apps.projects.models import Project, OpenRole

class Command(BaseCommand):
    help = 'Seeds the database with sample projects'

    def handle(self, *args, **options):
        project = Project.objects.create(
            title="Tim GEMASTIK — Pengembangan Perangkat Lunak",
            category=Project.Category.LOMBA,
            description="Mencari Backend Engineer dan UI/UX Designer untuk membangun prototipe layanan publik sebelum seleksi internal.",
            target_output="Finalis GEMASTIK",
            status=Project.Status.OPEN
        )
        OpenRole.objects.create(
            project=project,
            role_name="Backend Engineer",
            slots_available=1,
            skills_required="Python, Django"
        )
        OpenRole.objects.create(
            project=project,
            role_name="UI/UX Designer",
            slots_available=1,
            skills_required="Figma"
        )
        self.stdout.write(self.style.SUCCESS('Successfully seeded projects'))