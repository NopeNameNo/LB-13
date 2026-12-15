# Картридж — каталог игр для оригинального Game Boy

Учебное приложение на Python, Flask и PostgreSQL. В гостевом режиме доступны поиск, фильтры, карточки игр и скачивание ROM. Администратор управляет играми, разработчиками, издателями, жанрами и связями игр с жанрами.

## 1. Как подключить базу

Установите PostgreSQL 16 с клиентом psql и Python 3.12. Откройте терминал в каталоге, где лежат этот README и app.py. Команды для Windows рассчитаны на PowerShell. Если psql не найден, добавьте папку `C:\Program Files\PostgreSQL\16\bin` в PATH (или версию, которая установлена у вас, например `15`).

| Параметр | Значение для локального запуска |
|---|---|
| Хост | localhost |
| Порт | 5432 |
| Имя базы | gameboy |
| Пользователь | postgres |
| Строка подключения | `postgresql://postgres:YOUR_PASSWORD@localhost:5432/gameboy` |

Создайте базу один раз, если её ещё нет. Введите пароль PostgreSQL, заданный при установке.

```sh
psql -h localhost -p 5432 -U postgres -d postgres -c "CREATE DATABASE gameboy ENCODING 'UTF8';"
```

Скопируйте `.env.example` в `.env` командой `Copy-Item .env.example .env` в PowerShell или `cp .env.example .env` в Linux и macOS. В DATABASE_URL замените YOUR_PASSWORD на свой пароль PostgreSQL. Специальные символы в пароле указывайте в URL-кодировке, например %40 вместо @. Замените CHANGE_ME в ADMIN_PASSWORD на отдельный пароль для входа в веб-приложение. Без этой замены вход в управление отключён. Не публикуйте .env.

## 2. Как создать таблицы

Для пустой базы выполните команды по очереди. Первый файл создаёт домены, таблицы, ключи и индексы. Второй добавляет демонстрационные записи. Повторно выполнять эти файлы в заполненной базе не нужно.

```sh
psql -h localhost -p 5432 -U postgres -d gameboy -v ON_ERROR_STOP=1 -f sql/schema.sql
psql -h localhost -p 5432 -U postgres -d gameboy -v ON_ERROR_STOP=1 -f sql/seed.sql
psql -h localhost -p 5432 -U postgres -d gameboy -c "SELECT count(*) FROM games;"
```

Ожидаемый результат последней команды — 8. Если клиент Windows сообщает об ошибке кодировки, задайте `$env:PGCLIENTENCODING="UTF8"` перед запуском psql. Оба файла сохранены в UTF-8.

Если база уже была заполнена старой версией данных и нужно пересоздать её начисто, сначала удалите её и создайте заново:

```sh
psql -h localhost -p 5432 -U postgres -d postgres -c "DROP DATABASE gameboy WITH (FORCE);"
psql -h localhost -p 5432 -U postgres -d postgres -c "CREATE DATABASE gameboy ENCODING 'UTF8';"
```

## 3. Как запустить приложение

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**Linux и macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Откройте [http://127.0.0.1:5000](http://127.0.0.1:5000). Для повторного запуска достаточно последней команды. Остановка — Ctrl+C. Сервер Flask предназначен для локальной демонстрации.

- Введите «met», выберите «Приключения», 1991, Nintendo R&D1 и Nintendo. Откройте Metroid II: Return of Samus и нажмите «Скачать ROM».
- Нажмите «Управление» и введите ADMIN_PASSWORD. Сначала добавьте разработчика и издателя, затем игру. Жанры назначаются флажками или через раздел «Игры и жанры». Карандаш открывает форму, корзина запрашивает подтверждение удаления.
- Каждая новая запись игры требует .gb от 32 КиБ до 8 МиБ. Обложка необязательна. При редактировании оставьте поля файлов пустыми, чтобы сохранить текущие. Если форма отклонена, заново выберите новые файлы. Размер запроса ограничен 16 МиБ.
- Названия, годы и разработчики в seed.sql соответствуют реальным играм для оригинального Game Boy (Tetris, Super Mario Land, The Legend of Zelda: Link's Awakening, Metroid II: Return of Samus, Kirby's Dream Land, Donkey Kong, Pokémon Red / Blue, Castlevania II: Belmont's Revenge). Описания составлены для учебного каталога. Файлы в roms — восемь вариантов одной оригинальной мини-игры с разными начальными координатами цели; они не являются дампами коммерческих картриджей. Стрелками подведите фигурку к ромбу. Проверено в PyBoy со штатным загрузчиком эмулятора. Файлы не содержат логотип из заводского загрузочного ПЗУ. Для пересборки выполните `python tools/build_roms.py` из корня проекта.
- Для резервного копирования сохраните базу и каталоги roms и static/covers. При замене или удалении записи старые файлы сохраняются на диске. Новые загрузки имеют префикс upload_ и исключены из Git. Используйте только файлы, которые вы вправе распространять.
- Для проверки запустите `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` в PowerShell или `.venv/bin/python -m unittest discover -s tests -v` в Linux и macOS. Каждый тест создаёт и удаляет собственную схему PostgreSQL. Пользователю базы требуется право CREATE на базу.