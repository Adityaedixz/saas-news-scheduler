from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, Integer, Float, Boolean, DateTime, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Source(Base):
    __tablename__ = 'sources'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    feed_url: Mapped[str] = mapped_column(Text, unique=True)
    source_type: Mapped[str] = mapped_column(String(30), default='rss')
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(default=1)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime)

class Article(Base):
    __tablename__ = 'articles'
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey('sources.id'))
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text, unique=True)
    published_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    summary: Mapped[str | None] = mapped_column(Text)
    relevance_score: Mapped[float | None] = mapped_column(Float)
    story_group_id: Mapped[str | None] = mapped_column(String(100), index=True)
    content_hash: Mapped[str | None] = mapped_column(String(128))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

class Category(Base):
    __tablename__ = 'categories'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    keywords: Mapped[str] = mapped_column(Text, default='')

class ArticleCategory(Base):
    __tablename__ = 'article_categories'
    article_id: Mapped[int] = mapped_column(ForeignKey('articles.id'), primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id'), primary_key=True)

class Run(Base):
    __tablename__ = 'runs'
    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default='running')
    articles_found: Mapped[int] = mapped_column(default=0)
    articles_accepted: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text)

class RunArticle(Base):
    __tablename__ = 'run_articles'
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey('articles.id'), primary_key=True)
    decision: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str | None] = mapped_column(Text)

class Digest(Base):
    __tablename__ = 'digests'
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default='pending')

class DigestArticle(Base):
    __tablename__ = 'digest_articles'
    digest_id: Mapped[int] = mapped_column(ForeignKey('digests.id'), primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey('articles.id'), primary_key=True)

class Delivery(Base):
    __tablename__ = 'deliveries'
    id: Mapped[int] = mapped_column(primary_key=True)
    digest_id: Mapped[int] = mapped_column(ForeignKey('digests.id'), index=True)
    channel: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), default='pending')
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    attempt_count: Mapped[int] = mapped_column(default=0)

class ArticleAnalysis(Base):
    __tablename__ = 'article_analysis'
    article_id: Mapped[int] = mapped_column(ForeignKey('articles.id'), primary_key=True)
    summary: Mapped[str] = mapped_column(Text)
    summary_method: Mapped[str] = mapped_column(String(40), default='local_extractive')
    topics: Mapped[str] = mapped_column(Text)
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
