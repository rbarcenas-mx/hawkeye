from datetime import datetime
from typing import Any, List

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from hawkeye.adapters.sql.database import engine
from hawkeye.config import db_url


class Base(DeclarativeBase):
    pass


class PlatformORM(Base):
    __tablename__ = "platform"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    categories: Mapped[List["CategoryORM"]] = relationship(back_populates="platform")
    products: Mapped[List["ProductORM"]] = relationship(back_populates="platform")


class CategoryORM(Base):
    __tablename__ = "category"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platform.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    platform: Mapped["PlatformORM"] = relationship(back_populates="categories")

    __table_args__ = (UniqueConstraint("platform_id", "external_id", name="uq_category_platform_external"),)


class ProductORM(Base):
    __tablename__ = "product"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platform.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    brand: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    max_historical_price: Mapped[float] = mapped_column(Float, nullable=False)
    target_resale_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    platform: Mapped["PlatformORM"] = relationship(back_populates="products")

    __table_args__ = (UniqueConstraint("platform_id", "external_id", name="uq_product_platform_external"),)


class PriceSnapshotORM(Base):
    __tablename__ = "price_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("category.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    official_reference_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_type: Mapped[str] = mapped_column(String, nullable=False)
    reference_price_final: Mapped[float] = mapped_column(Float, nullable=False)
    discount_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_deal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_price_snapshot_product_timestamp", "product_id", "timestamp"),
        Index("ix_price_snapshot_category_timestamp", "category_id", "timestamp"),
        Index("ix_price_snapshot_run_id", "run_id"),
        Index("ix_price_snapshot_is_deal", "is_deal"),
        Index("ix_price_snapshot_timestamp", "timestamp"),
    )


class DiscountThresholdORM(Base):
    __tablename__ = "discount_threshold"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String, nullable=False)
    platform_id: Mapped[int | None] = mapped_column(ForeignKey("platform.id"), nullable=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("category.id"), nullable=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("product.id"), nullable=True)
    discount_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
            Index(
                "uq_discount_threshold_active_scope_targets",
                "scope",
                "platform_id",
                "category_id",
                "product_id",
                unique=True,
                sqlite_where=text("active = 1"),
            ),
    )


class RunORM(Base):
    __tablename__ = "run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    errors_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    trigger: Mapped[str] = mapped_column(String, nullable=False)


class EquivalenceORM(Base):
    __tablename__ = "equivalence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_a_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    product_b_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    origin: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn: Any, connection_record: Any) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()
