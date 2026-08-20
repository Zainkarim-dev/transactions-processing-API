import asyncio
import asyncpg

async def main():
    conn = await asyncpg.connect(user='postgres', password='Zainmomo10', database='transactions', host='localhost', port=5433)
    rows = await conn.fetch("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='holds'")
    if not rows:
        print('No columns found for table holds')
    else:
        for r in rows:
            print(r['column_name'], r['data_type'])
    await conn.close()

if __name__ == '__main__':
    asyncio.run(main())
