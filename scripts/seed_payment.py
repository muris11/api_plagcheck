
import sys
import os

# Add parent directory to path so we can import app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine
from app.models.user import User
from app.models.plan import Plan
from app.models.payment import PaymentProof, PaymentStatus
from app.config import get_settings
import shutil

def seed_payment():
    db = SessionLocal()
    settings = get_settings()
    
    try:
        print("Seeding payment proof...")
        
        # 1. Get User
        user = db.query(User).filter(User.email == "user@example.com").first()
        if not user:
            print("User 'user@example.com' not found. Please register/seed users first.")
            return

        # 2. Get Plan
        plan = db.query(Plan).filter(Plan.name == "Pro").first()
        if not plan:
            # Create if missing
             plan = Plan(
                name="Pro", max_words_per_check=5000, monthly_checks=100,
                price=150000, features="Everything in Basic; Priority support",
                sort_order=2
            )
             db.add(plan)
             db.commit()
             db.refresh(plan)
             print("Created Pro plan.")

        # 3. Create Dummy Proof File
        proofs_dir = os.path.join(settings.uploads_path, "payments")
        os.makedirs(proofs_dir, exist_ok=True)
        filename = "dummy_proof.jpg"
        filepath = os.path.join(proofs_dir, filename)
        
        # Create a simple text file disguising as jpg or copy a real one if available.
        # Ideally we'd copy a real image, but for now a placeholder is fine.
        with open(filepath, "w") as f:
            f.write("This is a dummy payment proof file content.")
            
        print(f"Created proof file at {filepath}")

        # 4. Create PaymentProof Record
        # Check if already exists to avoid duplicates
        existing = db.query(PaymentProof).filter(
            PaymentProof.user_id == user.id, 
            PaymentProof.plan_id == plan.id,
            PaymentProof.status == PaymentStatus.PENDING
        ).first()
        
        if existing:
            print(f"Pending payment already exists for user {user.id}")
        else:
            payment = PaymentProof(
                user_id=user.id,
                plan_id=plan.id,
                amount=150000,
                method="gopay",
                proof_path=filepath,
                status=PaymentStatus.PENDING,
                note="Test payment via seeder"
            )
            db.add(payment)
            db.commit()
            print(f"Created PaymentProof ID: {payment.id}")

    except Exception as e:
        print(f"Error seeding payment: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_payment()
