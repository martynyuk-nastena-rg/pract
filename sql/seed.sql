INSERT INTO project VALUES(1,'Training serial');
INSERT INTO episode VALUES(1,1,1,'Pilot');
INSERT INTO member VALUES(1,'Artist','artist'),(2,'Director','reviewer');
INSERT INTO task VALUES(1,1,1,'Script','approved'),(2,1,1,'Storyboard','todo');
INSERT INTO dependency VALUES(2,1);
INSERT INTO asset VALUES(1,1,'character','model');
INSERT INTO asset_version(id,asset_id,number,status,uri,author_id)
 VALUES(1,1,1,'approved','assets/character/v001.blend',1),
 (2,1,2,'review','assets/character/v002.blend',1);
INSERT INTO task_input VALUES(2,1);
INSERT INTO review(version_id,reviewer_id,decision,comment)
 VALUES(1,2,'approved','Style accepted');
