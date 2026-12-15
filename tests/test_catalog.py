"""Проверки на PostgreSQL в отдельной временной схеме."""
import io
import unittest
from uuid import uuid4

import psycopg
from psycopg.conninfo import make_conninfo

from app import app, ROOT, connect, GAME_SQL


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.old = app.config.copy()
        self.schema = "test_" + uuid4().hex
        self.db = psycopg.connect(self.old["DATABASE_URL"], autocommit=True)
        self.addCleanup(self.cleanup)
        self.db.execute("CREATE SCHEMA " + self.schema)
        self.db.execute("SET search_path TO " + self.schema)
        for script in ("schema.sql", "seed.sql"):
            self.db.execute((ROOT / "sql" / script).read_text(encoding="utf-8"))
        app.config.update(TESTING=True, ADMIN_PASSWORD="test",
                          DATABASE_URL=make_conninfo(self.old["DATABASE_URL"],
                                                     options="-c search_path=" + self.schema))
        self.client = app.test_client()
        self.client.get("/login")

    def cleanup(self):
        app.config.update(self.old)
        self.db.execute("DROP SCHEMA IF EXISTS " + self.schema + " CASCADE")
        self.db.close()

    def post(self, url, **data):
        with self.client.session_transaction() as session:
            data["csrf"] = session["csrf"]
        return self.client.post(url, data=data, follow_redirects=True).get_data(as_text=True)

    def login(self):
        self.assertIn("Добавить игру", self.post("/login", password="test"))

    def get(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()[0]

    def test_guest(self):
        self.assertEqual(self.client.get("/admin/games").status_code, 302)
        self.assertEqual(self.client.post("/admin/games/1/delete").status_code, 400)
        self.assertIn("Пароль администратора", self.post("/admin/games/1/delete"))
        self.assertEqual(self.get("SELECT count(*) FROM games"), 8)
        self.assertIn("Неверный пароль", self.post("/login", password="bad"))

    def test_catalog(self):
        body = self.client.get("/?q=ALP&release_year=1991&developer_id=1&publisher_id=1&genre_id=5").text
        self.assertIn("Alpine Quest", body)
        self.assertIn("<span>Спорт</span>", body)
        self.assertNotIn("Astro Dash", body)
        self.assertIn("Игр по заданным условиям нет", self.client.get("/?q=ALP&genre_id=3").text)
        with connect() as db:
            for row in db.execute(GAME_SQL):
                link = "/games/" + str(row["id"])
                self.assertIn(row["developer"], self.client.get(link).text)
                with self.client.get(link + "/rom") as result:
                    self.assertEqual(len(result.data), 32768)
                with self.client.get("/static/covers/" + row["cover_path"]) as result:
                    self.assertEqual(result.status_code, 200)

    def test_references(self):
        self.login()
        for table in ("genres", "developers", "publishers"):
            path = "/admin/" + table
            self.assertIn("Добавить", self.client.get(path).text)
            self.assertIn("Пример", self.post(path+"/new", name="Пример"))
            key = self.get("SELECT id FROM " + table + " WHERE name='Пример'")
            self.assertIn("уже существует", self.post(path+"/new", name="пример"))
            self.assertIn("Новое имя", self.post(f"{path}/{key}/edit", name="Новое имя"))
            self.assertIn("Запись удалена", self.post(f"{path}/{key}/delete"))
            self.assertIn("не удалена", self.post(path+"/1/delete"))
        self.assertEqual(self.get("SELECT count(*) FROM games"), 8)

    def test_pairs(self):
        self.login()
        base = "/admin/game_genre/"
        self.assertIn("Alpine Quest", self.client.get(base+"new").text)
        self.assertIn("Изменения сохранены", self.post(base+"new", game_id=1, genre_id=2))
        self.assertIn("уже назначен", self.post(base+"1-2/edit", game_id=1, genre_id=1))
        self.assertIn("Изменения сохранены", self.post(base+"1-2/edit", game_id=1, genre_id=3))
        self.assertIn("Запись удалена", self.post(base+"1-3/delete"))
        self.assertEqual(self.get("SELECT count(*) FROM game_genre"), 11)

    def test_game(self):
        self.login()
        data = dict(title="New game", release_year=1999, developer_id=1, publisher_id=1,
                    description="Описание", genres=["2", "3"])
        rom = (io.BytesIO((ROOT / "roms/alpine.gb").read_bytes()), "demo.gb")
        cover = (io.BytesIO((ROOT / "static/covers/alpine.png").read_bytes()), "cover.png")
        self.assertIn("New game", self.post("/admin/games/new", rom=rom, cover=cover, **data))
        key, filename, image = self.db.execute(
            "SELECT id, rom_path, cover_path FROM games WHERE title='New game'").fetchone()
        for folder, name in [("roms", filename), ("static/covers", image)]:
            file = ROOT / folder / name
            self.addCleanup(file.unlink, missing_ok=True)
            self.assertTrue(file.is_file())
        data.update(title="Other", genres=["1"], release_year=1989)
        self.assertIn("Other", self.post(f"/admin/games/{key}/edit", **data))
        self.assertEqual(self.get("SELECT genre_id FROM game_genre WHERE game_id=%s", (key,)), 1)
        self.assertIn("Запись удалена", self.post(f"/admin/games/{key}/delete"))
        self.assertEqual(self.get("SELECT count(*) FROM game_genre WHERE game_id=%s", (key,)), 0)
        self.assertEqual(self.get("SELECT count(*) FROM developers"), 4)

    def test_rollback(self):
        self.login()
        data = dict(title="Temporary", release_year=1991, description="Тест",
                    developer_id=1, publisher_id=1, genres=["1"])
        for bad in [dict(release_year=1988), dict(release_year=2000), dict(title=" "),
                    dict(title="astro dash"), dict(genres=["3", "9999"]), dict(publisher_id=999)]:
            self.assertIn("не сохранены", self.post("/admin/games/1/edit", **(data | bad)))
            self.assertEqual(self.get("SELECT title FROM games WHERE id=1"), "Alpine Quest")
            self.assertEqual(self.get("SELECT array_agg(genre_id ORDER BY genre_id) FROM game_genre WHERE game_id=1"), [1, 5])
