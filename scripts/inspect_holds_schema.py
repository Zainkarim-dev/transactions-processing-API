import asyncio
import asyncpg

from app.config import settings

async def main():
    dsn = settings.database_url.replace("+asyncpg", "")
    conn = await asyncpg.connect(dsn=dsn)
    rows = await conn.fetch("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='holds'")
    if not rows:
        print('No columns found for table holds')
    else:
        for r in rows:
            print(r['column_name'], r['data_type'])
    await conn.close()

if __name__ == '__main__':
    asyncio.run(main())
