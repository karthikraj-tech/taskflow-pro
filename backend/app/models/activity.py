from sqlalchemy import Index

from app.extensions import db
from app.models.user import format_utc, utc_now


class Activity(db.Model):
    __tablename__ = "activities"
    __table_args__ = (
        Index("ix_activities_task_created", "task_id", "created_at"),
        Index("ix_activities_board_created", "board_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    board_id = db.Column(
        db.Integer,
        db.ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = db.Column(db.String(40), nullable=False)
    details = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    board = db.relationship("Board", back_populates="activities")
    task = db.relationship("Task", back_populates="activities")
    actor = db.relationship("User", foreign_keys=[actor_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "board_id": self.board_id,
            "task_id": self.task_id,
            "actor_id": self.actor_id,
            "actor": (
                {
                    "id": self.actor.id,
                    "name": self.actor.name,
                    "email": self.actor.email,
                }
                if self.actor
                else None
            ),
            "action": self.action,
            "details": dict(self.details or {}),
            "created_at": format_utc(self.created_at),
        }
