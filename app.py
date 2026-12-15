"""Локальный каталог Game Boy. Запуск и настройка описаны в README."""
import os
import secrets
from pathlib import Path
from uuid import uuid4

import psycopg
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)
from PIL import Image, UnidentifiedImageError
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    DATABASE_URL=os.getenv("DATABASE_URL", "postgresql://postgres@localhost:5432/gameboy"),
    ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD"), MAX_CONTENT_LENGTH=16 * 1024**2,
    SESSION_COOKIE_SAMESITE="Lax",
)
TABLES = dict(games="Игры", developers="Разработчики", publishers="Издатели",
              genres="Жанры", game_genre="Игры и жанры")
LABELS = dict(games="игру", developers="разработчика", publishers="издателя",
              genres="жанр", game_genre="связь")
# SQL-идентификаторы формируются только из этого закрытого списка.
KEYS = {t: ("game_id", "genre_id") if t == "game_genre" else ("id",) for t in TABLES}
REFS = {"developer_id": "developers", "publisher_id": "publishers",
        "game_id": "games", "genre_id": "genres"}
GAME_SQL = """
SELECT g.*, d.name AS developer, p.name AS publisher,
  ARRAY(SELECT j.name::text FROM game_genre a JOIN genres j ON j.id=a.genre_id
        WHERE a.game_id=g.id ORDER BY j.name) AS genres
FROM games g JOIN developers d ON d.id=g.developer_id
JOIN publishers p ON p.id=g.publisher_id
"""


def connect():
    return psycopg.connect(app.config["DATABASE_URL"], row_factory=dict_row)


def options(db, fields):
    result = {}
    for field in fields:
        table = REFS[field]
        name = "title" if table == "games" else "name"
        result[field] = db.execute(f"SELECT id, {name} AS label FROM {table} ORDER BY 2").fetchall()
    return result


@app.before_request
def protect():
    session.setdefault("csrf", secrets.token_hex(24))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400, "Обновите страницу и повторите действие.")
    if request.path.startswith("/admin") and not session.get("admin"):
        return redirect(url_for("login"))


@app.context_processor
def common():
    return dict(tables=TABLES, labels=LABELS, csrf=session["csrf"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = app.config["ADMIN_PASSWORD"]
        if not password or password == "CHANGE_ME":
            flash("Задайте ADMIN_PASSWORD в файле .env и перезапустите приложение.", "bad")
        elif secrets.compare_digest(password.encode(), request.form.get("password", "").encode()):
            session.clear()
            session["admin"] = True
            return redirect(url_for("listing", table="games"))
        else:
            flash("Неверный пароль.", "bad")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("catalog"))


@app.get("/")
def catalog():
    params = []
    where = ["TRUE"]
    q = request.args.get("q", "").strip()
    if q:
        where.append("strpos(lower(g.title),lower(%s)) > 0")
        params.append(q)
    for field, sql in {
        "release_year": "g.release_year=%s", "developer_id": "g.developer_id=%s",
        "publisher_id": "g.publisher_id=%s",
        "genre_id": "EXISTS (SELECT 1 FROM game_genre WHERE game_id=g.id AND genre_id=%s)"
    }.items():
        if request.args.get(field):
            where.append(sql)
            params.append(number(request.args[field]))
    with connect() as db:
        rows = db.execute(GAME_SQL + " WHERE " + " AND ".join(where) + " ORDER BY g.title", params).fetchall()
        choices = options(db, ["genre_id", "developer_id", "publisher_id"])
    return render_template("catalog.html", rows=rows, choices=choices, q=q)


def get_game(game_id):
    with connect() as db:
        return db.execute(GAME_SQL + " WHERE g.id=%s", (game_id,)).fetchone() or abort(404)


@app.get("/games/<int:game_id>")
def detail(game_id):
    return render_template("detail.html", game=get_game(game_id))


@app.get("/games/<int:game_id>/rom")
def download(game_id):
    game = get_game(game_id)
    return send_from_directory(ROOT / "roms", game["rom_path"], as_attachment=True)


def number(value):
    if not value.isascii() or not value.isdecimal() or len(value) > 10 or int(value) > 2147483647:
        abort(400, "Некорректный числовой параметр.")
    return int(value)


def lookup(table, key=None):
    if table not in TABLES:
        abort(404)
    if key is None:
        return "", ()
    ids = tuple(number(x) for x in key.split("-"))
    if len(ids) != len(KEYS[table]):
        abort(404)
    return " AND ".join(f"{col}=%s" for col in KEYS[table]), ids


@app.get("/admin/<table>")
def listing(table):
    lookup(table)
    if table == "games":
        query = GAME_SQL + " ORDER BY g.title"
    elif table == "game_genre":
        query = """SELECT a.*,g.title,j.name FROM game_genre a
                   JOIN games g ON g.id=a.game_id JOIN genres j ON j.id=a.genre_id
                   ORDER BY g.title,j.name"""
    else:
        query = f"SELECT * FROM {table} ORDER BY name"
    with connect() as db:
        rows = db.execute(query).fetchall()
    for row in rows:
        row["key"] = "-".join(str(row[c]) for c in KEYS[table])
    return render_template("list.html", rows=rows, table=table)


def upload(kind, created):
    file = request.files.get(kind)
    if not file or not file.filename:
        return None
    token = "upload_" + uuid4().hex
    if kind == "cover":
        path = ROOT / "static" / "covers" / (token + ".png")
        try:
            with Image.open(file) as im:
                if im.width * im.height > 12000000:
                    raise ValueError("Разрешение обложки превышает 12 мегапикселей.")
                im.thumbnail((1200, 900))
                created.append(path)
                im.convert("RGB").save(path)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ValueError("Не удалось прочитать изображение.")
    else:
        path = ROOT / "roms" / (token + ".gb")
        content = file.read()
        if not file.filename.lower().endswith(".gb") or not 32768 <= len(content) <= 8388608:
            raise ValueError("Укажите файл .gb размером от 32 КиБ до 8 МиБ.")
        created.append(path)
        path.write_bytes(content)
    return path.name


def error_text(exc):
    if isinstance(exc, psycopg.errors.UniqueViolation):
        if exc.diag.constraint_name == "game_genre_pkey":
            return "Этот жанр уже назначен игре."
        return "Запись с таким названием уже существует."
    if isinstance(exc, psycopg.errors.ForeignKeyViolation):
        return "Связь нарушена. Проверьте выбранные значения или сначала удалите зависимые связи и переназначьте игры."
    if isinstance(exc, psycopg.errors.CheckViolation):
        return {"year_range": "Год выпуска в США должен быть от 1989 до 1999.",
                "name_clean": "Введите непустое название.",
                "description_ok": "Введите описание длиной до 2000 символов."}.get(
                    exc.diag.constraint_name, "Данные нарушают ограничение таблицы.")
    if isinstance(exc, psycopg.DataError):
        return "Проверьте длину текста и формат чисел."
    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, OSError):
        return "Не удалось записать файл. Проверьте доступ к каталогу."
    return "База данных отклонила операцию. Проверьте обязательные поля."


