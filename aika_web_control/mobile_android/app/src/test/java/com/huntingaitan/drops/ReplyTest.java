package com.huntingaitan.drops;
import static org.junit.Assert.*;
import android.content.*;
import org.json.*;
import java.util.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=33)
public class ReplyTest {
    @Test public void textoDoJogoRejeitaEmojiETeclasDeControle(){
        assertNull(ReplyActivity.invalid("olá, tudo bem?"));assertNotNull(ReplyActivity.invalid("oi\nF12"));assertNotNull(ReplyActivity.invalid("😀"));assertNotNull(ReplyActivity.invalid(""));
    }
    @Test public void notificacaoMantemContaCanalERemetente()throws Exception{
        Map<String,String> data=new HashMap<>();data.put("event_id","chat_12");data.put("account","domination");data.put("channel","whisper");data.put("sender","alfeim");data.put("text","opa");
        JSONObject e=ReplyActivity.event(data);assertNotNull(e);assertEquals(12,e.getLong("id"));
        Intent i=ReplyActivity.intent(RuntimeEnvironment.getApplication(),e);JSONObject extra=new JSONObject(i.getStringExtra("event"));assertEquals("domination",extra.getString("account"));assertEquals("alfeim",extra.getString("sender"));
        data.put("event_id","diagnostico");assertNull(ReplyActivity.event(data));
    }
}
