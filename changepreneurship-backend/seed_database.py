"""
Database seeding script for test users.
Run this after fresh database initialization to create test users.

Usage:
    python seed_database.py
"""
import os
import sys
from dotenv import load_dotenv

# Load environment variables from root .env
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.main import app
from src.models.assessment import db
from src.services.complete_user_generator import CompleteUserGenerator
from src.utils.test_fixtures import require_non_production_test_helpers

def seed_database():
    """Seed the database with test users."""
    require_non_production_test_helpers()
    with app.app_context():
        print("[Seed] Starting database seeding...")
        
        # Check if Sarah Chen already exists
        from src.models.assessment import User
        existing = User.query.filter_by(username='sarah_chen_founder').first()
        if existing:
            print(f"[Seed] Sarah Chen already exists (ID: {existing.id})")
            print("[Seed] Skipping seed. To recreate, delete the user first.")
            return
        
        # Create Sarah Chen complete test user
        print("[Seed] Creating Sarah Chen test user...")
        generator = CompleteUserGenerator(db.session)
        
        try:
            user_id = generator.create_complete_user()
            
            if user_id:
                print(f"[Seed] ✓ Successfully created Sarah Chen")
                print(f"[Seed]   Username: sarah_chen_founder")
                print(f"[Seed]   Email: sarah.chen@techvision.io")
                print(f"[Seed]   User ID: {user_id}")
                print("[Seed] Database seeding complete!")
            else:
                print(f"[Seed] ✗ Failed to create user")
                sys.exit(1)
                
        except Exception as exc:
            print(
                f"[Seed] ✗ Error during seeding ({type(exc).__name__})",
                file=sys.stderr,
            )
            sys.exit(1)

if __name__ == '__main__':
    try:
        seed_database()
    except Exception as exc:
        print(
            f"[Seed] ✗ Initialization failed ({type(exc).__name__})",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