@app.route("/admin/<table>/new", methods=["GET", "POST"])
@app.route("/admin/<table>/<key>/edit", methods=["GET", "POST"])
def edit(table, key=None):
    where, ids = lookup(table, key)
    fields = {"games": ["developer_id", "publisher_id"],
              "game_genre": ["game_id", "genre_id"]}.get(table, [])
    with connect() as db:
        old = {}
        if key:
            old = db.execute(f"SELECT * FROM {table} WHERE {where}", ids).fetchone() or abort(404)
        choices = options(db, fields)
        selected = [r["genre_id"] for r in db.execute(
            "SELECT genre_id FROM game_genre WHERE game_id=%s", ids)] if table == "games" and key else []
        if table == "games":
            choices.update(options(db, ["genre_id"]))
    form = dict(old)
    if request.method == "POST":
        created = []
        if table == "games":
            selected = sorted({number(v) for v in request.form.getlist("genres")})
        names = {"games": ["title", "release_year", "description", *fields],
                 "game_genre": fields}.get(table, ["name"])
        values = {n: request.form.get(n, "").strip() for n in names}
        form.update(values)
        try:
            if table == "games":
                values["rom_path"] = upload("rom", created) or old.get("rom_path")
                if not values["rom_path"]:
                    raise ValueError("Добавьте файл .gb.")
                previous = None if request.form.get("remove_cover") else old.get("cover_path")
                values["cover_path"] = upload("cover", created) or previous
            with connect() as db:
                if key:
                    assignments = ", ".join(f"{n}=%s" for n in values)
                    sql = f"UPDATE {table} SET {assignments} WHERE {where}"
                else:
                    marks = ", ".join(["%s"] * len(values))
                    sql = f"INSERT INTO {table} ({', '.join(values)}) VALUES ({marks})"
                row = db.execute(sql + " RETURNING *", (*values.values(), *ids)).fetchone()
                if not row:
                    raise ValueError("Запись уже удалена.")
                if table == "games":
                    db.execute("DELETE FROM game_genre WHERE game_id=%s", (row["id"],))
                    for genre in selected:
                        db.execute("INSERT INTO game_genre VALUES (%s,%s)", (row["id"], genre))
        except (ValueError, psycopg.Error, OSError) as exc:
            for path in created:
                path.unlink(missing_ok=True)
            flash(error_text(exc) + " Изменения не сохранены.", "bad")
        else:
            flash("Изменения сохранены.", "ok")
            return redirect(url_for("listing", table=table))
    return render_template("form.html", table=table, key=key, form=form, choices=choices, selected=selected)


@app.post("/admin/<table>/<key>/delete")
def delete(table, key):
    where, ids = lookup(table, key)
    try:
        with connect() as db:
            if not db.execute(f"DELETE FROM {table} WHERE {where}", ids).rowcount:
                abort(404)
        flash("Запись удалена.", "ok")
    except psycopg.Error as exc:
        flash(error_text(exc) + " Запись не удалена.", "bad")
    return redirect(url_for("listing", table=table))


@app.errorhandler(psycopg.Error)
def database_error(exc):
    return "Нет доступа к каталогу. Проверьте DATABASE_URL и выполнение sql/schema.sql.", 503


@app.errorhandler(413)
def too_large(exc):
    return "Размер запроса превышает 16 МиБ. Вернитесь к форме и выберите файлы меньшего размера.", 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
