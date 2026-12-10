"""Histórico agregado de entradas reais; não confunde estoque com produção."""
import threading
import time
from datetime import datetime, timezone
from item_valuation import prices, normalize


class FarmHistory:
    def __init__(self, store, clock=time.time):
        self.store=store;self.clock=clock;self.lock=threading.Lock()
        self.cached=None;self.cached_at=-float('inf')

    def snapshot(self):
        with self.lock:
            stamp=self.clock()
            if self.cached is not None and 0<=stamp-self.cached_at<30:
                return self.cached
            # Uma única consulta indexada, limitada a 24 horas, para os dois gráficos.
            end=(int(stamp)//3600+1)*3600;start=end-86400
            iso=lambda value:datetime.fromtimestamp(value,timezone.utc).isoformat(timespec='seconds')
            with self.store.db() as db:
                rows=list(db.execute('''SELECT name, CAST(unixepoch(at)/600 AS INTEGER)*600 AS bucket,
                    SUM(quantity) AS quantity FROM events WHERE at>=? AND at<=?
                    GROUP BY name,bucket''',(iso(start),iso(stamp))))
            catalog=prices();periods={}
            for key,step,count in [('2h',600,12),('24h',3600,24)]:
                until=(int(stamp)//step+1)*step;since=until-step*count
                points=[dict(start_epoch=since+i*step,end_epoch=since+(i+1)*step,
                    estimated_gold=0,quantity=0,unpriced_quantity=0,partial=since+(i+1)*step>stamp)
                    for i in range(count)]
                for row in rows:
                    index=(row['bucket']-since)//step
                    if not 0<=index<count:continue
                    point=points[index];quantity=row['quantity'];price=catalog.get(normalize(row['name']))
                    point['quantity']+=quantity
                    if price is None:point['unpriced_quantity']+=quantity
                    else:point['estimated_gold']+=quantity*price
                periods[key]=dict(bucket_seconds=step,points=points,
                    estimated_gold=sum(p['estimated_gold'] for p in points),
                    quantity=sum(p['quantity'] for p in points),
                    unpriced_quantity=sum(p['unpriced_quantity'] for p in points))
            self.cached=dict(basis='observed_inventory_entries',generated_at=iso(stamp),periods=periods)
            self.cached_at=stamp
            return self.cached
