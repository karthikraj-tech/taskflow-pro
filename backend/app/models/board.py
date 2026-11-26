from sqlalchemy import CheckConstraint, UniqueConstraint

from app.extensions import db
from app.models.user import format_utc, utc_now


class Board(db.Model):
    __tablename__ = "boards"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    owner = db.relationship("User", back_populates="owned_boards")
    members = db.relationship(
        "BoardMember",
        back_populates="board",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    tasks = db.relationship(
        "Task",
        back_populates="board",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    activities = db.relationship(
        "Activity",
        back_populates="board",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(
        self,
        *,
        my_role: str | None = None,
        member_count: int | None = None,
        task_count: int | None = None,
    ) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "owner_id": self.owner_id,
            "created_at": format_utc(self.created_at),
            "updated_at": format_utc(self.updated_at),
        }
        if my_role is not None:
            data["my_role"] = my_role
        if member_count is not None:
            data["member_count"] = member_count
        if task_count is not None:
            data["task_count"] = task_count
        return data


class BoardMember(db.Model):
    __tablename__ = "board_members"
    __table_args__ = (
        UniqueConstraint("board_id", "user_id", name="uq_board_members_board_user"),
        CheckConstraint("role IN ('owner', 'editor', 'viewer')", name="ck_board_members_role"),
    )

    id = db.Column(db.Integer, primary_key=True)
    board_id = db.Column(
        db.Integer,
        db.ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(16), nullable=False)
    added_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    board = db.relationship("Board", back_populates="members")
    user = db.relationship("User", foreign_keys=[user_id], back_populates="memberships")
    inviter = db.relationship("User", foreign_keys=[added_by])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "board_id": self.board_id,
            "user_id": self.user_id,
            "name": self.user.name if self.user else None,
            "email": self.user.email if self.user else None,
            "role": self.role,
            "added_by": self.added_by,
            "created_at": format_utc(self.created_at),
        }
