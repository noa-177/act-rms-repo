"""
management/commands/seed_data.py
Populates the database with realistic sample data for development.

Usage:
    python manage.py seed_data
    python manage.py seed_data --clear   (clears existing data first)
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.hashers import make_password


class Command(BaseCommand):
    help = "Seed database with sample data for development"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing data before seeding",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            self._clear_data()

        self.stdout.write("🌱 Seeding database...")

        depts       = self._create_departments()
        categories  = self._create_categories()
        users       = self._create_users(depts)
        self._create_thesis(users, depts, categories)

        self.stdout.write(self.style.SUCCESS(
            "\n✅ Seed data created successfully!\n"
            "\n📋 Login Credentials:\n"
            "  Admin:    admin@act.edu.et    / Admin@1234\n"
            "  Advisor:  advisor@act.edu.et  / Advisor@1234\n"
            "  Examiner: examiner@act.edu.et / Examiner@1234\n"
            "  Student:  student@act.edu.et  / Student@1234\n"
        ))

    def _clear_data(self):
        from repository.models import Thesis, Department, Course, ResearchCategory
        from accounts.models import User
        self.stdout.write("🗑️  Clearing existing data...")
        Thesis.objects.all().delete()
        self.stdout.write("   Cleared thesis records")

    def _create_departments(self):
        from repository.models import Department, Course
        self.stdout.write("📚 Creating departments...")

        dept_data = [
            {"name": "Computer Science",        "code": "CS"},
            {"name": "Information Technology",  "code": "IT"},
            {"name": "Software Engineering",    "code": "SE"},
            {"name": "Data Science",            "code": "DS"},
            {"name": "Cybersecurity",           "code": "CY"},
        ]

        depts = {}
        for d in dept_data:
            dept, created = Department.objects.get_or_create(
                code=d["code"],
                defaults={"name": d["name"]}
            )
            depts[d["code"]] = dept
            if created:
                self.stdout.write(f"   Created: {dept.name}")

        # Create courses
        courses = [
            {"dept": "CS", "name": "Artificial Intelligence",  "code": "CS401"},
            {"dept": "CS", "name": "Machine Learning",          "code": "CS402"},
            {"dept": "CS", "name": "Database Systems",          "code": "CS301"},
            {"dept": "IT", "name": "Network Security",          "code": "IT401"},
            {"dept": "IT", "name": "Cloud Computing",           "code": "IT402"},
            {"dept": "SE", "name": "Agile Development",         "code": "SE401"},
            {"dept": "DS", "name": "Big Data Analytics",        "code": "DS401"},
        ]

        for c in courses:
            Course.objects.get_or_create(
                department=depts[c["dept"]],
                code=c["code"],
                defaults={"name": c["name"]},
            )

        return depts

    def _create_categories(self):
        from repository.models import ResearchCategory
        self.stdout.write("🏷️  Creating research categories...")

        cat_data = [
            {"name": "Applied Research",      "color": "#2563eb"},
            {"name": "Basic Research",         "color": "#10b981"},
            {"name": "Experimental Research",  "color": "#f59e0b"},
            {"name": "Quantitative Research",  "color": "#ef4444"},
            {"name": "Qualitative Research",   "color": "#8b5cf6"},
            {"name": "Action Research",        "color": "#06b6d4"},
        ]

        cats = {}
        for c in cat_data:
            cat, created = ResearchCategory.objects.get_or_create(
                name=c["name"],
                defaults={"color": c["color"]}
            )
            cats[c["name"]] = cat
            if created:
                self.stdout.write(f"   Created: {cat.name}")

        return cats

    def _create_users(self, depts):
        from accounts.models import User
        self.stdout.write("👥 Creating users...")

        password = make_password("Admin@1234")
        users    = {}

        user_data = [
            {
                "email":      "admin@act.edu.et",
                "username":   "admin",
                "first_name": "System",
                "last_name":  "Administrator",
                "role":       "admin",
                "dept_code":  "CS",
            },
            {
                "email":      "advisor@act.edu.et",
                "username":   "dr_sarah",
                "first_name": "Dr. Sarah",
                "last_name":  "Bekele",
                "role":       "advisor",
                "dept_code":  "CS",
                "password":   make_password("Advisor@1234"),
            },
            {
                "email":      "advisor2@act.edu.et",
                "username":   "dr_daniel",
                "first_name": "Dr. Daniel",
                "last_name":  "Haile",
                "role":       "advisor",
                "dept_code":  "IT",
                "password":   make_password("Advisor@1234"),
            },
            {
                "email":      "examiner@act.edu.et",
                "username":   "prof_yonas",
                "first_name": "Prof. Yonas",
                "last_name":  "Tadesse",
                "role":       "internal_examiner",
                "dept_code":  "CS",
                "password":   make_password("Examiner@1234"),
            },
            {
                "email":      "external@act.edu.et",
                "username":   "dr_meron",
                "first_name": "Dr. Meron",
                "last_name":  "Alemu",
                "role":       "external_examiner",
                "dept_code":  "SE",
                "password":   make_password("Examiner@1234"),
            },
            {
                "email":      "student@act.edu.et",
                "username":   "eyob_t",
                "first_name": "Eyob",
                "last_name":  "Tesfaye",
                "role":       "student",
                "dept_code":  "CS",
                "student_id": "CS/2021/001",
                "password":   make_password("Student@1234"),
            },
            {
                "email":      "student2@act.edu.et",
                "username":   "noah_a",
                "first_name": "Noah",
                "last_name":  "Assefa",
                "role":       "student",
                "dept_code":  "IT",
                "student_id": "IT/2021/002",
                "password":   make_password("Student@1234"),
            },
            {
                "email":      "student3@act.edu.et",
                "username":   "yafet_b",
                "first_name": "Yafet",
                "last_name":  "Abebe",
                "role":       "student",
                "dept_code":  "CS",
                "student_id": "CS/2021/003",
                "password":   make_password("Student@1234"),
            },
        ]

        for u in user_data:
            pw       = u.pop("password", password)
            dept_key = u.pop("dept_code")
            sid      = u.pop("student_id", None)

            user, created = User.objects.get_or_create(
                email=u["email"],
                defaults={
                    **u,
                    "password":         pw,
                    "department":       depts.get(dept_key),
                    "student_id":       sid,
                    "is_email_verified": True,
                    "is_approved":       True,
                    "is_active":         True,
                    "is_superuser":      u["role"] == "admin",
                    "is_staff":          u["role"] == "admin",
                }
            )
            users[u["email"]] = user
            if created:
                self.stdout.write(f"   Created: {user.get_full_name()} ({user.get_role_display()})")

        return users

    def _create_thesis(self, users, depts, categories):
        from repository.models import Thesis, ThesisAuthor, Keyword
        from django.utils.text import slugify
        import uuid

        self.stdout.write("📄 Creating sample thesis records...")

        admin   = users.get("admin@act.edu.et")
        student = users.get("student@act.edu.et")
        advisor = users.get("advisor@act.edu.et")

        thesis_data = [
            {
                "title":    "Machine Learning Approaches for Amharic Text Classification",
                "abstract": "This study investigates the application of machine learning algorithms for classifying Amharic text documents. We evaluate Support Vector Machines, Random Forests, and Deep Learning models on a corpus of Amharic news articles.",
                "year":     2024,
                "dept":     "CS",
                "cat":      "Applied Research",
                "keywords": ["machine learning", "amharic", "text classification", "nlp"],
                "status":   "approved",
            },
            {
                "title":    "Blockchain-Based Academic Credential Verification System",
                "abstract": "This research proposes a decentralized system for verifying academic credentials using blockchain technology. The system provides tamper-proof records and eliminates forgery.",
                "year":     2024,
                "dept":     "CS",
                "cat":      "Applied Research",
                "keywords": ["blockchain", "credentials", "verification", "decentralized"],
                "status":   "approved",
            },
            {
                "title":    "IoT-Based Smart Campus Energy Management System",
                "abstract": "An Internet of Things based solution for monitoring and optimizing energy consumption across campus buildings using sensor networks and machine learning algorithms.",
                "year":     2023,
                "dept":     "IT",
                "cat":      "Experimental Research",
                "keywords": ["iot", "smart campus", "energy management", "sensors"],
                "status":   "approved",
            },
            {
                "title":    "Deep Learning for Medical Image Diagnosis in Ethiopian Hospitals",
                "abstract": "This research develops a deep learning model to assist physicians in diagnosing diseases from medical images, specifically adapted for resource-constrained Ethiopian hospital environments.",
                "year":     2023,
                "dept":     "CS",
                "cat":      "Applied Research",
                "keywords": ["deep learning", "medical imaging", "diagnosis", "healthcare"],
                "status":   "approved",
            },
            {
                "title":    "Cybersecurity Framework for Ethiopian Financial Institutions",
                "abstract": "A comprehensive cybersecurity framework tailored for Ethiopian banks and financial institutions, addressing unique regulatory and infrastructure challenges.",
                "year":     2023,
                "dept":     "IT",
                "cat":      "Action Research",
                "keywords": ["cybersecurity", "finance", "framework", "banking"],
                "status":   "approved",
            },
            {
                "title":    "Natural Language Processing for Tigrinya Speech Recognition",
                "abstract": "Development of an automatic speech recognition system for the Tigrinya language using neural network architectures trained on a custom dataset.",
                "year":     2022,
                "dept":     "CS",
                "cat":      "Basic Research",
                "keywords": ["speech recognition", "tigrinya", "neural networks", "nlp"],
                "status":   "approved",
            },
        ]

        for td in thesis_data:
            slug = f"{slugify(td['title'])[:480]}-{uuid.uuid4().hex[:6]}"

            thesis, created = Thesis.objects.get_or_create(
                title=td["title"],
                defaults={
                    "abstract":     td["abstract"],
                    "year":         td["year"],
                    "department":   depts[td["dept"]],
                    "category":     categories.get(td["cat"]),
                    "status":       td["status"],
                    "uploaded_by":  student or admin,
                    "adviser":      advisor,
                    "slug":         slug,
                    "file":         "thesis_files/sample/sample.pdf",
                    "file_type":    "pdf",
                    "file_size":    1024 * 1024,
                    "page_count":   85,
                    "view_count":   0,
                    "approved_at":  timezone.now() if td["status"] == "approved" else None,
                    "extracted_text": td["abstract"] * 5,
                }
            )

            if created:
                # Add keywords
                for kw_name in td["keywords"]:
                    kw, _ = Keyword.objects.get_or_create(name=kw_name)
                    thesis.keywords.add(kw)

                # Add author
                ThesisAuthor.objects.get_or_create(
                    thesis=thesis,
                    user=student or admin,
                )

                self.stdout.write(f"   Created thesis: {thesis.title[:60]}")