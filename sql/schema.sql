SET client_encoding TO 'UTF8';
BEGIN;
CREATE DOMAIN catalog_name AS varchar(100)
  CONSTRAINT name_clean CHECK (VALUE = btrim(VALUE) AND VALUE ~ '[^[:space:]]');
CREATE DOMAIN us_year AS smallint
  CONSTRAINT year_range CHECK (VALUE BETWEEN 1989 AND 1999);
-- В таблицах хранятся относительные имена, без каталогов и разделителей.
CREATE DOMAIN asset_name AS varchar(80)
  CONSTRAINT safe_filename CHECK (VALUE ~ '^[a-z0-9_-]+[.](png|jpg|webp|gb)$');

CREATE TABLE developers (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name catalog_name NOT NULL
);
CREATE TABLE publishers (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name catalog_name NOT NULL
);
CREATE TABLE genres (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name catalog_name NOT NULL
);
CREATE UNIQUE INDEX developers_name_uq ON developers (lower(name));
CREATE UNIQUE INDEX publishers_name_uq ON publishers (lower(name));
CREATE UNIQUE INDEX genres_name_uq ON genres (lower(name));

CREATE TABLE games (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  title catalog_name NOT NULL,
  release_year us_year NOT NULL,
  description text NOT NULL CONSTRAINT description_ok
    CHECK (description ~ '[^[:space:]]' AND length(description) <= 2000),
  developer_id integer NOT NULL REFERENCES developers(id) ON DELETE RESTRICT,
  publisher_id integer NOT NULL REFERENCES publishers(id) ON DELETE RESTRICT,
  cover_path asset_name CONSTRAINT cover_format CHECK (cover_path ~ '[.](png|jpg|webp)$'),
  rom_path asset_name NOT NULL CONSTRAINT rom_format CHECK (rom_path ~ '[.]gb$')
);
CREATE UNIQUE INDEX games_title_uq ON games (lower(title));
CREATE INDEX games_dev_idx ON games(developer_id);
CREATE INDEX games_pub_idx ON games(publisher_id);

CREATE TABLE game_genre (
  game_id integer REFERENCES games(id) ON DELETE CASCADE,
  genre_id integer REFERENCES genres(id) ON DELETE RESTRICT,
  PRIMARY KEY(game_id, genre_id)
);
CREATE INDEX game_genre_genre_idx ON game_genre(genre_id);
COMMIT;
