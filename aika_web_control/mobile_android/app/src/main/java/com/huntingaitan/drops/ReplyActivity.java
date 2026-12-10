package com.huntingaitan.drops;

import android.app.*;
import android.content.*;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.Gravity;
import android.widget.*;
import com.google.firebase.auth.FirebaseAuth;
import com.google.firebase.firestore.*;
import java.nio.charset.Charset;
import java.util.*;
import org.json.*;

/** Uma resposta exige toque em Enviar. Conta e destinatário vêm da mensagem recebida. */
public class ReplyActivity extends Activity {
    private EditText input;private TextView state,send;private String requestId;private ListenerRegistration listener;private JSONObject event;
    static Intent intent(Context context,JSONObject event){return new Intent(context,ReplyActivity.class).putExtra("event",event.toString());}
    static JSONObject event(Map<String,String> data){
        JSONObject e=new JSONObject();try{String id=data.getOrDefault("event_id","");if(!id.matches("chat_[0-9]+"))return null;
            e.put("id",Long.parseLong(id.substring(5)));for(String key:new String[]{"account","channel","sender","text"})e.put(key,data.getOrDefault(key,""));
        }catch(Exception error){return null;}return e;
    }
    static PendingIntent pending(Context context,JSONObject event){return PendingIntent.getActivity(context,("reply_"+event.optLong("id")).hashCode(),intent(context,event),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);}
    static String invalid(String value){
        String s=value.trim();if(s.isEmpty())return "Escreva sua resposta.";if(s.length()>120)return "Use até 120 caracteres.";
        for(int i=0;i<s.length();i++)if(Character.isISOControl(s.charAt(i)))return "Use uma única linha.";
        if(!Charset.forName("windows-1252").newEncoder().canEncode(s))return "O Aika não aceita emoji nesse chat.";return null;
    }
    private int dp(int n){return Math.round(getResources().getDisplayMetrics().density*n);}
    private TextView text(String value,int size,int color){TextView t=new TextView(this);t.setText(value);t.setTextColor(color);t.setTextSize(size);t.setPadding(0,dp(8),0,dp(8));return t;}
    @Override public void onCreate(Bundle saved){
        super.onCreate(saved);
        try{event=new JSONObject(getIntent().getStringExtra("event"));}catch(Exception error){finish();return;}
        if(event.optLong("id")<=0){finish();return;}
        // Abrir uma conversa interrompe o toque, sem mudar as preferências dos alertas.
        ChatAlertService.dismiss(this);
        LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(dp(23),dp(24),dp(23),dp(24));body.setBackgroundColor(DropUi.BG);
        body.setOnApplyWindowInsetsListener((v,insets)->{v.setPadding(dp(23)+insets.getSystemWindowInsetLeft(),dp(20)+insets.getSystemWindowInsetTop(),dp(23)+insets.getSystemWindowInsetRight(),dp(16)+insets.getSystemWindowInsetBottom());return insets;});
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.addView(body);setContentView(scroll);
        TextView back=text("‹  Voltar",15,DropUi.JADE);back.setOnClickListener(v->finish());body.addView(back);
        String account=event.optString("account"),name=account.equals("erza")?"ErzaSama":account.equals("swethc")?"SweThc":account.equals("domination")?"Domination":"Alfeim";
        TextView heading=text("Responder como "+name,26,DropUi.TEXT);heading.setTypeface(null,Typeface.BOLD);body.addView(heading);
        boolean whisper="whisper".equals(event.optString("channel"));
        body.addView(text(whisper?"Sussurro para "+event.optString("sender"):"Chat próximo · todos ao redor podem ler",14,whisper?0xffc4a2ff:DropUi.GOLD));
        LinearLayout received=new LinearLayout(this);received.setOrientation(LinearLayout.VERTICAL);received.setPadding(dp(16),dp(8),dp(16),dp(12));received.setBackground(DropUi.surface(DropUi.PANEL,dp(17),DropUi.LINE));
        received.addView(text(event.optString("sender"),16,DropUi.JADE));received.addView(text(event.optString("text"),16,DropUi.TEXT));body.addView(received);
        input=new EditText(this);input.setHint("Sua mensagem…");input.setTextColor(DropUi.TEXT);input.setHintTextColor(DropUi.MUTED);input.setTextSize(17);input.setSingleLine(true);input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(120)});input.setPadding(dp(16),dp(18),dp(16),dp(18));input.setBackground(DropUi.surface(0xff0a1420,dp(15),DropUi.LINE));
        LinearLayout.LayoutParams ip=new LinearLayout.LayoutParams(-1,-2);ip.topMargin=dp(20);body.addView(input,ip);
        state=text("A conta do jogo precisa estar aberta no PC. Até 120 caracteres.",13,DropUi.MUTED);body.addView(state);
        send=text("Enviar resposta",17,0xff09261f);send.setGravity(Gravity.CENTER);send.setTypeface(null,Typeface.BOLD);send.setMinHeight(dp(54));send.setBackground(DropUi.surface(DropUi.JADE,dp(15),0));send.setOnClickListener(v->submit());body.addView(send);
        if(saved!=null){input.setText(saved.getString("draft",""));requestId=saved.getString("request_id");}
        if(requestId!=null)watch();body.requestApplyInsets();
    }
    private DocumentReference document(){return FirebaseFirestore.getInstance().collection("drop_devices").document(FirebaseAuth.getInstance().getCurrentUser().getUid()).collection("replies").document(requestId);}
    private void submit(){
        String error=invalid(input.getText().toString());if(error!=null){state.setText(error);return;}
        if(!DropApplication.configured()||FirebaseAuth.getInstance().getCurrentUser()==null||!DropApplication.prefs(this).getBoolean("paired",false)){state.setText("Vincule o celular na aba Conexão antes de responder.");return;}
        requestId=UUID.randomUUID().toString();send.setEnabled(false);input.setEnabled(false);
        Map<String,Object> data=new HashMap<>();data.put("reply_to",event.optLong("id"));data.put("text",input.getText().toString().trim());data.put("status","pending");data.put("created_at",FieldValue.serverTimestamp());data.put("expires_at",new Date(System.currentTimeMillis()+120000));
        state.setText("Enviando ao PC…");document().set(data).addOnFailureListener(e->{state.setText("Não foi possível enviar. Confira sua conexão e abra a conversa novamente.");});watch();
    }
    private void watch(){
        if(FirebaseAuth.getInstance().getCurrentUser()==null)return;
        send.setEnabled(false);input.setEnabled(false);if(listener!=null)listener.remove();
        listener=document().addSnapshotListener(MetadataChanges.INCLUDE,(doc,error)->{
            if(error!=null){state.setText("Não foi possível consultar a resposta. Confira antes de reenviar.");return;}
            if(doc==null||!doc.exists())return;
            String status=doc.getString("status");
            if("pending".equals(status)){state.setText(doc.getMetadata().hasPendingWrites()?"Aguardando conexão. A resposta expira em 2 minutos.":"O PC está processando sua resposta…");return;}
            String message=doc.getString("message");state.setText(("sent".equals(status)?"✓ ":"⚠ ")+(message==null?"Confira o chat do jogo.":message));
            send.setText("sent".equals(status)?"Resposta enviada":"Confira o resultado acima");
        });
    }
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putString("request_id",requestId);out.putString("draft",input.getText().toString());}
    @Override protected void onDestroy(){if(listener!=null)listener.remove();super.onDestroy();}
}
