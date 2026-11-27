from sqlalchemy import select

from app.db.session import SessionLocal
from app.db.models import Role


DEFAULT_ROLES = [
    {
        "name": "Admin",
        "description": "Full system administration access"
    },
    {
        "name": "Project Manager",
        "description": "Manage assigned projects and team members"
    },
    {
        "name": "Team Member",
        "description": "Work on assigned tasks and projects"
    }
]


def seed_roles():

    db = SessionLocal()

    try:
        for role_data in DEFAULT_ROLES:

            existing_role = db.scalar(
                select(Role).where(
                    Role.name == role_data["name"]
                )
            )

            if existing_role is None:

                new_role = Role(**role_data)

                db.add(new_role)

                print(f"Created role: {role_data['name']}")

            else:
                print(f"Role already exists: {role_data['name']}")

        db.commit()

        print("Role seeding completed successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_roles()