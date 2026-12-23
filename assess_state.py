import asyncio
from database import get_db_async
from sqlalchemy import text

async def check():
    async for db in get_db_async():
        from sqlalchemy import text
        # Check team_sequence
        r = await db.execute(text("SELECT last_number FROM team_sequence WHERE id = 1"))
        row = r.fetchone()
        print(f"team_sequence last_number: {row[0] if row else 'N/A'}")
        
        # Check tables
        for table in ['teams', 'players', 'matches', 'idempotency_keys']:
            r = await db.execute(text(f"SELECT COUNT(*) FROM {table}"))
            count = r.fetchone()[0]
            print(f"{table} count: {count}")
        
        break

asyncio.run(check())
