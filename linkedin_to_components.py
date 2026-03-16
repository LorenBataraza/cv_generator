"""
linkedin_to_components.py
Reads LinkedIn CSV exports and writes one JSON file per item
into the components/ directory structure.

Usage:
    python linkedin_to_components.py [linkedin_data_dir] [components_dir]

Defaults:
    linkedin_data_dir = ./linkedin_data
    components_dir    = ./components
"""

from __future__ import annotations
import csv, json, re, sys
from pathlib import Path
from datetime import datetime

# ── config ────────────────────────────────────────────────────────────────────

DEFAULT_LINKEDIN = Path("linkedin_data")
DEFAULT_COMPONENTS = Path("components")

COMPONENT_DIRS = ["bio", "experience", "education", "skills",
                  "awards", "projects", "publications"]

# ── helpers ───────────────────────────────────────────────────────────────────

def read_csv(path: Path) -> list[dict]:
    """Read a CSV, skip blank/note lines at the top (LinkedIn adds them)."""
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        lines = f.readlines()

    # LinkedIn sometimes prepends a note line before the header
    # Find the first line that looks like a CSV header (has commas or is short)
    start = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped and not stripped.startswith("We"):
            start = i
            break

    reader = csv.DictReader(lines[start:])
    return [row for row in reader]


def slugify(text: str, max_len: int = 40) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "_", text)
    return text[:max_len].strip("_")


def write_component(folder: Path, slug: str, data: dict) -> Path:
    out = folder / f"{slug}.json"
    # avoid overwriting: append suffix if needed
    if out.exists():
        i = 2
        while (folder / f"{slug}_{i}.json").exists():
            i += 1
        out = folder / f"{slug}_{i}.json"
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return out


