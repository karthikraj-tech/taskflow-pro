from sqlalchemy import Index

from app.extensions import db
from app.models.user import format_utc, utc_now


class Comment(db.Model):
    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_task_created", "task_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    task = db.relationship("Task", back_populates="comments")
    author = db.relationship("User", foreign_keys=[author_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "author_id": self.author_id,
            "author": (
                {
                    "id": self.author.id,
                    "name": self.author.name,
                    "email": self.author.email,
                }
                if self.author
                else None
            ),
            "body": self.body,
            "created_at": format_utc(self.created_at),
            "updated_at": format_utc(self.updated_at),
        }
