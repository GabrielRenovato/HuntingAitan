"""Loot por hora: média móvel dos itens novos observados nos últimos dez minutos."""
import threading
import time
from collections import Counter,deque
from datetime import datetime
from item_valuation import prices,normalize


class FarmRate:
    MINIMUM_SECONDS=60
    WINDOW_SECONDS=600

    def __init__(self,accounts,clock=time.monotonic,*,history=None,wall_clock=time.time):
        self.clock=clock;self.accounts=tuple(accounts);self.started=None
        self.ready=set();self.first_seen={};self.entries={a:deque() for a in self.accounts};self.lock=threading.Lock()
        if history:self._restore(history,wall_clock())

    def _restore(self,history,wall_now):
        now=self.clock()
        for account,stamp in history.get('starts',{}).items():
            if account not in self.entries:continue
            age=wall_now-datetime.fromisoformat(stamp).timestamp()
            if age<0:continue
            self.ready.add(account);self.first_seen[account]=now-min(age,self.WINDOW_SECONDS)
        for item in history.get('events',[]):
            account=item['account']
            if account not in self.first_seen:continue
            age=wall_now-datetime.fromisoformat(item['at']).timestamp()
            if 0<=age<self.WINDOW_SECONDS:
                self.entries[account].append((now-age,Counter({(item['item_id'],item['name']):item['quantity']})))
        if self.first_seen:self.started=min(self.first_seen.values())

    def observe(self,account,added):
        with self.lock:
            now=self.clock()
            if self.started is None:self.started=now
            # A primeira amostra é estoque inicial. O histórico restaurado já
            # contém somente entradas novas aceitas pelo detector de posse.
            if account not in self.ready:
                self.ready.add(account);self.first_seen[account]=now;return
            counts=Counter()
            for item in added:counts[(item['item_id'],item['name'])]+=item['quantity']
            if counts:self.entries[account].append((now,counts))
            self._prune(account,now)

    def _prune(self,account,now):
        queue=self.entries[account]
        while queue and queue[0][0]<=now-self.WINDOW_SECONDS:queue.popleft()

    def snapshot(self):
        catalog=prices()
        with self.lock:
            now=self.clock();totals={};all_items={};gold=unknown=quantity=0;rates=[];warming=[]
            for account,queue in self.entries.items():
                self._prune(account,now);counts=Counter()
                for _,entry in queue:counts.update(entry)
                elapsed=min(self.WINDOW_SECONDS,max(0.,now-self.first_seen[account])) if account in self.first_seen else 0.
                measured=account in self.first_seen and elapsed>=self.MINIMUM_SECONDS
                if account in self.first_seen and not measured:warming.append(account)
                amount=unpriced=qty=0;items=[]
                for (id_,name),count in sorted(counts.items()):
                    price=catalog.get(normalize(name));value=None if price is None else price*count
                    item=dict(item_id=id_,name=name,quantity=count,unit_gold=price,estimated_gold=value,
                              quantity_per_hour=round(count*3600/elapsed,2) if measured else None,
                              gold_per_hour=round(value*3600/elapsed) if measured and value is not None else None)
                    items.append(item);qty+=count
                    if price is None:unpriced+=count
                    else:amount+=value
                    key=(id_,name)
                    if key not in all_items:all_items[key]=dict(item_id=id_,name=name,quantity=0,unit_gold=price,
                        estimated_gold=None if price is None else 0,quantity_per_hour=0.,gold_per_hour=None if price is None else 0.,measured=False)
                    combined=all_items[key];combined['quantity']+=count
                    if value is not None:combined['estimated_gold']+=value
                    if measured:
                        combined['measured']=True;combined['quantity_per_hour']+=count*3600/elapsed
                        if value is not None:combined['gold_per_hour']+=value*3600/elapsed
                rate=round(amount*3600/elapsed) if measured else None
                if measured:rates.append(rate)
                totals[account]=dict(estimated_gold=amount,unpriced_quantity=unpriced,quantity=qty,
                    gold_per_hour=rate,elapsed_seconds=int(elapsed),window_seconds=self.WINDOW_SECONDS,items=items)
                gold+=amount;unknown+=unpriced;quantity+=qty
            for item in all_items.values():
                measured=item.pop('measured')
                item['quantity_per_hour']=round(item['quantity_per_hour'],2) if measured else None
                if item['gold_per_hour'] is not None:item['gold_per_hour']=round(item['gold_per_hour']) if measured else None
            items=sorted(all_items.values(),key=lambda i:(-(i['gold_per_hour'] or 0),i['name']))
            elapsed=min(self.WINDOW_SECONDS,max(0.,now-self.started)) if self.started is not None else 0.
            return dict(basis='priced_inventory_entries',scope='rolling_window',window_seconds=self.WINDOW_SECONDS,
                elapsed_seconds=int(elapsed),minimum_seconds=self.MINIMUM_SECONDS,estimated_gold=gold,
                unpriced_quantity=unknown,quantity=quantity,gold_per_hour=sum(rates) if rates else None,
                per_account=totals,items=items,monitored_accounts=len(self.ready),measured_accounts=len(rates),
                warming_accounts=warming,partial=bool(warming))
