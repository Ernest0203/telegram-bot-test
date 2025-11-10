from sqlalchemy import Column, Integer, String, JSON
from sqlalchemy.orm import declarative_base

# Используем Base именно для уроков
Base = declarative_base()

class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(String, nullable=False)
    quiz = Column(JSON, nullable=True)  # JSON для вопросов и вариантов