def fmt_date(raw: str) -> str:
    """Normalize 'Jan 2022' / '2022-01' / '2022' → 'Jan 2022' or keep as-is."""
    raw = raw.strip()
    for fmt in ("%b %Y", "%B %Y", "%Y-%m", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%b %Y")
        except ValueError:
            pass
    return raw


def val(row: dict, *keys: str) -> str:
    """Return first non-empty value from the given keys."""
    for k in keys:
        v = row.get(k, "").strip()
        if v and v != "N/A":
            return v
    return ""


# ── parsers ───────────────────────────────────────────────────────────────────

def parse_bio(linkedin: Path) -> list[dict]:
    profile_rows = read_csv(linkedin / "Profile.csv")
    summary_rows = read_csv(linkedin / "Profile Summary.csv")
    email_rows   = read_csv(linkedin / "Email Addresses.csv")
    phone_rows   = read_csv(linkedin / "PhoneNumbers.csv")

    bio: dict = {}

    if profile_rows:
        r = profile_rows[0]
        bio["firstName"]  = val(r, "First Name", "FirstName")
        bio["lastName"]   = val(r, "Last Name",  "LastName")
        bio["headline"]   = val(r, "Headline")
        bio["location"]   = val(r, "Geo Location", "Location")
        bio["url"]        = val(r, "Public Profile Url", "ProfileUrl")
        bio["websites"]   = []

    if summary_rows:
        bio["summary"] = val(summary_rows[0], "Summary", "Text")

    for r in email_rows:
        addr = val(r, "Email Address")
        if addr:
            bio.setdefault("contact", {})["email"] = addr
            break

    for r in phone_rows:
        phone = val(r, "Phone Number", "Number")
        if phone:
            bio.setdefault("contact", {})["phone"] = phone
            break

    return [bio] if bio else []


def parse_experience(linkedin: Path) -> list[dict]:
    rows = read_csv(linkedin / "Positions.csv")
    out  = []
    for r in rows:
        title   = val(r, "Title", "Position Title")
        company = val(r, "Company Name", "Company")
        if not title:
            continue
        item = {
            "id":       slugify(f"{title}_{company}") or f"exp_{len(out)+1}",
            "title":    title,
            "org":      company,
            "location": val(r, "Location"),
            "dates":    f"{fmt_date(val(r, 'Started On', 'Start Date'))} – "
                        f"{fmt_date(val(r, 'Finished On', 'End Date')) or 'Present'}",
            "desc":     val(r, "Description"),
            "keywords": [],
        }
        out.append(item)
    return out


def parse_education(linkedin: Path) -> list[dict]:
    rows = read_csv(linkedin / "Education.csv")
    out  = []
    for r in rows:
        school = val(r, "School Name", "School")
        if not school:
            continue
        degree = val(r, "Degree Name", "Degree")
        field  = val(r, "Field Of Study", "Field of Study")
        item = {
            "id":       slugify(f"{degree}_{school}") or f"edu_{len(out)+1}",
            "title":    f"{degree}{' — ' + field if field else ''}",
            "org":      school,
            "dates":    f"{fmt_date(val(r, 'Start Date'))} – "
                        f"{fmt_date(val(r, 'End Date')) or 'Present'}",
            "grade":    val(r, "Grade", "GPA"),
            "desc":     val(r, "Activities and Societies", "Description"),
        }
        out.append(item)
    return out


def parse_skills(linkedin: Path) -> list[dict]:
    rows = read_csv(linkedin / "Skills.csv")
    out  = []
    for r in rows:
        name = val(r, "Name", "Skill Name", "Skill")
        if not name:
            continue
        out.append({
            "id":    slugify(name) or f"sk_{len(out)+1}",
            "title": name,
            "org":   "",
            "dates": "",
            "desc":  "",
        })
    return out


def parse_awards(linkedin: Path) -> list[dict]:
    honor_rows = read_csv(linkedin / "Honors.csv")
    cert_rows  = read_csv(linkedin / "Certifications.csv")
    out: list[dict] = []

    for r in honor_rows:
        name = val(r, "Honor Title", "Title", "Name")
        if not name:
            continue
        out.append({
            "id":     slugify(name) or f"aw_{len(out)+1}",
            "title":  name,
            "org":    val(r, "Issuer", "Associated With"),
            "dates":  fmt_date(val(r, "Issued On", "Date")),
            "desc":   val(r, "Description"),
        })

    for r in cert_rows:
        name = val(r, "Name", "Certificate Name", "Title")
        if not name:
            continue
        out.append({
            "id":     slugify(name) or f"cert_{len(out)+1}",
            "title":  name,
            "org":    val(r, "Authority", "Issuing Organization"),
            "dates":  fmt_date(val(r, "Started On", "Issue Date")),
            "desc":   val(r, "License Number", "Credential ID"),
            "url":    val(r, "Url", "Credential URL"),
        })

    return out


def parse_publications(linkedin: Path) -> list[dict]:
    rows = read_csv(linkedin / "Publications.csv")
    out  = []
    for r in rows:
        name = val(r, "Name", "Title")
        if not name:
            continue
        out.append({
            "id":       slugify(name) or f"pub_{len(out)+1}",
            "title":    name,
            "org":      val(r, "Publisher", "Publication Name"),
            "dates":    fmt_date(val(r, "Published On", "Date")),
            "desc":     val(r, "Description"),
            "url":      val(r, "Url", "Link"),
            "authors":  val(r, "Authors", "Co-authors"),
        })
    return out


# ── projects: no direct LinkedIn source, infer from nothing ──────────────────

def parse_projects(_: Path) -> list[dict]:
    # LinkedIn doesn't export projects in the standard data dump.
    # Return placeholder so the directory isn't empty.
    return [{
        "id":       "project_placeholder",
        "title":    "[add project title]",
        "org":      "",
        "dates":    "",
        "desc":     "Edit this file or add new ones via resume_builder.py",
        "url":      "",
        "keywords": [],
    }]


# ── dispatcher ────────────────────────────────────────────────────────────────

PARSERS = {
    "bio":          parse_bio,
    "experience":   parse_experience,
    "education":    parse_education,
    "skills":       parse_skills,
    "awards":       parse_awards,
    "publications": parse_publications,
    "projects":     parse_projects,
}


# ── main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    linkedin   = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_LINKEDIN
    components = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_COMPONENTS

    if not linkedin.exists():
        print(f"[error] LinkedIn data directory not found: {linkedin}")
        sys.exit(1)

    # ensure component dirs exist
    for d in COMPONENT_DIRS:
        (components / d).mkdir(parents=True, exist_ok=True)

    total = 0
    for category, parser in PARSERS.items():
        folder = components / category
        items  = parser(linkedin)

        if not items:
            print(f"  {category:<14} — no data found (CSV missing or empty)")
            continue

        for item in items:
            slug = item.get("id") or slugify(item.get("title", "item"))
            path = write_component(folder, slug, item)
            print(f"  {category:<14} + {path.name}")
            total += 1

    print(f"\n✓  {total} component files written to {components}/")
    print("\nNext steps:")
    print("  1. Review & edit files in components/ as needed")
    print("  2. python resume_builder.py  ← select items per profile")
    print("  3. hackmyresume BUILD <profile>.json TO out/cv.pdf")


if __name__ == "__main__":
    main()
