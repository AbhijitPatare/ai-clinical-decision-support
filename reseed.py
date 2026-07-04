import asyncio, os, bcrypt
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

async def run():
    e = create_async_engine(os.environ["DATABASE_URL"])
    f = async_sessionmaker(e, class_=AsyncSession)
    
    hashed = bcrypt.hashpw(b"ChangeMe123!", bcrypt.gensalt()).decode("utf-8")
    print(f"Generated hash: {hashed}")
    
    async with f() as s:
        await s.execute(text("DELETE FROM audit_logs WHERE user_id IN (SELECT id FROM users WHERE email = :em)"), {"em": "admin@clinicalplatform.local"})
        await s.execute(text("DELETE FROM users WHERE email = :em"), {"em": "admin@clinicalplatform.local"})
        await s.execute(
            text("INSERT INTO users (id, email, full_name, hashed_password, role, is_active) VALUES (gen_random_uuid(), :email, :name, :pw, :role, true)"),
            {"email": "admin@clinicalplatform.local", "name": "Platform Administrator", "pw": hashed, "role": "admin"}
        )
        await s.commit()
        print("Admin created successfully!")
    await e.dispose()

asyncio.run(run())
