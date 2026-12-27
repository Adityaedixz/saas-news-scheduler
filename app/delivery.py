"""Build and send a top stories digest."""
from email.message import EmailMessage
from email.utils import parseaddr
import os
import smtplib
import json
from app.database import DATA_DIR
from sqlalchemy.orm import Session
from app.models import Digest, DigestArticle, Delivery, utc_now

def mail_setting(name, default=None):
    value = os.getenv(name)
    if value:
        return value
    path = DATA_DIR / 'mail_settings.json'
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8')).get(name, default)
    return default

def top_stories(ranked, limit=5):
    seen = set()
    result = []
    for article in sorted(ranked, key=lambda a: a['score'], reverse=True):
        group = article['story']
        if group in seen:
            continue
        seen.add(group)
        result.append(article)
        if len(result) == limit:
            break
    return result

def format_digest(articles):
    lines = ['SaaS & Software News', f'Published in the last 24 hours | {utc_now():%Y-%m-%d %H:%M} UTC', '']
    if not articles:
        lines.append('No qualifying news found in the last 24 hours.')
    for index, article in enumerate(articles, 1):
        lines.extend([f"{index}. {article['title']}", article['summary'], article['url'], ''])
    return '\n'.join(lines)

def send_email(content):
    recipient = mail_setting('NEWS_EMAIL_TO', '')
    sender = mail_setting('NEWS_EMAIL_FROM', '')
    host = mail_setting('NEWS_SMTP_HOST', '')
    if not all((recipient, sender, host)) or not all('@' in parseaddr(v)[1] for v in (recipient, sender)):
        raise ValueError('Email requires NEWS_EMAIL_TO, NEWS_EMAIL_FROM and NEWS_SMTP_HOST')
    message = EmailMessage()
    message['Subject'] = 'SaaS & Software News Digest'
    message['From'] = sender
    message['To'] = recipient
    message.set_content(content)
    port = int(mail_setting('NEWS_SMTP_PORT', '587'))
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        smtp.starttls()
        user = mail_setting('NEWS_SMTP_USER')
        if user:
            smtp.login(user, os.environ['NEWS_SMTP_PASSWORD'])
        smtp.send_message(message)

def email_configured():
    return all(mail_setting(name) for name in ('NEWS_EMAIL_TO', 'NEWS_EMAIL_FROM', 'NEWS_SMTP_HOST', 'NEWS_SMTP_USER')) and bool(os.getenv('NEWS_SMTP_PASSWORD'))

def preview_digest(engine, run_id, ranked):
    articles = top_stories(ranked)
    content = format_digest(articles)
    with Session(engine) as session:
        digest = Digest(run_id=run_id, content=content, status='awaiting_configuration')
        session.add(digest)
        session.flush()
        session.add_all(DigestArticle(digest_id=digest.id, article_id=a['id']) for a in articles)
        session.commit()
        return {'digest_id': digest.id, 'articles': len(articles), 'status': digest.status}

def deliver_digest(engine, run_id, ranked, sender=send_email):
    articles = top_stories(ranked)
    content = format_digest(articles)
    with Session(engine) as session:
        digest = Digest(run_id=run_id, content=content)
        session.add(digest)
        session.flush()
        session.add_all(DigestArticle(digest_id=digest.id, article_id=a['id']) for a in articles)
        delivery = Delivery(digest_id=digest.id, channel='email', attempt_count=1)
        session.add(delivery)
        session.commit()
        try:
            sender(content)
            delivery.status = 'sent'
            delivery.sent_at = utc_now()
            digest.status = 'sent'
        except Exception:
            delivery.status = 'failed'
            digest.status = 'failed'
            session.commit()
            raise
        session.commit()
        return {'digest_id': digest.id, 'articles': len(articles), 'status': 'sent'}
