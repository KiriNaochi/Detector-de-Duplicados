import datetime
from database.connection import get_db

def validate_license_on_start(user_id):
    try:
        db = get_db()
        cursor = db.cursor()

        cursor.execute("""
            SELECT l.is_active, l.expiry_date
            FROM licencias l
            JOIN usuarios u ON u.id = l.usuario_id
            WHERE u.id = %s
        """, (user_id,))

        row = cursor.fetchone()
        if not row:
            return False

        is_active, expiry_date = row
        if not is_active:
            return False

        today = datetime.date.today()
        if expiry_date:
            if isinstance(expiry_date, str):
                expiry_date = datetime.datetime.strptime(expiry_date, "%Y-%m-%d").date()
            if expiry_date < today:
                cursor.execute("""
                    UPDATE licencias l
                    JOIN usuarios u ON u.id = l.usuario_id
                    SET l.is_active = 0
                    WHERE u.id = %s
                """, (user_id,))
                db.commit()
                return False

        return True

    except Exception:
        return False
