from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
im=Image.new('RGB',(1800,1460),'white');d=ImageDraw.Draw(im)
fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
f=ImageFont.truetype(fontpath,34);small=ImageFont.truetype(fontpath,29)
def line(points,width=4):d.line(points,fill='black',width=width,joint='curve')
def arrow(points):
 line(points);x,y=points[-1];a,b=points[-2];dx=x-a;dy=y-b
 if abs(dx)>abs(dy):p=[(x,y),(x-17*(1 if dx>0 else -1),y-9),(x-17*(1 if dx>0 else -1),y+9)]
 else:p=[(x,y),(x-9,y-17*(1 if dy>0 else -1)),(x+9,y-17*(1 if dy>0 else -1))]
 d.polygon(p,fill='black')
labels_to_draw=[]
def text(x,y,s,font=f,anchor='mm'):
 labels_to_draw.append((x,y,s,font,anchor))
boxes=[(80,240,450,400),(480,490,850,650),(880,740,1250,900),(1280,990,1650,1150)]
labels=['A1\nПодготовить\nпроизводство','A2\nПодготовить\nресурсы и планы','A3\nСоздать анимацию\nи сборку','A4\nПроверить и\nвыпустить эпизод']
for b,s in zip(boxes,labels):
 d.rectangle(b,outline='black',width=4);text((b[0]+b[2])/2,(b[1]+b[3])/2,s)
# Control bus and individual control inputs.
text(900,65,'Управление: ТЗ, бюджет, сроки, стиль и критерии приёмки')
line([(265,135),(1465,135)])
for x,y,x2,y2 in boxes:arrow([((x+x2)//2,135),((x+x2)//2,y)])
# Main material transformations enter left and leave right.
arrow([(450,320),(465,320),(465,570),(480,570)])
text(470,440,'Сценарий,\nраскадровка, план',small)
arrow([(850,570),(865,570),(865,820),(880,820)])
text(875,690,'Утверждённые\nресурсы',small)
arrow([(1250,820),(1265,820),(1265,1070),(1280,1070)])
text(1270,940,'Версия\nэпизода',small)
# Output wraps below final block, with arrow out of its right side.
arrow([(1650,1070),(1730,1070),(1730,1230),(1480,1230)])
text(1330,1230,'Мастер и архив',small)
# Feedback controls from A4 to A3 and A2.
arrow([(1650,1115),(1750,1115),(1750,1190),(800,1190),(800,700),(1190,700),(1190,740)])
text(1040,1140,'Замечания\nк сборке',small)
arrow([(1650,1125),(1770,1125),(1770,1280),(30,1280),(30,450),(700,450),(700,490)])
text(330,1230,'Изменение ресурса',small)
# Mechanism inheritance is explicit and written instead of a dense crossing bus.
text(870,1360,'Общие механизмы A1–A4: команда, ПО, оборудование и хранилище')
# Inputs and the shared mechanism are detailed by context diagram 6.1.
arrow([(5,320),(80,320)])
text(35,275,'I1',small)
text(330,1400,'I1 — идея и заказ',small)
for x,y,s,font,anchor in labels_to_draw:
 bbox=d.multiline_textbbox((x,y),s,font=font,anchor=anchor,align='center',spacing=7)
 d.rectangle((bbox[0]-5,bbox[1]-3,bbox[2]+5,bbox[3]+3),fill='white')
 d.multiline_text((x,y),s,font=font,fill='black',anchor=anchor,align='center',spacing=7)
im.save(Path(__file__).with_name('process.png'))
