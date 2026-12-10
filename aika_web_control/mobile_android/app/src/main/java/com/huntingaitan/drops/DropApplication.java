package com.huntingaitan.drops;

import android.app.Application;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.SharedPreferences;
import com.google.firebase.FirebaseApp;
import com.google.firebase.FirebaseOptions;
import com.google.firebase.auth.FirebaseAuth;
import com.google.firebase.firestore.FirebaseFirestore;
import com.google.firebase.firestore.SetOptions;
import java.util.HashMap;
import org.json.JSONObject;

public class DropApplication extends Application {
    public static SharedPreferences prefs(Context c) { return c.getSharedPreferences("drops", MODE_PRIVATE); }
    @Override public void onCreate() {
        super.onCreate();
        if (android.os.Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel("rare_drops", "Drops raros", NotificationManager.IMPORTANCE_HIGH);
            channel.setDescription("Avisos dos itens raros recebidos pelas suas contas");
            channel.enableVibration(true);
            getSystemService(NotificationManager.class).createNotificationChannel(channel);
            updateChatChannel(this);
        }
        try {
            String raw = prefs(this).getString("firebase", "");
            if (!raw.isEmpty()) initialize(this, new JSONObject(raw));
        } catch (Exception ignored) { }
    }
    public static boolean configured() { try { FirebaseApp.getInstance(); return true; } catch (IllegalStateException e) { return false; } }
    public static void updateChatChannel(Context context){
        NotificationManager manager=context.getSystemService(NotificationManager.class);
        NotificationChannel chat=manager.getNotificationChannel("game_chat");
        if(chat==null){
            chat=new NotificationChannel("game_chat","Mensagens do Aika",NotificationManager.IMPORTANCE_HIGH);
            chat.setDescription("Chat próximo e sussurros. Alerta de até 10 segundos quando ativado no app.");chat.enableVibration(true);
        }
        if(manager.isNotificationPolicyAccessGranted())chat.setBypassDnd(true);
        manager.createNotificationChannel(chat);
    }
    public static void initialize(Context context, JSONObject config) throws Exception {
        if (FirebaseApp.getApps(context).isEmpty()) {
            FirebaseOptions options = new FirebaseOptions.Builder().setProjectId(config.getString("project_id"))
                .setApplicationId(config.getString("app_id")).setApiKey(config.getString("api_key"))
                .setGcmSenderId(config.getString("sender_id")).build();
            FirebaseApp.initializeApp(context, options);
        } else if (!FirebaseApp.getInstance().getOptions().getProjectId().equals(config.getString("project_id"))) {
            throw new IllegalStateException("Este app já está vinculado a outro Firebase. Limpe os dados do app antes de trocar de projeto.");
        }
        prefs(context).edit().putString("firebase", config.toString()).apply();
    }
    public static void syncToken(Context c, String token) {
        prefs(c).edit().putString("fcm_token", token).apply();
        if (!configured() || FirebaseAuth.getInstance().getCurrentUser() == null || !prefs(c).getBoolean("paired", false)) return;
        String uid = FirebaseAuth.getInstance().getCurrentUser().getUid();
        HashMap<String,Object> update = new HashMap<>(); update.put("fcm_token", token);
        update.put("chat_app_version",3);
        FirebaseFirestore.getInstance().document("drop_devices/"+uid+"/settings/main").set(update, SetOptions.merge());
    }
}
