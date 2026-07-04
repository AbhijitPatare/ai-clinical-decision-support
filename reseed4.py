import asyncio, os, bcrypt, uuid
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

async def run():
    e = create_async_engine(os.environ["DATABASE_URL"])
    f = async_sessionmaker(e, class_=AsyncSession)
    hashed = bcrypt.hashpw(b"ChangeMe123!", bcrypt.gensalt()).decode("utf-8")
    user_id = uuid.uuid4()
    async with f() as s:
        await s.execute(text("DELETE FROM audit_logs WHERE user_id IN (SELECT id FROM users WHERE email = :em)"), {"em": "admin@clinicalplatform.local"})
        await s.execute(text("DELETE FROM users WHERE email = :em"), {"em": "admin@clinicalplatform.local"})
        await s.execute(text("DELETE FROM users WHERE email = :em"), {"em": "admin@clinical.com"})
        await s.execute(
            text("INSERT INTO users (id, email, full_name, hashed_password, role, is_active) VALUES (:id, :email, :name, :pw, 'admin', true)"),
            {"id": user_id, "email": "admin@clinical.com", "name": "Platform Administrator", "pw": hashed}
        )
        await s.commit()
        result = await s.execute(text("SELECT email FROM users WHERE email = :em"), {"em": "admin@clinical.com"})
        row = result.fetchone()
        print(f"Created: {row[0]}" if row else "Failed!")
    await e.dispose()

asyncio.run(run())
