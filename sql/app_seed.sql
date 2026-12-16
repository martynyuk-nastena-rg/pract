INSERT INTO project VALUES(1,'Учебный анимационный сериал');
INSERT INTO episode VALUES(1,1,1,'Пилотный эпизод');
INSERT INTO member VALUES(1,'Исполнитель','artist'),(2,'Режиссёр','reviewer'),(3,'Координатор','coordinator');
INSERT INTO task VALUES(1,1,1,'Сценарий','approved'),(2,1,1,'Раскадровка','approved'),(3,1,1,'Анимация','todo'),(4,1,1,'Композитинг','todo'),(5,1,1,'Звук','todo'),(6,1,1,'Мастер эпизода','todo');
INSERT INTO dependency VALUES(2,1),(3,2),(4,3),(5,1),(6,4),(6,5);
INSERT INTO asset VALUES(1,1,'character','model'),(2,1,'background','image');
INSERT INTO asset_version(id,asset_id,number,status,uri,author_id) VALUES(1,1,1,'approved','media/character-v001.txt',1),(2,1,2,'review','media/character-v002.txt',1),(3,2,1,'approved','media/background-v001.txt',1);
INSERT INTO review(version_id,reviewer_id,decision,comment) VALUES(1,2,'approved','Учебный материал принят'),(3,2,'approved','Учебный фон принят');
