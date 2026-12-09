"""Создать аккаунт вручную (если регистрация закрыта через ALLOW_REGISTRATION=false).

    python create_user.py email@example.com "Имя Фамилия" [собственник|агент]

Пароль генерируется случайно и печатается один раз.
"""

import secrets
import sys

from app import auth, db


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1].strip().lower()
    name = sys.argv[2].strip()
    role = sys.argv[3] if len(sys.argv) > 3 else "собственник"
    db.init_db()
    if db.get_user_by_email(email):
        print(f"Пользователь {email} уже существует.")
        sys.exit(1)
    password = secrets.token_urlsafe(9)
    db.create_user(email, auth.hash_password(password), name, role=role)
    print(f"Аккаунт создан:\n  почта:  {email}\n  пароль: {password}\nПароль больше не будет показан.")


if __name__ == "__main__":
    main()
