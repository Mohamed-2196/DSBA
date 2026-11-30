"""A student's private notebook: notebooks (one per module by default), the notes in them, and each note's ink.

A note may be about a module (`module_id`) and one of its lessons. It mixes typed rich text and the pictures free on
its pages (`doc`, a ProseMirror document; `text` is its plain text for search), handwriting (`NoteInk`, vector strokes
per sheet, each on paper anchored to the block of text it goes with), pictures and files (the student's uploads it
lists in `uploads`), and optionally a PDF it is written over: a library file (`library_item_id`) or one the student
imported (`pdf_upload_id`).

The notebook's uploads have an hourly limit admins set (`NotebookLimits`), and their counts per student per day
(`NotebookUploadDay`) give Manage its numbers."""

from __future__ import annotations

import datetime as dt
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, check_in, created_ts, uuid_pk

PAPERS = ("blank", "lined", "grid", "dotted")
NO_UPLOADS = text("'{}'")  # (inside Note, `text` is the column)
NO_INK = text("'[]'::jsonb")
DEFAULT_UPLOADS_PER_HOUR = 60


class Notebook(Base):
    __tablename__ = "notebooks"
    __table_args__ = (
        Index("ix_notebooks_user_created", "user_id", "created_at"),
        # one notebook per module per student: a module's notes go to it
        Index(
            "ix_notebooks_user_module",
            "user_id",
            "module_id",
            unique=True,
            postgresql_where=text("module_id IS NOT NULL"),
        ),
        Index("ix_notebooks_module", "module_id"),  # a module deleted (SET NULL)
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    module_id: Mapped[str | None] = mapped_column(ForeignKey("modules.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_ts()
    updated_at: Mapped[datetime] = created_ts()


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        Index("ix_notes_user_updated", "user_id", "updated_at"),  # the student's notes: newest first
        Index("ix_notes_notebook_updated", "notebook_id", "updated_at"),  # a notebook's notes
        Index("ix_notes_user_lesson", "user_id", "lesson_id"),  # a lesson's notes
        Index("ix_notes_user_module", "user_id", "module_id"),  # a module's notes
        Index("ix_notes_module", "module_id"),  # a module deleted (SET NULL)
        Index("ix_notes_lesson", "lesson_id"),  # removing a lesson (RESTRICT)
        # one note per library file per student: "Annotate in my notebook" reopens it
        Index(
            "ix_notes_user_library_item",
            "user_id",
            "library_item_id",
            unique=True,
            postgresql_where=text("library_item_id IS NOT NULL"),
        ),
        Index("ix_notes_library_item", "library_item_id"),  # a library item deleted (SET NULL)
        Index("ix_notes_pdf_upload", "pdf_upload_id"),  # an upload deleted (SET NULL)
        Index("ix_notes_uploads", "uploads", postgresql_using="gin"),  # the notes that show a file
        check_in("paper", PAPERS),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    notebook_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notebooks.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    doc: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default=text("'{}'::jsonb"))
    text: Mapped[str] = mapped_column(Text, default="", server_default="")  # doc as plain text, for search
    paper: Mapped[str] = mapped_column(String(8), default="lined", server_default="lined")
    sheets: Mapped[int] = mapped_column(Integer, default=1, server_default="1")  # paper sheets after any PDF pages
    # The module the note is about: set from where it was started (a module, a lesson, a paper), changeable. A module's
    # notebook holds only that module's notes; the student's own notebooks hold notes on any module, or none.
    module_id: Mapped[str | None] = mapped_column(ForeignKey("modules.id", ondelete="SET NULL"))
    # The lesson the note is about (in its module). A lesson with notes can't be removed.
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="RESTRICT"))
    library_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_items.id", ondelete="SET NULL"))
    pdf_upload_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("uploads.id", ondelete="SET NULL"))
    # The student's files it shows: the pictures and files in its text and on its pages, and its PDF. A file stays in
    # use while any of the student's notes lists it (services/notes.py).
    uploads: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list, server_default=NO_UPLOADS)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")  # one more on every text save
    # Saves in the current minute (text and ink), for the rate limit on saving (services/notes.py).
    saves_since: Mapped[datetime] = created_ts()
    saves: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = created_ts()
    updated_at: Mapped[datetime] = created_ts()


