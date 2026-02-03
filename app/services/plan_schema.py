from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import Base


def ensure_plans_schema(db) -> None:
    """Ensure plans table and required columns exist (MySQL)."""
    try:
        db.execute(text("SELECT 1 FROM plans LIMIT 1"))
    except SQLAlchemyError:
        Base.metadata.create_all(bind=db.get_bind())

    result = db.execute(text("SHOW COLUMNS FROM plans"))
    columns = {row[0] for row in result.fetchall()}

    required = {
        "duration_months": "INT NOT NULL DEFAULT 1",
        "description": "VARCHAR(255) NULL",
        "features": "VARCHAR(1000) NULL",
        "is_active": "TINYINT(1) NOT NULL DEFAULT 1",
        "sort_order": "INT NOT NULL DEFAULT 0",
    }

    for name, ddl in required.items():
        if name not in columns:
            db.execute(text(f"ALTER TABLE plans ADD COLUMN {name} {ddl}"))
    db.commit()
