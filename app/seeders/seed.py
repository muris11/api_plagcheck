"""
Database seeder for initial data.
Run: python -m app.seeders.seed
"""
from datetime import datetime, timedelta
from app.database import SessionLocal, engine, Base
from app.models import *
from app.models.user import UserRole
from app.models.corpus_document import SourceType
import bcrypt


def hash_password(password: str) -> str:
    """Hash password using bcrypt directly."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def seed_plans(db):
    """Seed subscription plans."""
    
    plans_data = [
        {
            "name": "Free",
            "price": 0,
            "duration_months": 1,
            "max_words_per_check": 1500,
            "monthly_checks": 100,
            "description": "Untuk pemula",
            "features": '["1.500 kata per cek", "100 cek per bulan", "Deteksi Plagiarisme", "Deteksi AI Dasar"]',
            "is_active": True,
            "sort_order": 1
        },
        {
            "name": "Basic",
            "price": 5000,
            "duration_months": 1,
            "max_words_per_check": 5000,
            "monthly_checks": 5000,
            "description": "Paling hemat",
            "features": '["5.000 kata per cek", "5.000 cek per bulan", "Analisis Mendalam", "Prioritas Server"]',
            "is_active": True,
            "sort_order": 2
        },
        {
            "name": "Pro",
            "price": 10000,
            "duration_months": 1,
            "max_words_per_check": 20000,
            "monthly_checks": 10000,
            "description": "Untuk profesional",
            "features": '["20.000 kata per cek", "10.000 cek per bulan", "Semua fitur Basic", "Full API Access"]',
            "is_active": True,
            "sort_order": 3
        }
    ]

    print("  Checking plans...")
    for p_data in plans_data:
        existing = db.query(Plan).filter(Plan.name == p_data["name"]).first()
        if not existing:
            plan = Plan(**p_data)
            db.add(plan)
            print(f"    + Created plan: {p_data['name']}")
        else:
            # Update existing plan to match new requirements
            existing.price = p_data["price"]
            existing.max_words_per_check = p_data["max_words_per_check"]
            existing.monthly_checks = p_data["monthly_checks"]
            existing.features = p_data["features"]
            existing.description = p_data["description"]
            existing.sort_order = p_data["sort_order"]
            print(f"    . Updated plan: {p_data['name']}")
    
    db.commit()


def seed_admin_user(db):
    """Seed admin user."""
    admin_email = "admin@plagcheck.example.com"
    
    existing = db.query(User).filter(User.email == admin_email).first()
    if not existing:
        admin = User(
            email=admin_email,
            password_hash=hash_password("admin123"),
            name="Admin",
            role=UserRole.ADMIN
        )
        db.add(admin)
        db.commit()
        print(f"  ✓ Created admin user: {admin_email}")
        print(f"    Password: admin123")
    else:
        print(f"  - Admin user already exists: {admin_email}")


def seed_sample_corpus(db):
    """Seed sample corpus document."""
    sample_title = "Sample Academic Document"
    
    existing = db.query(CorpusDocument).filter(CorpusDocument.title == sample_title).first()
    if not existing:
        import hashlib
        sample_text = """
        This is a sample academic document for testing purposes.
        Plagiarism detection systems compare input text against a corpus of known documents.
        The MinHash algorithm creates compact signatures of documents for fast similarity comparison.
        Locality Sensitive Hashing (LSH) enables efficient approximate nearest neighbor search.
        Academic integrity is essential for maintaining the value of educational credentials.
        Students must properly cite sources to avoid accusations of plagiarism.
        Original thinking and proper attribution are hallmarks of scholarly work.
        """
        
        sha256 = hashlib.sha256(sample_text.encode()).hexdigest()
        
        doc = CorpusDocument(
            title=sample_title,
            source_type=SourceType.INTERNAL,
            storage_path="./storage/corpus/sample.txt",
            sha256=sha256,
            is_active=False,  # Will be activated after indexing
            algo_version="v1.0"
        )
        db.add(doc)
        db.commit()
        print(f"  ✓ Created sample corpus document: {sample_title}")
    else:
        print(f"  - Sample corpus already exists: {sample_title}")


def run_seed():
    """Run all seeders."""
    print("\n🌱 Running database seeders...\n")
    
    # Create tables
    print("Creating tables...")
    Base.metadata.create_all(bind=engine)
    print("  ✓ Tables created\n")
    
    db = SessionLocal()
    
    try:
        print("Seeding plans...")
        seed_plans(db)
        
        print("\nSeeding admin user...")
        seed_admin_user(db)
        
        print("\nSeeding sample corpus...")
        seed_sample_corpus(db)
        
        print("\n✅ Seeding complete!\n")
        
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