class NoteInk(Base):
    """The handwriting on one sheet of a note: strokes in the sheet's own units (schemas/notes.py SHEET_WIDTH)."""

    __tablename__ = "note_ink"

    note_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"), primary_key=True)
    # 0-999: the PDF's pages (0 its first); 1000 and up: the paper sheets after them (1000 the first)
    sheet: Mapped[int] = mapped_column(Integer, primary_key=True)
    strokes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    updated_at: Mapped[datetime] = created_ts()


class NotebookLimits(Base):
    """The one row of the notebook's limits that admins set: the pictures, files and PDFs a student may upload to
    their notes in an hour."""

    __tablename__ = "notebook_limits"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    uploads_per_hour: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_UPLOADS_PER_HOUR, server_default=str(DEFAULT_UPLOADS_PER_HOUR)
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime | None]


class NotebookUploadDay(Base):
    """One student's notebook uploads on one day (in Bahrain): the uploads started, their bytes, and the ones refused
    at the hourly limit. Only counts: no file names."""

    __tablename__ = "notebook_upload_days"
    __table_args__ = (
        Index("ix_notebook_upload_days_user_day", "user_id", "day", unique=True),
        Index("ix_notebook_upload_days_day", "day"),  # the week's numbers
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[dt.date] = mapped_column(Date)
    uploads: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    capped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # refused at the hourly limit


class SharedNote(Base):
    """A copy of a student's note shared with its module's students: its title, typed text, paper, pages, ink and
    the pictures and files it shows, as they were when it was shared (or last updated). The note itself stays private
    and goes on changing; "Update the shared copy" copies it again. Sharing never shows the student's other notes.

    The copy lists the note files it shows (`uploads`): they stay in use (services/notes.py) while the copy lists them,
    and anyone who may read the copy may read them. A moderator (library.manage) may hide it: hidden, it is 404 to
    everyone but its author and moderators. Its writer may stop sharing it (`withdrawn_at`): the row stays, emptied, so
    sharing the note again finds it as a moderator left it (still hidden). Deleting the note, its notebook or the
    account deletes the copy."""

    __tablename__ = "shared_notes"
    __table_args__ = (
        Index("ix_shared_notes_note", "note_id", unique=True),  # one shared copy per note
        Index("ix_shared_notes_module_shared", "module_id", "shared_at"),  # a module's shared notes, newest first
        Index("ix_shared_notes_user", "user_id"),  # export; the files a student's copies show
        Index("ix_shared_notes_hidden_by", "hidden_by"),  # account deletion (SET NULL)
        Index("ix_shared_notes_uploads", "uploads", postgresql_using="gin"),  # the copies that show a file
        check_in("paper", PAPERS),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    note_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    module_id: Mapped[str] = mapped_column(ForeignKey("modules.id", ondelete="CASCADE"))
    credited: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")  # shown with the name
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    doc: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default=text("'{}'::jsonb"))
    text: Mapped[str] = mapped_column(Text, default="", server_default="")
    paper: Mapped[str] = mapped_column(String(8), default="lined", server_default="lined")
    sheets: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # The ink of every sheet that has some: [{"sheet": 1000, "strokes": [...]}, ...]
    ink: Mapped[list[Any]] = mapped_column(default=list, server_default=NO_INK)
    uploads: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list, server_default=NO_UPLOADS)
    note_version: Mapped[int] = mapped_column(Integer)  # the note's version when it was copied
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    hidden_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    hidden_at: Mapped[datetime | None]
    withdrawn_at: Mapped[datetime | None]  # its writer stopped sharing it: emptied, and shown to nobody
    # the automatic check (services/check_targets.py) holds its pictures from readers: 'checking' or 'held'
    check_state: Mapped[str | None] = mapped_column(String(10))
    shared_at: Mapped[datetime] = created_ts()
    updated_at: Mapped[datetime] = created_ts()  # when it was last copied from the note


class NoteShareEvent(Base):
    """One share, update or unshare of a copy by its writer: what the hourly limit on sharing counts (deleting a
    copy never gives one back)."""

    __tablename__ = "note_share_events"
    __table_args__ = (Index("ix_note_share_events_user_at", "user_id", "at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    at: Mapped[datetime] = created_ts()
