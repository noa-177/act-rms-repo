"""
chapters/management/commands/seed_chapter_defaults.py
Seeds default ChapterTemplates and DefenseCriteria.
Safe to run multiple times — uses get_or_create throughout.

Usage:
    python manage.py seed_chapter_defaults
"""

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Seed default chapter templates and defense evaluation criteria."

    def handle(self, *args, **options):
        self._seed_chapters()
        self._seed_criteria()

    def _seed_chapters(self):
        from chapters.models import ChapterTemplate

        phase1 = [
            (1, "Chapter 1: Introduction",
             "Background of the study, problem statement, objectives, scope, and significance of the project."),
            (2, "Chapter 2: Description of the Existing System",
             "Analysis of the current system, its limitations, and justification for a new solution."),
            (3, "Chapter 3: Requirement Analysis and Specification",
             "Functional and non-functional requirements, use cases, user stories, and system specifications."),
            (4, "Chapter 4: System Design",
             "System architecture, database design (ERD), UI mockups, and technical design decisions."),
        ]

        phase2 = [
            (5, "Chapter 5: Implementation",
             "Development environment, technologies used, code snippets, screenshots, and testing results."),
            (6, "Chapter 6: Conclusions and Recommendations",
             "Summary of findings, conclusions, limitations of the study, and recommendations for future work."),
        ]

        for ch_no, title, description in phase1:
            obj, created = ChapterTemplate.objects.get_or_create(
                department=None, phase=1, chapter_number=ch_no,
                defaults={"title": title, "description": description,
                          "is_required": True, "order": ch_no},
            )
            if created:
                self.stdout.write(f"  Created: {obj}")

        for ch_no, title, description in phase2:
            obj, created = ChapterTemplate.objects.get_or_create(
                department=None, phase=2, chapter_number=ch_no,
                defaults={"title": title, "description": description,
                          "is_required": True, "order": ch_no - 4},
            )
            if created:
                self.stdout.write(f"  Created: {obj}")

        self.stdout.write(self.style.SUCCESS("Chapter templates seeded."))

    def _seed_criteria(self):
        from defense.models import DefenseCriterion

        criteria = [
            (1, "Problem Definition",  20,
             "Clarity and relevance of the research problem, objectives, and scope"),
            (2, "Literature Review",   20,
             "Coverage, quality, and relevance of related work and references"),
            (3, "Methodology",         20,
             "Appropriateness, rigor, and feasibility of the proposed approach"),
            (4, "Presentation",        20,
             "Clarity of communication, organization of slides, and confidence in delivery"),
            (5, "Originality",         20,
             "Novelty, innovation, and potential contribution of the work"),
        ]

        for order, name, weight, description in criteria:
            obj, created = DefenseCriterion.objects.get_or_create(
                name=name,
                defaults={
                    "weight": weight, "description": description,
                    "applies_to": "all", "is_active": True, "order": order,
                },
            )
            if created:
                self.stdout.write(f"  Created criterion: {obj}")

        self.stdout.write(self.style.SUCCESS("Defense criteria seeded."))