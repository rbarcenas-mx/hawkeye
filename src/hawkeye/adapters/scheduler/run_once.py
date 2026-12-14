"""One-shot CLI entry point: run exploration and exit.

Callable via `python -m hawkeye.run_once` (or `wsl.exe python -m hawkeye.run_once`
from Windows Task Scheduler).
"""
import asyncio
import logging
import shutil
import sqlite3
from datetime import datetime, timedelta

from hawkeye.adapters.sql.database import SessionLocal
from hawkeye.adapters.sql.models import PriceSnapshotORM
from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.use_cases import ExploreAndDetectDeals
from hawkeye.config import get_settings


def backup_db() -> None:
    settings = get_settings()
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    destination = settings.backup_dir / f"hawkeye-{today}.db"
    if not settings.db_path.exists():
        return
    # ponytail: sqlite3 backup produces a consistent snapshot even under concurrent writes.
    source = sqlite3.connect(settings.db_path)
    try:
        dest = sqlite3.connect(destination)
        try:
            source.backup(dest)
        finally:
            dest.close()
    finally:
        source.close()

    backups = sorted(settings.backup_dir.glob("hawkeye-*.db"))
    for old in backups[:-30]:
        old.unlink()


def prune_snapshots() -> int:
    cutoff = datetime.utcnow() - timedelta(days=365)
    session = SessionLocal()
    try:
        result = session.query(PriceSnapshotORM).filter(
            PriceSnapshotORM.timestamp < cutoff
        ).delete()
        session.commit()
        return result
    finally:
        session.close()


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(name)s: %(message)s")

    with UnitOfWork() as uow:
        result = asyncio.run(ExploreAndDetectDeals(uow, search_profile=get_settings().search_profile()).run(trigger="scheduler"))
        run = uow.runs.find_all(1)
        status = run[0].status.value if run else "unknown"
    print(
        f"run_id={result['run_id']} "
        f"status={status} "
        f"products_seen={result['products_seen']} "
        f"snapshots_saved={result['snapshots_saved']} "
        f"deals_detected={result['deals_detected']} "
        f"errors={len(result['errors'])}"
    )

    backup_db()
    pruned = prune_snapshots()
    print(f"backup ok, pruned={pruned}")


if __name__ == "__main__":
    main()
