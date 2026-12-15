SET client_encoding TO 'UTF8';
-- Вымышленные данные для практикума. Выполнить один раз в пустой схеме.
BEGIN;
INSERT INTO developers(name) VALUES
 ('Nintendo R&D1'), ('Nintendo EAD'), ('HAL Laboratory'), ('Game Freak'), ('Konami');
INSERT INTO publishers(name) VALUES
 ('Nintendo'), ('Konami');
INSERT INTO genres(name) VALUES ('Аркада'), ('Приключения'), ('Гонки'), ('Головоломка'), ('Спорт');

INSERT INTO games(title,release_year,description,developer_id,publisher_id,cover_path,rom_path)
SELECT title, yr, info, d.id, p.id, slug||'.png', slug||'.gb'
FROM (VALUES
 ('Tetris',1989,'С неба падают разноцветные фигуры. Поворачивай их и складывай в ровные линии, пока стакан не переполнился.','Nintendo R&D1','Nintendo','tetris'),
 ('Super Mario Land',1989,'Марио спешит спасти принцессу Дейзи. Прыгай по платформам, собирай монеты и стреляй по врагам в незнакомых землях.','Nintendo R&D1','Nintendo','mario'),
 ('The Legend of Zelda: Link''s Awakening',1993,'Линк просыпается на загадочном острове. Найди восемь инструментов, открой подземелья и разгадай тайну Яйца Ветров.','Nintendo EAD','Nintendo','zelda'),
 ('Metroid II: Return of Samus',1991,'Самус спускается в недра планеты SR388. Уничтожь всех метроидов и найди путь к их гнезду.','Nintendo R&D1','Nintendo','metroid'),
 ('Kirby''s Dream Land',1992,'Кирби отправляется в Страну Снов. Вдыхай врагов, лети по воздуху и верни украденные звёзды королю Дедеде.','HAL Laboratory','Nintendo','kirby'),
 ('Donkey Kong',1994,'Донки Конг снова похитил Полину. Взбирайся по этажам, перепрыгивай бочки и доберись до вершины.','Nintendo EAD','Nintendo','donkey'),
 ('Pokémon Red / Blue',1996,'Начни путешествие с первым покемоном. Собирай существ, сражайся с тренерами и стань чемпионом Лиги.','Game Freak','Nintendo','pokemon'),
 ('Castlevania II: Belmont''s Revenge',1991,'Саймон Бельмонт идёт на замок Дракулы. Пробивайся через залы с монстрами, собирай оружие и одолей тёмного графа.','Konami','Konami','castelvania')
) AS v(title,yr,info,dev,pub,slug)
JOIN developers d ON d.name=v.dev JOIN publishers p ON p.name=v.pub ORDER BY title COLLATE "C";

INSERT INTO game_genre(game_id,genre_id)
SELECT g.id, j.id FROM (VALUES
 ('Tetris','Головоломка'),
 ('Super Mario Land','Аркада'),
 ('The Legend of Zelda: Link''s Awakening','Приключения'),
 ('Metroid II: Return of Samus','Приключения'),('Metroid II: Return of Samus','Аркада'),
 ('Kirby''s Dream Land','Аркада'),
 ('Donkey Kong','Аркада'),('Donkey Kong','Головоломка'),
 ('Pokémon Red / Blue','Приключения'),
 ('Castlevania II: Belmont''s Revenge','Приключения'),('Castlevania II: Belmont''s Revenge','Аркада')
) AS x(title,genre) JOIN games g ON g.title=x.title JOIN genres j ON j.name=x.genre;
COMMIT;
