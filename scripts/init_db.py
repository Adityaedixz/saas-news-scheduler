from app.database import make_engine, initialize_database
from app.models import Category
from sqlalchemy import select
from sqlalchemy.orm import Session

def main():
    engine = make_engine()
    initialize_database(engine)
    names = ['SaaS', 'Enterprise software', 'AI tools', 'Funding', 'Acquisitions',
             'Pricing', 'Developer tools', 'Cloud software', 'CRM and ERP', 'Automation']
    with Session(engine) as session:
        existing = set(session.scalars(select(Category.name)))
        session.add_all(Category(name=name) for name in names if name not in existing)
        session.commit()
    engine.dispose()
    print('Database initialized with default categories.')

if __name__ == '__main__':
    main()
