import sys
sys.path.insert(0, 'c:/github repo/MULTI-AGENT DATA ANALYTICS')
import config
from sqlalchemy import create_engine, text

engine = create_engine(config.DATABASE_URL)
with engine.connect() as conn:
    rows = conn.execute(text("""
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position
    """)).fetchall()
    for r in rows:
        print(f"{r[0]:<30} {r[1]:<30} {r[2]}")
