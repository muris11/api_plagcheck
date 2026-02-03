from sqlalchemy import Column, Integer, String, Float, TIMESTAMP, func
from app.database import Base


class SystemConfig(Base):
    """Singleton table for admin-configurable settings."""
    __tablename__ = "system_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    app_name = Column(String(100), nullable=False)
    free_max_words = Column(Integer, nullable=False)
    free_daily_checks = Column(Integer, nullable=False)
    lsh_threshold = Column(Float, nullable=False)
    shingle_size = Column(Integer, nullable=False)
    max_sources_display = Column(Integer, nullable=False)
    minhash_num_perm = Column(Integer, nullable=False)
    ai_detection_mode = Column(String(20), nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return f"<SystemConfig(app_name='{self.app_name}')>"
