from datetime import timedelta
from secrets import token_urlsafe

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import Application, Category, User
from app.services.accounts import passwords

STARTER_DRAFTS = [
    ("inventory", "Inventory", "home-family",
     "Track what you own, when you bought it, and what it might be worth today.",
     "Check what you already own before buying something again.",
     ["Belongings", "Purchase history", "Resale"]),
    ("babylog", "Babylog", "home-family",
     "Record baby feeding, sleep, and daily activities in one place.",
     "Keep track of when your baby last ate or slept.",
     ["Baby care", "Sleep", "Feeding"]),
    ("asset-management", "Asset Management", "money",
     "See your household assets, savings, and investments in one place.",
     "Understand where your household's assets and savings are held.",
     ["Savings", "Investments", "Household assets"]),
]


def seed_drafts(db: Session, owner: User) -> None:
    with db.no_autoflush:
        category_ids = dict(db.execute(select(Category.slug, Category.id)).all())
        existing = set(db.scalars(select(Application.slug)))
    for slug, name, category, summary, problem, tags in STARTER_DRAFTS:
        if slug not in existing:
            if category not in category_ids:
                raise Problem(409, "The initial Home & Family and Money categories are required.")
            db.add(Application(
                slug=slug, name=name, category_id=category_ids[category],
                creator=owner, short_description=summary, problem_statement=problem, tags=tags, status="draft",
            ))


DEMO_APPS = [
    {
        "name": "Shelf Notes", "category": "home-family", "featured": True,
        "short_description": "Keep track of your belongings, receipts, and warranties.",
        "description": "A room-by-room list for things you want to remember you already own.",
        "problem_statement": "Find the details of something you bought without digging through drawers or old emails.",
        "features": ["Organize belongings by room", "Record dates and warranty details", "Find an item by name"],
        "platforms": ["web", "macos"], "tags": ["Home inventory", "Belongings"],
        "keywords": ["Track my belongings", "quản lý đồ đạc"],
    },
    {
        "name": "Little Rhythms", "category": "health-fitness", "featured": True,
        "short_description": "Keep feeding, naps, and baby care on one simple timeline.",
        "description": "A daily record designed for quick entries and easy hand-offs between caregivers.",
        "problem_statement": "Remember when the last feeding or nap happened, even on a busy day.",
        "features": ["Record feeding and naps", "See today's entries at a glance", "Add a short note to an entry"],
        "platforms": ["web", "ios", "android"], "tags": ["Baby care", "Routines"],
        "keywords": ["Record baby feeding", "theo dõi em bé"],
    },
    {
        "name": "Pocket Ledger", "category": "money", "featured": True,
        "short_description": "See where your household money goes, one expense at a time.",
        "description": "A small household ledger for recording everyday spending and reviewing it month by month.",
        "problem_statement": "See recurring expenses and spot small purchases that add up over time.",
        "features": ["Record an expense in seconds", "Group spending by category", "Review monthly totals"],
        "platforms": ["web", "windows"], "tags": ["Budgeting", "Expenses"],
        "keywords": ["Manage my expenses", "quản lý chi tiêu"],
    },
    {
        "name": "Mileage Mate", "category": "utilities", "featured": False,
        "short_description": "Keep up with service dates and maintenance for your car.",
        "description": "A simple maintenance log organized around dates and odometer readings.",
        "problem_statement": "Remember when your vehicle last had an oil change or tire rotation.",
        "features": ["Keep a service history", "Note odometer readings", "Record the next service date"],
        "platforms": ["web", "android"], "tags": ["Vehicles", "Maintenance"],
        "keywords": ["Remember car maintenance", "bảo dưỡng xe"],
    },
    {
        "name": "Parts Drawer", "category": "hobbies", "featured": False,
        "short_description": "Find the resistors, connectors, and little parts you already have.",
        "description": "An inventory for electronics hobbyists who keep components in bins and drawers.",
        "problem_statement": "Find out whether you have a part before ordering more for your next project.",
        "features": ["Label storage locations", "Keep count of parts", "Search by component type"],
        "platforms": ["web", "linux"], "tags": ["Electronics", "Inventory"],
        "keywords": ["Organize electronic parts", "linh kiện điện tử"],
    },
    {
        "name": "Week Sketch", "category": "productivity", "featured": False,
        "short_description": "Make a simple plan for your week and see what still needs doing.",
        "description": "A reusable weekly checklist for errands, small projects, and household chores.",
        "problem_statement": "Keep weekly commitments visible without juggling several lists.",
        "features": ["Plan by day", "Reuse recurring tasks", "See what is still open"],
        "platforms": ["web", "ios"], "tags": ["Planning", "Checklists"],
        "keywords": ["make a weekly plan", "lập kế hoạch tuần"],
    },
]


def seed_demo(db: Session) -> int:
    owner = repo.user_by_name(db, "demo-studio")
    category_ids = dict(db.execute(select(Category.slug, Category.id)).all())
    existing = set(db.scalars(select(Application.slug)))
    if owner is None:
        owner = User(
            username="demo-studio", display_name="Fictional Demo Studio", role="user",
            is_active=False, password_hash=passwords.hash(token_urlsafe(32)),
        )
        db.add(owner)
    added = 0
    for index, entry in enumerate(DEMO_APPS):
        slug = "demo-" + entry["name"].lower().replace(" ", "-")
        if slug in existing:
            continue
        if entry["category"] not in category_ids:
            raise Problem(409, "A demo category is missing. Use a fresh demo data directory to reseed.")
        published_at = utc_now() - timedelta(days=len(DEMO_APPS) - index)
        db.add(Application(
            **{key: value for key, value in entry.items() if key not in {"category", "featured"}},
            slug=slug, category_id=category_ids[entry["category"]], creator=owner,
            is_featured=entry["featured"], status="published", visibility="catalog", published_at=published_at,
            updated_at=published_at, version="0.1 demo",
            privacy_information="Fictional listing for catalog development. It does not collect or store user data.",
        ))
        added += 1
    repo.commit(db)
    return added
