import os
import re


def extract_text_from_file(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".pdf":
            return _extract_pdf(filepath)
        elif ext == ".docx":
            return _extract_docx(filepath)
    except Exception:
        pass
    return ""


def _extract_pdf(filepath: str) -> str:
    try:
        import fitz
        doc = fitz.open(filepath)
        parts = [page.get_text("text") for page in doc]
        doc.close()
        return "\n".join(parts)
    except Exception:
        return ""


def _extract_docx(filepath: str) -> str:
    try:
        from docx import Document
        doc = Document(filepath)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception:
        return ""


def get_page_count(filepath: str, file_type: str) -> int:
    try:
        if file_type.lower() == "pdf":
            import fitz
            doc = fitz.open(filepath)
            count = doc.page_count
            doc.close()
            return count
        elif file_type.lower() == "docx":
            from docx import Document
            doc = Document(filepath)
            words = sum(len(p.text.split()) for p in doc.paragraphs)
            return max(1, words // 500)
    except Exception:
        pass
    return 0


def generate_citation(thesis, style: str) -> str:
    authors = list(thesis.authors.all())
    year = thesis.year
    title = thesis.title
    dept = thesis.department.name if thesis.department else "Unknown Department"
    inst = "American College of Technology"

    if not authors:
        a_apa = a_mla = a_ieee = a_chicago = "Unknown Author"
    else:
        def apa(u):
            return f"{u.last_name}, {u.first_name[:1]}." if u.first_name else u.last_name

        if len(authors) == 1:
            a_apa = apa(authors[0])
            a_mla = f"{authors[0].last_name}, {authors[0].first_name}"
        else:
            a_apa = f"{apa(authors[0])}, et al."
            a_mla = f"{authors[0].last_name}, {authors[0].first_name}, et al."

        a_ieee = ", ".join(f"{u.first_name[:1]}. {u.last_name}" for u in authors if u.last_name)
        a_chicago = " and ".join(f"{u.last_name}, {u.first_name}" for u in authors if u.last_name)

    return {
        "apa": f"{a_apa} ({year}). *{title}* [Undergraduate thesis, {inst}, {dept}].",
        "mla": f'{a_mla}. "{title}." Undergraduate Thesis, {inst}, {year}.',
        "chicago": f'{a_chicago}. "{title}." Undergraduate Thesis, {inst}, {year}.',
        "ieee": f'{a_ieee}, "{title}," Undergraduate Thesis, {dept}, {inst}, {year}.',
    }.get(style, "")