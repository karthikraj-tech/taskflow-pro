from sqlalchemy import CheckConstraint, Index

from app.extensions import db
from app.models.user import format_utc, utc_now


class Task(db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('todo', 'in_progress', 'review', 'done')",
            name="ck_tasks_status",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_tasks_priority",
        ),
        CheckConstraint("position >= 0", name="ck_tasks_position_non_negative"),
        CheckConstraint("version >= 1", name="ck_tasks_version_positive"),
        Index("ix_tasks_board_status_pos", "board_id", "status", "position"),
        Index("ix_tasks_board_priority", "board_id", "priority"),
        Index("ix_tasks_board_assignee", "board_id", "assignee_id"),
        Index("ix_tasks_board_due_date", "board_id", "due_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    board_id = db.Column(
        db.Integer,
        db.ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="todo")
    priority = db.Column(db.String(16), nullable=False, default="medium")
    due_date = db.Column(db.DateTime(timezone=True), nullable=True)
    assignee_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    tags = db.Column(db.JSON, nullable=False, default=list)
    position = db.Column(db.Integer, nullable=False, default=0)
    version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    board = db.relationship("Board", back_populates="tasks")
    assignee = db.relationship("User", foreign_keys=[assignee_id])
    creator = db.relationship("User", foreign_keys=[created_by])
    comments = db.relationship(
        "Comment",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    activities = db.relationship(
        "Activity",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "board_id": self.board_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "due_date": format_utc(self.due_date),
            "assignee_id": self.assignee_id,
            "assignee": (
                {
                    "id": self.assignee.id,
                    "name": self.assignee.name,
                    "email": self.assignee.email,
                }
                if self.assignee
                else None
            ),
            "created_by": self.created_by,
            "tags": list(self.tags or []),
            "position": self.position,
            "version": self.version,
            "created_at": format_utc(self.created_at),
            "updated_at": format_utc(self.updated_at),
        }
