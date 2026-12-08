
"""Launch ChronoMesh AI with an isolated demonstration database."""

import runpy
import sqlite3
import sys

from pathlib import Path
from contextlib import closing


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database


DEMO_DIR = ROOT / "demo"

SOURCE_DB = DEMO_DIR / "chronomesh_demo.db"

LIVE_DB = DEMO_DIR / "chronomesh_live.db"

APP_PATH = ROOT / "app.py"


def prepare_demo_database():

    if not SOURCE_DB.is_file():
        raise FileNotFoundError(
            "Initial demo database not found. "
            "Run demo/load_demo.py first."
        )

    if LIVE_DB.exists():
        return

    with closing(sqlite3.connect(
        SOURCE_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as source:

        count = source.execute(
            "SELECT COUNT(*) FROM memories"
        ).fetchone()[0]

        if count != 15:
            raise RuntimeError(
                f"Expected 15 initial memories, found {count}."
            )

        with closing(sqlite3.connect(
            LIVE_DB
        )) as destination:

            source.backup(destination)


def verify_demo_database():

    with closing(sqlite3.connect(
        LIVE_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as conn:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    if integrity != [("ok",)]:
        raise RuntimeError(
            f"Demo database integrity failure: {integrity}"
        )

    if violations:
        raise RuntimeError(
            "Foreign key violations detected."
        )


def main():

    prepare_demo_database()

    verify_demo_database()

    original_path = database.DB_PATH

    database.DB_PATH = LIVE_DB.resolve()

    try:

        import streamlit as st

        st.sidebar.success(
            "DEMONSTRATION MODE"
        )

        st.sidebar.caption(
            "Using an isolated demonstration database."
        )

        runpy.run_path(
            str(APP_PATH),
            run_name="__main__"
        )

    finally:

        database.DB_PATH = original_path


if __name__ == "__main__":

    main()
