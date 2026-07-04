import asyncio, os
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

async def run():
    e = create_async_engine(os.environ["DATABASE_URL"])
    f = async_sessionmaker(e, class_=AsyncSession)
    async with f() as s:
        await s.execute(text("DELETE FROM audit_logs WHERE user_id IN (SELECT id FROM users WHERE email = :em)"), {"em": "admin@clinicalplatform.local"})
        await s.execute(text("DELETE FROM users WHERE email = :em"), {"em": "admin@clinicalplatform.local"})
        await s.commit()
        print("Done - old admin deleted")
    await e.dispose()

asyncio.run(run())
