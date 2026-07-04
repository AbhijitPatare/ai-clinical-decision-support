import asyncio, os, bcrypt
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

async def run():
    e = create_async_engine(os.environ["DATABASE_URL"])
    f = async_sessionmaker(e, class_=AsyncSession)
    async with f() as s:
        result = await s.execute(text("SELECT id, email, hashed_password, role, is_active FROM users WHERE email = :em"), {"em": "admin@clinicalplatform.local"})
        row = result.fetchone()
        if row:
            print(f"Found user: {row[1]}")
            print(f"Role: {row[3]}")
            print(f"Is active: {row[4]}")
            print(f"Hash: {row[2]}")
            ok = bcrypt.checkpw(b"ChangeMe123!", row[2].encode("utf-8"))
            print(f"bcrypt check: {ok}")
        else:
            print("User not found!")
    await e.dispose()

asyncio.run(run())
