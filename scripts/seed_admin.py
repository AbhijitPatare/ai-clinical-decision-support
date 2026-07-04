"""
One-off script to seed an initial admin user so you can log in
immediately after first deploying the stack.

Usage (inside the running app container or local venv):
    python -m scripts.seed_admin
"""
import asyncio

from sqlalchemy import select

from app.core.rbac import Role
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.user import User

ADMIN_EMAIL = "admin@clinicalplatform.local"
ADMIN_PASSWORD = "ChangeMe123!"  # change immediately after first login
ADMIN_NAME = "Platform Administrator"


async def seed_admin() -> None:
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == ADMIN_EMAIL))
        if existing.scalar_one_or_none():
            print(f"Admin user '{ADMIN_EMAIL}' already exists. Skipping.")
            return

        admin = User(
            email=ADMIN_EMAIL,
            full_name=ADMIN_NAME,
            hashed_password=hash_password(ADMIN_PASSWORD),
            role=Role.ADMIN,
        )
        db.add(admin)
        await db.commit()
        print(f"Created admin user: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        print("IMPORTANT: log in and change this password immediately.")


if __name__ == "__main__":
    asyncio.run(seed_admin())
