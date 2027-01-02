import json
from analytics.v48 import DATA
BOOK=DATA/'experimental'
def load(day):
 p=BOOK/'latest.json'
 if p.exists():
  data=json.loads(p.read_text(encoding='utf8'))
  if data['day']==str(day)[:10]:
   feed=DATA/'experts/latest.json'
   if feed.exists():
    experts=json.loads(feed.read_text(encoding='utf8'))
    if experts['day']==data['day']:data['experts']=experts
   return data

