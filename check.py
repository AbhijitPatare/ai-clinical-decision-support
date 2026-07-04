import asyncio, os, bcrypt
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

async def run():
    e = create_async_engine(os.environ["DATABASE_URL"])
    f = async_sessionmaker(e, class_=AsyncSession)
    async with f() as s:
        result = await s.execute(text("SELECT email, hashed_password FROM users WHERE email = :em"), {"em": "admin@clinicalplatform.local"})
        row = result.fetchone()
        if row:
            print(f"Email: {row[0]}")
            print(f"Stored hash: {row[1]}")
            ok = bcrypt.checkpw(b"ChangeMe123!", row[1].encode("utf-8"))
            print(f"Password check: {ok}")
        else:
            print("User not found!")
    await e.dispose()

asyncio.run(run())
