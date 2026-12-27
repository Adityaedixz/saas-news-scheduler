from datetime import datetime, timedelta, timezone
from calendar import timegm
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import logging
import re
import feedparser
import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Source, Article, Run, RunArticle, utc_now

log = logging.getLogger(__name__)
KEYWORDS = ('saas', 'software', 'enterprise app', 'crm', 'erp', 'developer tool',
            'cloud platform', 'workflow automation', 'productivity app', 'cloud',
            'inference engine', 'infrastructure', 'database', 'coding', 'ai agents',
            'storage', 'developer', 'machine learning')
DEFAULT_FEEDS = {
    'InfoQ': 'https://www.infoq.com/feed/',
    'The Verge': 'https://www.theverge.com/rss/index.xml',
    'CIO Dive': 'https://www.ciodive.com/feeds/news/',
    'TechCrunch': 'https://techcrunch.com/feed/',
    'Google Cloud': 'https://cloud.google.com/blog/products/rss/',
    'Microsoft Azure': 'https://azure.microsoft.com/en-us/blog/feed/',
    'AWS News': 'https://aws.amazon.com/blogs/aws/feed/',
    'Salesforce': 'https://www.salesforce.com/blog/feed/',
}

def canonicalize(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() not in ('http', 'https') or not parts.hostname:
        return None
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or '/', urlencode(query), ''))

def parse_articles(content, now=None):
    now = now or datetime.now(timezone.utc)
    result = []
    for entry in feedparser.parse(content).entries:
        published = entry.get('published_parsed')
        if not re.search(r'\d{1,2}:\d{2}', entry.get('published', '')):
            continue
        url = entry.get('link', '')
        canonical = canonicalize(url)
        if not published or not canonical:
            continue
        stamp = datetime.fromtimestamp(timegm(published), timezone.utc)
        if not now - timedelta(hours=24) <= stamp <= now:
            continue
        title = BeautifulSoup(entry.get('title', ''), 'html.parser').get_text(' ', strip=True)
        summary = BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text(' ', strip=True)
        if not title or not any(word in (title + ' ' + summary).lower() for word in KEYWORDS):
            continue
        result.append(dict(title=title, url=url, canonical_url=canonical,
                           published_at=stamp.replace(tzinfo=None), summary=summary[:1000] or None))
    return result

def seed_sources(engine):
    with Session(engine) as session:
        existing = set(session.scalars(select(Source.feed_url)))
        for name, url in DEFAULT_FEEDS.items():
            if url not in existing:
                session.add(Source(name=name, feed_url=url))
        session.commit()

def collect(engine, fetch=None):
    with Session(engine) as session:
        run = Run()
        session.add(run)
        session.commit()
        run_id = run.id
        sources = [(s.id, s.feed_url) for s in session.scalars(select(Source).where(Source.enabled == True))]
    errors = []
    found = accepted = successes = 0
    with httpx.Client(timeout=20, follow_redirects=True, headers={'User-Agent': 'SaaSNewsScheduler/1.0'}) as client:
        for source_id, url in sources:
            try:
                if fetch:
                    content = fetch(url)
                else:
                    response = client.get(url)
                    response.raise_for_status()
                    content = response.content
                parsed = feedparser.parse(content)
                if not parsed.entries and parsed.get('bozo'):
                    raise ValueError('Response is not a readable feed')
                articles = parse_articles(content)
                found += len(parsed.entries)
                with Session(engine) as session:
                    for item in articles:
                        article = session.scalar(select(Article).where(Article.canonical_url == item['canonical_url']))
                        if article is None:
                            article = Article(source_id=source_id, **item)
                            session.add(article)
                            session.flush()
                            accepted += 1
                        if session.get(RunArticle, (run_id, article.id)) is None:
                            session.add(RunArticle(run_id=run_id, article_id=article.id, decision='accepted'))
                    session.get(Source, source_id).last_fetched_at = utc_now()
                    session.commit()
                successes += 1
            except Exception as exc:
                errors.append(f'Source {source_id}: {type(exc).__name__}: {exc}')
                log.warning('Collection failed for source %s: %s', source_id, exc)
    with Session(engine) as session:
        run = session.get(Run, run_id)
        run.completed_at = utc_now()
        run.status = 'failed' if errors and not successes else 'partial' if errors else 'completed'
        run.articles_found = found
        run.articles_accepted = accepted
        run.error_message = '\n'.join(errors) or None
        session.commit()
        return {'run_id': run_id, 'status': run.status, 'found': found, 'new_articles': accepted, 'errors': errors}
