"""CLI для ручного создания пилотных аккаунтов (без публичной регистрации).

Использование:
    python create_user.py email@example.com "Имя пользователя"

Пароль генерируется случайно и печатается один раз — его нужно сразу передать клиенту.
"""

import secrets
import sys

from app import auth, db


def main() -> None:
    if len(sys.argv) < 2:
        print('Использование: python create_user.py email@example.com ["Имя пользователя"]')
        sys.exit(1)

    email = sys.argv[1].strip().lower()
    display_name = sys.argv[2] if len(sys.argv) > 2 else email.split("@")[0]

    db.init_db()
    if db.get_user_by_email(email):
        print(f"Пользователь с email {email} уже существует.")
        sys.exit(1)

    password = secrets.token_urlsafe(9)
    db.create_user(email=email, password_hash=auth.hash_password(password), display_name=display_name)

    print("Аккаунт создан:")
    print(f"  email:    {email}")
    print(f"  пароль:   {password}")
    print("Передайте эти данные клиенту — пароль больше не будет показан.")


if __name__ == "__main__":
    main()
