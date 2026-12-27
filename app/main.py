from contextlib import asynccontextmanager
from datetime import timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import make_engine, initialize_database
from app.models import Article, ArticleAnalysis, Digest, DigestArticle, Source, utc_now

STATIC = Path(__file__).resolve().parent / 'static'
IST = ZoneInfo('Asia/Kolkata')

def local_time(value):
    return value.replace(tzinfo=timezone.utc).astimezone(IST).strftime('%d %b, %I:%M %p IST')

def safe_link(url):
    return escape(url, quote=True) if urlsplit(url).scheme in ('http', 'https') else '#'

def story_card(item, index, featured=False):
    title = escape(item['title'])
    summary = escape(item['summary'])
    source = escape(item['source'])
    topic = escape(item['topic'])
    url = safe_link(item['url'])
    label = 'Lead story' if featured else f'Story {index:02d}'
    classes = 'story featured' if featured else 'story'
    return f'''<article class="{classes}" data-story data-topic="{topic.lower()}">
      <div class="story-top"><span class="tag">{topic}</span><span class="sequence">{label}</span></div>
      <h2><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></h2>
      <p class="summary">{summary}</p>
      <div class="story-footer"><div><strong>{source}</strong><span class="date">{escape(item['published'])}</span></div>
      <a class="read-link" href="{url}" target="_blank" rel="noopener noreferrer">Read article <span aria-hidden="true">↗</span></a></div>
    </article>'''

def page_html(items, mode, stamp):
    digest = mode == 'digest'
    heading = 'Top stories' if digest else 'News library'
    description = ('Your ranked briefing of SaaS and software developments.' if digest
                   else 'Browse the latest qualifying articles from your news sources.')
    cards = ''.join(story_card(item, i, digest and i == 1) for i, item in enumerate(items, 1))
    topics = sorted({item['topic'] for item in items})
    options = ''.join(f'<option value="{escape(t.lower(), quote=True)}">{escape(t)}</option>' for t in topics)
    empty = '<div class="empty"><h2>Nothing here yet</h2><p>New stories will appear after the next collection run.</p></div>'
    return f'''<!doctype html>
    <html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{heading} · Software Brief</title><link rel="stylesheet" href="/static/brief.css"></head>
    <body><header class="masthead"><div class="shell header-inner">
      <a class="brand" href="/digest"><span class="brand-mark" aria-hidden="true">S</span><span>Software Brief<small>NEWS INTELLIGENCE</small></span></a>
      <nav aria-label="Main navigation"><a href="/digest" {'aria-current="page"' if digest else ''}>Digest</a>
      <a href="/news" {'' if digest else 'aria-current="page"'}>All news</a></nav>
    </div></header>
    <main class="shell"><section class="hero"><div class="hero-art" aria-hidden="true"></div>
      <div class="hero-copy"><div class="eyebrow"><span class="pulse"></span> SOFTWARE NEWSROOM</div>
      <h1>{heading}</h1><p>{description}</p></div>
      <div class="hero-meta"><span>24 hour coverage</span><span>Updated {escape(stamp)}</span></div>
    </section>
    <section class="content"><div class="section-heading"><div><div class="eyebrow muted">THE BRIEFING</div>
      <h2>{'Selected articles' if digest else 'Recent articles'} <span class="count">{len(items)}</span></h2></div>
      <button class="refresh" type="button" onclick="location.reload()">↻ Refresh</button></div>
    <div class="filters"><label class="search"><span aria-hidden="true">⌕</span>
      <input id="search" type="search" placeholder="Search headlines or summaries" aria-label="Search articles"></label>
      <label class="topic-select"><span class="sr-only">Filter by topic</span><select id="topic">
      <option value="">All topics</option>{options}</select></label></div>
    <div class="stories">{cards or empty}</div>
    <div class="empty" id="no-matches" hidden><h2>No matching stories</h2><p>Try another search or topic.</p></div>
    </section></main><footer class="shell site-footer">Software Brief <span>·</span> Local news workspace</footer>
    <script>
    const search = document.getElementById('search'), topic = document.getElementById('topic');
    const cards = [...document.querySelectorAll('[data-story]')];
    function filter() {{
      let visible = 0;
      cards.forEach(card => {{
        const match = card.textContent.toLowerCase().includes(search.value.toLowerCase().trim())
          && (!topic.value || card.dataset.topic === topic.value);
        card.hidden = !match;
        if (match) visible++;
      }});
      document.getElementById('no-matches').hidden = !cards.length || visible > 0;
    }}
    search.addEventListener('input', filter); topic.addEventListener('change', filter);
    </script></body></html>'''

