package com.huntingaitan.drops;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageManager;
import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;
import java.util.Map;

public class DropMessagingService extends FirebaseMessagingService {
    @Override public void onNewToken(String token) { DropApplication.syncToken(this, token); }
    @Override public void onMessageReceived(RemoteMessage message) {
        if (android.os.Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) return;
        Map<String,String> data = message.getData();
        String event = data.getOrDefault("event_id", message.getMessageId());
        if (event == null) return;
        String seen = DropApplication.prefs(this).getString("seen_events", "|");
        if (seen.contains("|"+event+"|")) return;
        seen += event+"|";
        if (seen.length() > 4000) seen = "|" + seen.substring(seen.length()-3000);
        DropApplication.prefs(this).edit().putString("seen_events", seen).apply();
        RemoteMessage.Notification n = message.getNotification();
        boolean chat = "chat".equals(data.get("kind"));
        String title = n != null ? n.getTitle() : data.getOrDefault("title",(chat?"Mensagem · ":"Drop raro · ")+data.getOrDefault("account_name", "Aika"));
        String body = n != null ? n.getBody() : data.getOrDefault("body",chat?data.getOrDefault("sender", "Jogador")+": "+data.getOrDefault("text", ""):data.getOrDefault("name", "Item raro")+" ×"+data.getOrDefault("quantity", "1"));
        if(chat){
            if(!ChatAlertService.allowed(this))return;
            boolean ring=DropApplication.prefs(this).getBoolean("chat_ring",true)&&"true".equals(data.get("ring"))&&ChatAlertService.fresh(data.get("at"));
            org.json.JSONObject eventData=ReplyActivity.event(data);
            Intent alert=new Intent().putExtra("title",title).putExtra("body",body).putExtra("account",data.get("account")).putExtra("ring",ring).putExtra("reply_event",eventData==null?null:eventData.toString());
            if(message.getPriority()==RemoteMessage.PRIORITY_HIGH&&ChatAlertService.launch(this,alert))return;
            ChatAlertService.fallback(this,alert);return;
        }
        Intent intent = new Intent(this, MainActivity.class).putExtra("account", data.get("account"));
        intent.putExtra("kind",data.get("kind"));
        intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pending = PendingIntent.getActivity(this, event.hashCode(), intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = android.os.Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, chat?"game_chat":"rare_drops") : new Notification.Builder(this).setPriority(Notification.PRIORITY_HIGH);
        builder.setSmallIcon(com.huntingaitan.drops.R.drawable.ic_drop).setContentTitle(title).setContentText(body)
            .setStyle(new Notification.BigTextStyle().bigText(body)).setContentIntent(pending).setAutoCancel(true).setOnlyAlertOnce(true);
        if(chat)builder.setVisibility(Notification.VISIBILITY_PRIVATE);
        if(chat){org.json.JSONObject e=ReplyActivity.event(data);if(e!=null)builder.addAction(new Notification.Action.Builder(null,"Responder",ReplyActivity.pending(this,e)).build());}
        getSystemService(NotificationManager.class).notify("drop_"+event, 1, builder.build());
    }
}
