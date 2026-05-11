import unittest
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------------------
# 1. Модуль для тестирования избранного (имитация localStorage)
# ---------------------------
class FavoriteStorage:
    """Эмуляция localStorage для тестов."""
    def __init__(self):
        self.storage = {}
    def get_favorites(self):
        return self.storage.get('favorites', [])
    def add_favorite(self, ex_id):
        favs = self.get_favorites()
        if ex_id not in favs:
            favs.append(ex_id)
            self.storage['favorites'] = favs
    def remove_favorite(self, ex_id):
        favs = self.get_favorites()
        if ex_id in favs:
            favs.remove(ex_id)
            self.storage['favorites'] = favs

# ---------------------------
# 2. Вспомогательные функции для работы с тестовой БД
# ---------------------------
def create_test_db():
    """Создаёт временную БД со схемой из schema.sql и включает FOREIGN KEYS."""
    conn = sqlite3.connect(':memory:')
    conn.execute("PRAGMA foreign_keys = ON")   # ключевое включение
    schema_path = os.path.join(os.path.dirname(__file__), '..', 'schema.sql')
    with open(schema_path, 'r', encoding='utf-8') as f:
        conn.executescript(f.read())
    return conn

# ---------------------------
# 3. Тесты
# ---------------------------
class TestTrainingCMS(unittest.TestCase):

    # ---------- Тесты избранного (localStorage) ----------
    def test_01_add_favorite(self):
        storage = FavoriteStorage()
        storage.add_favorite(10)
        self.assertIn(10, storage.get_favorites())

    def test_02_add_duplicate_favorite(self):
        storage = FavoriteStorage()
        storage.add_favorite(5)
        storage.add_favorite(5)
        self.assertEqual(storage.get_favorites().count(5), 1)

    def test_03_remove_favorite(self):
        storage = FavoriteStorage()
        storage.add_favorite(7)
        storage.remove_favorite(7)
        self.assertNotIn(7, storage.get_favorites())

    def test_04_remove_nonexistent(self):
        storage = FavoriteStorage()
        storage.remove_favorite(99)   # не должно быть ошибки
        self.assertEqual(storage.get_favorites(), [])

    # ---------- Тесты хеширования паролей ----------
    def test_05_password_hashing(self):
        password = "student123"
        hashed = generate_password_hash(password)
        self.assertTrue(check_password_hash(hashed, password))
        self.assertFalse(check_password_hash(hashed, "wrong"))

    # ---------- Тесты работы с БД (упражнения) ----------
    def test_06_insert_exercise(self):
        conn = create_test_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO muscle_group (name) VALUES (?)", ("Грудные",))
        mg_id = cursor.lastrowid
        cursor.execute('''INSERT INTO exercise (name, description, technique, difficulty, photo_url, muscle_group_id)
                          VALUES (?, ?, ?, ?, ?, ?)''',
                       ("Жим лёжа", "Описание", "Техника", "medium", "http://test.com", mg_id))
        conn.commit()
        cursor.execute("SELECT name FROM exercise WHERE id = ?", (cursor.lastrowid,))
        row = cursor.fetchone()
        self.assertEqual(row[0], "Жим лёжа")
        conn.close()

    def test_07_filter_exercises_by_muscle(self):
        conn = create_test_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO muscle_group (name) VALUES ('Грудные')")
        mg_id1 = cursor.lastrowid
        cursor.execute("INSERT INTO muscle_group (name) VALUES ('Спина')")
        mg_id2 = cursor.lastrowid
        cursor.execute("INSERT INTO exercise (name, muscle_group_id) VALUES ('Жим', ?)", (mg_id1,))
        cursor.execute("INSERT INTO exercise (name, muscle_group_id) VALUES ('Тяга', ?)", (mg_id2,))
        conn.commit()
        cursor.execute("SELECT name FROM exercise WHERE muscle_group_id = ?", (mg_id1,))
        rows = cursor.fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "Жим")
        conn.close()

    # ---------- Тесты тренировок (связки и логи) ----------
    def test_08_create_workout_with_exercises(self):
        conn = create_test_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO user (email, password) VALUES (?, ?)", ("test@ex.com", "hash"))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO muscle_group (name) VALUES ('Грудные')")
        mg_id = cursor.lastrowid
        cursor.execute("INSERT INTO exercise (name, muscle_group_id) VALUES ('Жим', ?)", (mg_id,))
        ex_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout (name, user_id) VALUES (?, ?)", ("Моя тренировка", user_id))
        workout_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout_exercise (workout_id, exercise_id, sets, reps) VALUES (?, ?, ?, ?)",
                       (workout_id, ex_id, 3, 10))
        conn.commit()
        cursor.execute("SELECT COUNT(*) FROM workout_exercise WHERE workout_id = ?", (workout_id,))
        count = cursor.fetchone()[0]
        self.assertEqual(count, 1)
        conn.close()

    def test_09_delete_workout_cascade(self):
        conn = create_test_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO user (email, password) VALUES (?, ?)", ("del@ex.com", "hash"))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO muscle_group (name) VALUES ('Спина')")
        mg_id = cursor.lastrowid
        cursor.execute("INSERT INTO exercise (name, muscle_group_id) VALUES ('Тяга', ?)", (mg_id,))
        ex_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout (name, user_id) VALUES (?, ?)", ("Тест", user_id))
        workout_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout_exercise (workout_id, exercise_id) VALUES (?, ?)", (workout_id, ex_id))
        we_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout_log (workout_exercise_id, set_number, reps_done) VALUES (?, ?, ?)",
                       (we_id, 1, 12))
        conn.commit()
        cursor.execute("DELETE FROM workout WHERE id = ?", (workout_id,))
        conn.commit()
        cursor.execute("SELECT COUNT(*) FROM workout_exercise WHERE workout_id = ?", (workout_id,))
        self.assertEqual(cursor.fetchone()[0], 0)
        cursor.execute("SELECT COUNT(*) FROM workout_log WHERE workout_exercise_id = ?", (we_id,))
        self.assertEqual(cursor.fetchone()[0], 0)
        conn.close()

    def test_10_log_workout_set(self):
        conn = create_test_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO user (email, password) VALUES (?, ?)", ("log@ex.com", "hash"))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO muscle_group (name) VALUES ('Ноги')")
        mg_id = cursor.lastrowid
        cursor.execute("INSERT INTO exercise (name, muscle_group_id) VALUES ('Присед', ?)", (mg_id,))
        ex_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout (name, user_id) VALUES (?, ?)", ("Ноги день", user_id))
        workout_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout_exercise (workout_id, exercise_id, sets, reps) VALUES (?, ?, ?, ?)",
                       (workout_id, ex_id, 3, 10))
        we_id = cursor.lastrowid
        cursor.execute("INSERT INTO workout_log (workout_exercise_id, set_number, reps_done, weight_used) VALUES (?, ?, ?, ?)",
                       (we_id, 1, 15, 50.0))
        conn.commit()
        cursor.execute("SELECT reps_done, weight_used FROM workout_log WHERE workout_exercise_id = ? AND set_number = 1", (we_id,))
        row = cursor.fetchone()
        self.assertEqual(row[0], 15)
        self.assertEqual(row[1], 50.0)
        conn.close()

if __name__ == '__main__':
    unittest.main()