def create_app(engine=None):
    if engine is None:
        engine = make_engine()

    @asynccontextmanager
    async def lifespan(application):
        initialize_database(engine)
        yield

    application = FastAPI(title='SaaS News Scheduler', lifespan=lifespan)
    application.mount('/static', StaticFiles(directory=STATIC), name='static')

    def article_data(article, analysis, source):
        topics = (analysis.topics if analysis else '').split(',')
        topic = next((t for t in topics if t), 'software').title()
        return {'title': article.title, 'url': article.canonical_url,
                'summary': analysis.summary if analysis else article.summary or '',
                'summary_method': analysis.summary_method if analysis else 'source',
                'published_at': article.published_at.isoformat() + 'Z',
                'published': local_time(article.published_at),
                'source': source.name if source else urlsplit(article.canonical_url).hostname or 'Publisher',
                'topic': topic}

    @application.get('/')
    def home():
        return RedirectResponse('/digest')

    @application.get('/api/v1')
    @application.get('/api/v1/', include_in_schema=False)
    def api_home():
        return {'name': 'SaaS News Scheduler', 'version': 'v1', 'health': '/api/v1/health',
                'documentation': '/docs', 'news': '/news', 'digest': '/digest'}

    @application.get('/api/v1/digests/latest')
    def latest_digest():
        with Session(engine) as session:
            digest = session.scalar(select(Digest).order_by(Digest.id.desc()).limit(1))
            if not digest:
                return {'digest': None, 'articles': []}
            rows = session.execute(select(Article, ArticleAnalysis, Source).join(
                DigestArticle, DigestArticle.article_id == Article.id).outerjoin(
                ArticleAnalysis, ArticleAnalysis.article_id == Article.id).outerjoin(
                Source, Source.id == Article.source_id).where(DigestArticle.digest_id == digest.id
                ).order_by(Article.relevance_score.desc(), Article.id)).all()
            return {'digest': {'id': digest.id, 'created_at': digest.created_at.isoformat() + 'Z',
                               'status': digest.status},
                    'articles': [article_data(*row) for row in rows]}

    @application.get('/digest', response_class=HTMLResponse)
    def digest_page():
        data = latest_digest()
        digest = data['digest']
        if digest:
            from datetime import datetime
            stamp = local_time(datetime.fromisoformat(digest['created_at'].removesuffix('Z')))
        else:
            stamp = 'Awaiting first digest'
        return HTMLResponse(page_html(data['articles'], 'digest', stamp))

    @application.get('/news', response_class=HTMLResponse)
    def news_page():
        now = utc_now()
        with Session(engine) as session:
            rows = session.execute(select(Article, ArticleAnalysis, Source).outerjoin(
                ArticleAnalysis, ArticleAnalysis.article_id == Article.id).outerjoin(
                Source, Source.id == Article.source_id).where(
                Article.published_at >= now - timedelta(hours=24), Article.published_at <= now
                ).order_by(Article.relevance_score.desc(), Article.published_at.desc())).all()
            items = [article_data(a, analysis, source) for a, analysis, source in rows
                     if not a.story_group_id or a.story_group_id == f'story-{a.id}']
        return HTMLResponse(page_html(items, 'news', local_time(now)))

    @application.get('/api/v1/health')
    def health():
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
        return {'status': 'ok', 'database': 'connected'}

    return application

app = create_app()
