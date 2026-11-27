
from getpass import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import Role, User
from app.db.session import SessionLocal


def create_admin():
    db = SessionLocal()

    try:
        # Find the Admin role.
        admin_role = db.scalar(
            select(Role).where(Role.name == "Admin")
        )

        if admin_role is None:
            print("ERROR: Admin role does not exist.")
            print("Run the role seeding script first.")
            return

        # Do not create another Admin if one already exists.
        existing_admin = db.scalar(
            select(User).where(User.role_id == admin_role.id)
        )

        if existing_admin:
            print("An Admin account already exists.")
            print(f"Admin email: {existing_admin.email}")
            return

        email = input("Enter Admin email: ").strip().lower()

        if "@" not in email:
            print("ERROR: Enter a valid email address.")
            return

        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user:
            print(f"An account with {email} already exists.")
            print("It will be promoted to Admin if you confirm.")

            confirmation = input(
                "Continue? Type YES: "
            ).strip()

            if confirmation != "YES":
                print("Operation cancelled.")
                return

            if not existing_user.is_active:
                print("ERROR: This account is inactive.")
                return

            existing_user.role_id = admin_role.id

            db.commit()

            print("Existing account successfully promoted to Admin.")
            return

        full_name = input("Enter Admin full name: ").strip()

        if len(full_name) < 2:
            print("ERROR: Name must contain at least 2 characters.")
            return

        password = getpass("Enter Admin password: ")
        confirm_password = getpass("Confirm Admin password: ")

        if password != confirm_password:
            print("ERROR: Passwords do not match.")
            return

        if len(password) < 8:
            print("ERROR: Password must have at least 8 characters.")
            return

        admin_user = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role_id=admin_role.id,
            is_active=True
        )

        db.add(admin_user)
        db.commit()

        print("\nAdmin account created successfully!")
        print(f"Admin email: {email}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
