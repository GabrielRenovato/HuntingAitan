"""Prova do callback no Domination: não envia pacote, tecla nem clique."""
import json
import traceback
from native_chat_send import NativeSender
from mobile_push import PRIVATE
from drop_monitor import now

sender=None
try:
    sender=NativeSender('domination');sender.connect()
    data=dict(ok=True,at=now(),account='domination',pid=sender.pid,thread=sender.thread,
              callback_thread=sender.chat.inventory.reader.u32(sender.data+48),chat_sent=False)
except Exception as error:data=dict(ok=False,at=now(),error=str(error),detail=traceback.format_exc(),chat_sent=False)
finally:
    if sender:sender.close()
PRIVATE.mkdir(parents=True,exist_ok=True)
(PRIVATE/'reply_thread_probe.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
