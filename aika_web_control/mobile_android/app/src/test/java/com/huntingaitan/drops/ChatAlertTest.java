package com.huntingaitan.drops;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import android.app.NotificationManager;
import android.app.Notification;
import android.content.Context;
import android.content.Intent;
import android.media.AudioManager;
import android.os.Looper;
import android.os.Vibrator;
import java.time.Duration;
import java.time.OffsetDateTime;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ServiceController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.LooperMode;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34)
@LooperMode(LooperMode.Mode.PAUSED)
public class ChatAlertTest {
    private Context context(){Context c=RuntimeEnvironment.getApplication();shadowOf(RuntimeEnvironment.getApplication()).grantPermissions("android.permission.POST_NOTIFICATIONS","android.permission.VIBRATE");return c;}
    private Intent message(){return new Intent().putExtra("title","Sussurro · teste").putExtra("body","Mensagem de teste isolado");}
    @Test public void canaisDeChatEDropSaoIndependentes(){
        NotificationManager m=context().getSystemService(NotificationManager.class);
        assertNotNull(m.getNotificationChannel("rare_drops"));assertNotNull(m.getNotificationChannel("game_chat"));
        assertEquals("Mensagens do Aika",m.getNotificationChannel("game_chat").getName());
        m.deleteNotificationChannel("game_chat");assertFalse(ChatAlertService.allowed(context()));
        assertNotNull(m.getNotificationChannel("rare_drops"));
    }
    @Test public void somEncerraEmDezSegundosEAvisoPermaneceSemMudarSilenciosoOuVolume(){
        Context c=context();AudioManager audio=c.getSystemService(AudioManager.class);audio.setRingerMode(AudioManager.RINGER_MODE_SILENT);
        int volume=audio.getStreamVolume(AudioManager.STREAM_ALARM);
        ServiceController<ChatAlertService> controller=Robolectric.buildService(ChatAlertService.class).create();try{
            ChatAlertService service=controller.get();service.onStartCommand(message(),0,1);
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(9));assertFalse(shadowOf(service).isStoppedBySelf());
            // Uma segunda mensagem não reinicia a duração do alarme atual.
            service.onStartCommand(message(),0,2);shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(1));assertFalse(shadowOf(service).isStoppedBySelf());
            Notification n=shadowOf(service).getLastForegroundNotification();assertEquals(0,n.getTimeoutAfter());assertTrue((n.flags&Notification.FLAG_ONGOING_EVENT)!=0);
            assertEquals("Abrir",n.actions[0].title);assertEquals("Parar",n.actions[1].title);
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMinutes(5));assertFalse(shadowOf(service).isStoppedBySelf());
            assertFalse(shadowOf((Vibrator)c.getSystemService(Context.VIBRATOR_SERVICE)).isVibrating());
            assertEquals(AudioManager.RINGER_MODE_SILENT,audio.getRingerMode());assertEquals(volume,audio.getStreamVolume(AudioManager.STREAM_ALARM));
        }finally{controller.destroy();}
    }
    @Test public void botaoPararInterrompeAntesDoPrazo(){
        context();ServiceController<ChatAlertService> controller=Robolectric.buildService(ChatAlertService.class).create();try{
            ChatAlertService service=controller.get();service.onStartCommand(message(),0,1);service.onStartCommand(new Intent().setAction("STOP"),0,2);
            assertTrue(shadowOf(service).isStoppedBySelf());
            assertEquals("",DropApplication.prefs(context()).getString("pending_chat_alert",""));
        }finally{controller.destroy();}
    }
    @Test public void mensagensAtrasadasNaoDisparamAlarme(){
        assertTrue(ChatAlertService.fresh(OffsetDateTime.now().toString()));assertFalse(ChatAlertService.fresh(OffsetDateTime.now().minusMinutes(3).toString()));assertFalse(ChatAlertService.fresh(null));
    }
    @Test public void avisoRestauradoNaoReiniciaSomNemContador(){
        context();ServiceController<ChatAlertService> first=Robolectric.buildService(ChatAlertService.class).create();
        first.get().onStartCommand(message(),0,1);first.destroy();
        ServiceController<ChatAlertService> restored=Robolectric.buildService(ChatAlertService.class).create();try{
            restored.get().onStartCommand(null,0,1);shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(11));
            assertFalse(shadowOf(restored.get()).isStoppedBySelf());
            assertFalse(shadowOf((Vibrator)context().getSystemService(Context.VIBRATOR_SERVICE)).isVibrating());
            assertTrue(DropApplication.prefs(context()).getString("pending_chat_alert","").contains("\"count\":1"));
        }finally{restored.destroy();}
    }
    @Test public void pararFallbackRemoveAvisoEAbrirMantemMensagemCorreta()throws Exception{
        Context c=context();Intent m=message().putExtra("reply_event","{\"id\":12,\"account\":\"erza\",\"sender\":\"alfeim\",\"channel\":\"whisper\",\"text\":\"oi\"}");
        ChatAlertService.fallback(c,m);NotificationManager manager=c.getSystemService(NotificationManager.class);
        assertNotNull(shadowOf(manager).getNotification(ChatAlertService.ACTIVE_ID));
        Intent open=ChatAlertService.openIntent(c,m);assertEquals(ReplyActivity.class.getName(),open.getComponent().getClassName());
        assertEquals("erza",new org.json.JSONObject(open.getStringExtra("event")).getString("account"));
        new ChatAlertActionReceiver().onReceive(c,new Intent());assertNull(shadowOf(manager).getNotification(ChatAlertService.ACTIVE_ID));
        assertEquals("",DropApplication.prefs(c).getString("pending_chat_alert",""));
    }
}
