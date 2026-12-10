package com.huntingaitan.drops;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.net.Uri;
import android.os.*;
import java.time.OffsetDateTime;

/** Som por dez segundos; aviso visível até abrir ou parar explicitamente. */
public class ChatAlertService extends Service {
    static final int ACTIVE_ID=42001;
    static final long DURATION_MS=10000;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private MediaPlayer player;private Vibrator vibrator;private boolean ringing;
    private AudioManager audio;private AudioFocusRequest focus;
    private ChatOverlay overlay;private Intent current;private int count;
    private final Runnable finishRing=()->{stopAudio();ringing=false;};
    private final BroadcastReceiver screen=new BroadcastReceiver(){@Override public void onReceive(Context c,Intent i){if(Intent.ACTION_SCREEN_OFF.equals(i.getAction()))overlay.hide();else showOverlay();}};

    static void dismiss(Context context){
        DropApplication.prefs(context).edit().remove("pending_chat_alert").apply();
        context.stopService(new Intent(context,ChatAlertService.class));
        context.getSystemService(NotificationManager.class).cancel(ACTIVE_ID);
    }
    static Intent openIntent(Context context,Intent message){
        try{org.json.JSONObject event=new org.json.JSONObject(message.getStringExtra("reply_event"));if(event.optLong("id")>0)return ReplyActivity.intent(context,event).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP);}catch(Exception ignored){}
        return new Intent(context,MainActivity.class).putExtra("kind","chat").putExtra("account",message.getStringExtra("account")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
    }
    private static org.json.JSONObject pending(Context c){try{return new org.json.JSONObject(DropApplication.prefs(c).getString("pending_chat_alert",""));}catch(Exception e){return new org.json.JSONObject();}}
    private static int save(Context c,Intent message){
        org.json.JSONObject p=pending(c);int number=Math.min(999,p.optInt("count")+1);
        try{for(String key:new String[]{"title","body","account","reply_event"})p.put(key,message.getStringExtra(key));p.put("count",number);DropApplication.prefs(c).edit().putString("pending_chat_alert",p.toString()).apply();}catch(Exception ignored){}
        return number;
    }
    static Notification notification(Context c,Intent message,int count){
        PendingIntent view=PendingIntent.getActivity(c,ACTIVE_ID,openIntent(c,message),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop=PendingIntent.getBroadcast(c,ACTIVE_ID,new Intent(c,ChatAlertActionReceiver.class),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        String body=message.getStringExtra("body"),title=message.getStringExtra("title");
        return new Notification.Builder(c,"game_chat").setSmallIcon(R.drawable.ic_drop).setContentTitle(title==null?"Mensagem do Aika":title)
            .setContentText(body).setStyle(new Notification.BigTextStyle().bigText(body)).setContentIntent(view).setCategory(Notification.CATEGORY_MESSAGE)
            .setSubText(count>1?count+" mensagens pendentes":"Toque em Abrir ou Parar").setOngoing(true).setAutoCancel(false).setOnlyAlertOnce(true)
            .setGroup("chat_pending").setGroupAlertBehavior(Notification.GROUP_ALERT_SUMMARY).setVisibility(Notification.VISIBILITY_PRIVATE).setDeleteIntent(stop)
            .addAction(new Notification.Action.Builder(null,"Abrir",view).build()).addAction(new Notification.Action.Builder(null,"Parar",stop).build()).build();
    }
    static void fallback(Context c,Intent message){if(allowed(c))c.getSystemService(NotificationManager.class).notify(ACTIVE_ID,notification(c,message,save(c,message)));}

    static boolean allowed(Context context){
        NotificationManager manager=context.getSystemService(NotificationManager.class);
        NotificationChannel channel=manager.getNotificationChannel("game_chat");
        return manager.areNotificationsEnabled()&&(Build.VERSION.SDK_INT<33||context.checkSelfPermission("android.permission.POST_NOTIFICATIONS")==PackageManager.PERMISSION_GRANTED)
            &&channel!=null&&channel.getImportance()!=NotificationManager.IMPORTANCE_NONE;
    }
    static boolean fresh(String at){try{return Math.abs(System.currentTimeMillis()-OffsetDateTime.parse(at).toInstant().toEpochMilli())<120000;}catch(Exception error){return false;}}
    static boolean launch(Context context,Intent intent){
        if(!allowed(context))return false;
        try{context.startForegroundService(intent.setClass(context,ChatAlertService.class));return true;}
        catch(RuntimeException blocked){return false;}
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();overlay=new ChatOverlay(this);
        IntentFilter f=new IntentFilter();f.addAction(Intent.ACTION_SCREEN_OFF);f.addAction(Intent.ACTION_USER_PRESENT);f.addAction(Intent.ACTION_SCREEN_ON);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(screen,f,Context.RECEIVER_NOT_EXPORTED);else registerReceiver(screen,f);
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(intent!=null&&"STOP".equals(intent.getAction())||!allowed(this)){dismiss(this);stopSelf();return START_NOT_STICKY;}
        boolean restore=intent==null;
        if(restore){org.json.JSONObject p=pending(this);count=p.optInt("count");if(count<1){stopSelf();return START_NOT_STICKY;}intent=new Intent();for(String key:new String[]{"title","body","account","reply_event"})intent.putExtra(key,p.optString(key,null));}
        else count=save(this,intent);
        current=new Intent(intent);Notification n=notification(this,current,count);
        if(Build.VERSION.SDK_INT>=34)startForeground(ACTIVE_ID,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);else startForeground(ACTIVE_ID,n);
        showOverlay();
        // Som é finito. Outra mensagem durante o toque não prolonga seus dez segundos.
        if(!restore&&intent.getBooleanExtra("ring",true)&&!ringing){ringing=true;handler.postDelayed(finishRing,DURATION_MS);play();}
        return START_STICKY;
    }
    private void showOverlay(){if(current!=null)overlay.show(current.getStringExtra("title"),current.getStringExtra("body"),count,()->{try{startActivity(openIntent(this,current));dismiss(this);}catch(RuntimeException ignored){}},()->dismiss(this));}
    private void play(){
        AudioAttributes attributes=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        try{
            audio=getSystemService(AudioManager.class);focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(attributes)
                .setOnAudioFocusChangeListener(change->{if(change<0)finishRing.run();}).build();
            if(audio.requestAudioFocus(focus)==AudioManager.AUDIOFOCUS_REQUEST_GRANTED){
                Uri sound=RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);if(sound==null)sound=RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
                if(sound!=null){player=new MediaPlayer();player.setAudioAttributes(attributes);player.setDataSource(this,sound);player.setLooping(true);player.setOnErrorListener((mp,what,extra)->{stopAudio();return true;});player.prepare();player.start();}
            }
        }catch(Exception unavailable){if(player!=null){player.release();player=null;}}
        NotificationChannel channel=getSystemService(NotificationManager.class).getNotificationChannel("game_chat");
        if(channel!=null&&channel.shouldVibrate()){
            try{vibrator=(Vibrator)getSystemService(VIBRATOR_SERVICE);if(vibrator!=null&&vibrator.hasVibrator())vibrator.vibrate(VibrationEffect.createWaveform(new long[]{0,900,350,900,350,900,350,900,350,900,350,900,350,900,350,900},-1),attributes);}catch(RuntimeException ignored){}
        }
    }
    private void stopAudio(){
        if(player!=null){try{player.stop();}catch(IllegalStateException ignored){}player.release();player=null;}
        if(vibrator!=null){vibrator.cancel();vibrator=null;}
        if(audio!=null&&focus!=null){audio.abandonAudioFocusRequest(focus);focus=null;}
    }
    @Override public void onDestroy(){handler.removeCallbacksAndMessages(null);stopAudio();if(overlay!=null)overlay.hide();try{unregisterReceiver(screen);}catch(IllegalArgumentException ignored){}stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();}
}
