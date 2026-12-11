package com.huntingaitan.drops;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.Notification;
import android.app.NotificationManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.*;
import com.google.firebase.auth.FirebaseAuth;
import com.google.firebase.firestore.FirebaseFirestore;
import com.google.firebase.firestore.ListenerRegistration;
import com.google.firebase.firestore.SetOptions;
import com.google.firebase.messaging.FirebaseMessaging;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.text.NumberFormat;
import java.time.OffsetDateTime;
import java.util.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import org.json.*;

public class MainActivity extends Activity {
    private final int BG=DropUi.BG, PANEL=DropUi.PANEL, TEXT=DropUi.TEXT, MUTED=DropUi.MUTED, GREEN=DropUi.JADE, GOLD=DropUi.GOLD;
    private final String[] accountIds={"salamito"}, accountNames={"Salamito"};
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private SharedPreferences prefs;
    private GoldQuote quote;
    private TextView quoteLabel;
    private LinearLayout body,content,accountCards,itemRows,navigation,recentRows,chatRows;
    private ScrollView scroll;
    private TextView status,summary,totalValue,rareValue,onlineValue,onlineLabel,goldValue,goldDetail,walletValue,walletDetail,rateValue,rateDetail,overlayStatus;
    private TextView assetsBrl,assetsDetail,walletBrl,itemsBrl,rateBrl,forecastBrl,historyValue,historyDetail,historySelection;
    private TextView historyShort,historyLong;
    private FarmChart farmChart;
    private String historyPeriod="2h";
    private EditText urlInput,rulesInput,searchInput;
    private JSONObject snapshot;
    private String account="",search="";
    private int page=0,limit=60;
    private boolean resumed=false,loading=false,onlyRare=false;
    private ListenerRegistration cloudListener;
    private ListenerRegistration historyCloudListener;
    private JSONObject cloudHistory;
    private long historyRetryAt=0;
    private long cloudRetryAt=0;
    private final NumberFormat numbers=NumberFormat.getIntegerInstance(new Locale("pt","BR"));
    private final Runnable tick=new Runnable(){public void run(){if(!resumed)return;if(!paired())fetchLocal();else{startCloud();updateFreshness();}handler.postDelayed(this,3000);}};

    @Override public void onCreate(Bundle state){
        super.onCreate(state);prefs=DropApplication.prefs(this);quote=new GoldQuote(prefs);
        if("chat".equals(getIntent().getStringExtra("kind")))ChatAlertService.dismiss(this);
        getWindow().setStatusBarColor(Color.TRANSPARENT);getWindow().setNavigationBarColor(Color.TRANSPARENT);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        body=column();body.setBackgroundColor(BG);body.setFocusableInTouchMode(true);
        body.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30){android.graphics.Insets b=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(b.left,b.top,b.right,b.bottom);}
            else v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(body);buildHeader();
        scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setClipToPadding(false);scroll.setVerticalScrollBarEnabled(false);scroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
        content=column();content.setPadding(dp(20),dp(16),dp(20),dp(26));scroll.addView(content);body.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        navigation=row();navigation.setPadding(dp(10),dp(8),dp(10),dp(8));navigation.setBackground(DropUi.surface(0xff0e1926,0,0xff213144));body.addView(navigation);
        account=getIntent().getStringExtra("account");if(account==null)account="";if(!account.isEmpty())page="chat".equals(getIntent().getStringExtra("kind"))?0:1;
        showPage();body.requestApplyInsets();
    }
    @Override protected void onResume(){super.onResume();DropApplication.updateChatChannel(this);updateOverlayStatus();resumed=true;startCloud();handler.post(tick);}
    @Override protected void onPause(){super.onPause();resumed=false;handler.removeCallbacks(tick);if(cloudListener!=null){cloudListener.remove();cloudListener=null;}if(historyCloudListener!=null){historyCloudListener.remove();historyCloudListener=null;}}
    @Override protected void onDestroy(){super.onDestroy();io.shutdownNow();}
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);if("chat".equals(intent.getStringExtra("kind")))ChatAlertService.dismiss(this);account=intent.getStringExtra("account");if(account==null)account="";page="chat".equals(intent.getStringExtra("kind"))?0:1;showPage();}
    private boolean paired(){return prefs.getBoolean("paired",false)&&DropApplication.configured();}
    private int dp(float n){return Math.round(getResources().getDisplayMetrics().density*n);}
    private LinearLayout column(){LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.VERTICAL);return v;}
    private LinearLayout row(){LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.HORIZONTAL);v.setGravity(Gravity.CENTER_VERTICAL);return v;}
    private LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(w<0?w:dp(w),h<0?h:dp(h));}
    private TextView text(String value,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(color);t.setIncludeFontPadding(false);
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));t.setLineSpacing(dp(3),1);return t;
    }
    private TextView label(String value,int color){TextView t=text(value,10,color,true);t.setLetterSpacing(.15f);return t;}
    private View space(int size){View v=new View(this);v.setLayoutParams(lp(1,size));return v;}
    private void gap(LinearLayout v,int size){v.addView(space(size));}
    private LinearLayout card(){LinearLayout c=column();c.setPadding(dp(17),dp(17),dp(17),dp(17));c.setBackground(DropUi.surface(PANEL,dp(20),DropUi.LINE));return c;}
    private TextView pill(String value,int color,int bg){TextView t=text(value,10,color,true);t.setPadding(dp(9),dp(5),dp(9),dp(5));t.setBackground(DropUi.surface(bg,dp(20),0));return t;}
    private TextView action(String value,boolean primary,Runnable click){
        TextView t=text(value,14,primary?0xff09261f:TEXT,true);t.setGravity(Gravity.CENTER);t.setMinHeight(dp(50));t.setPadding(dp(15),dp(12),dp(15),dp(12));
        DropUi.touch(t,primary?GREEN:0xff192a3b,dp(14),primary?0:DropUi.LINE);t.setOnClickListener(v->click.run());t.setContentDescription(value);return t;
    }
    private void button(LinearLayout parent,String value,Runnable click){TextView b=action(value,false,click);parent.addView(b,new LinearLayout.LayoutParams(0,dp(50),1));}
    private EditText field(String value,String hint){
        EditText e=new EditText(this);e.setText(value);e.setHint(hint);e.setTextColor(TEXT);e.setHintTextColor(0xff647d94);e.setTextSize(15);e.setSingleLine(true);
        e.setPadding(dp(15),dp(14),dp(15),dp(14));e.setBackground(DropUi.surface(0xff0a1420,dp(13),0xff2a4054));e.setSelectAllOnFocus(false);e.setMinHeight(dp(52));return e;
    }
    private void iconButton(LinearLayout parent,String kind,String description,Runnable click){
        FrameLayout box=new FrameLayout(this);DropUi.touch(box,0xff142333,dp(14),DropUi.LINE);DropUi.Icon icon=new DropUi.Icon(this,kind,GREEN);
        FrameLayout.LayoutParams ip=new FrameLayout.LayoutParams(dp(20),dp(20),Gravity.CENTER);box.addView(icon,ip);box.setContentDescription(description);box.setOnClickListener(v->click.run());parent.addView(box,lp(44,44));
    }
    private void buildHeader(){
        LinearLayout header=row();header.setPadding(dp(20),dp(13),dp(20),dp(8));
        FrameLayout mark=new FrameLayout(this);mark.setBackground(DropUi.surface(0xff12332f,dp(13),0xff27574d));DropUi.Icon icon=new DropUi.Icon(this,"gem",GREEN);
        mark.addView(icon,new FrameLayout.LayoutParams(dp(23),dp(23),Gravity.CENTER));header.addView(mark,lp(44,44));
        LinearLayout brand=column();brand.setPadding(dp(12),0,0,0);TextView name=text("AIKA DROPS",19,TEXT,true);name.setLetterSpacing(.07f);brand.addView(name);gap(brand,5);brand.addView(label("HUNTING COMPANION",MUTED));header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
        iconButton(header,"refresh","Atualizar dados",this::refreshData);body.addView(header);
        status=text("Conectando ao seu farm…",11,MUTED,false);status.setPadding(dp(21),dp(2),dp(20),dp(9));body.addView(status);
    }
    private void refreshData(){if(paired()){if(cloudListener!=null)cloudListener.remove();cloudListener=null;if(historyCloudListener!=null)historyCloudListener.remove();historyCloudListener=null;historyRetryAt=0;cloudRetryAt=0;startCloud();}else fetchLocal();}
    private void buildNavigation(){
        navigation.removeAllViews();String[] names={"Visão geral","Drops","Alertas","Conexão"},icons={"home","chest","bell","link"};
        for(int i=0;i<names.length;i++){
            final int dest=i;boolean selected=page==i;LinearLayout tab=column();tab.setGravity(Gravity.CENTER);tab.setPadding(0,dp(5),0,dp(5));DropUi.touch(tab,selected?0xff17332f:Color.TRANSPARENT,dp(15),0);
            tab.addView(new DropUi.Icon(this,icons[i],selected?GREEN:0xff8195aa),lp(22,22));gap(tab,6);TextView caption=text(names[i],11,selected?GREEN:MUTED,selected);caption.setGravity(Gravity.CENTER);tab.addView(caption);
            tab.setContentDescription(names[i]);tab.setSelected(selected);tab.setOnClickListener(v->{if(page!=dest){page=dest;showPage();}});navigation.addView(tab,new LinearLayout.LayoutParams(0,dp(59),1));
        }
    }
    private void showPage(){
        View focused=getCurrentFocus();if(focused!=null){((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(focused.getWindowToken(),0);focused.clearFocus();}
        content.removeAllViews();accountCards=null;recentRows=null;chatRows=null;itemRows=null;summary=null;overlayStatus=null;buildNavigation();
        if(page==0)showOverview();else if(page==1)showFarm();else if(page==2)showAlerts();else showConnection();
        body.requestFocus();scroll.post(()->scroll.scrollTo(0,0));content.setAlpha(.35f);content.animate().alpha(1).setDuration(180).start();updateFreshness();
    }
    private void heading(String eyebrow,String title,String subtitle){content.addView(label(eyebrow,GREEN));gap(content,9);content.addView(text(title,29,TEXT,true));if(!subtitle.isEmpty()){gap(content,8);content.addView(text(subtitle,13,MUTED,false));}gap(content,23);}
    private void section(String title,String link,Runnable click){LinearLayout r=row();r.addView(text(title,18,TEXT,true),new LinearLayout.LayoutParams(0,-2,1));if(link!=null){TextView a=text(link,12,GREEN,true);a.setPadding(dp(10),dp(12),0,dp(12));a.setOnClickListener(v->click.run());r.addView(a);}content.addView(r);gap(content,12);}
    private void showOverview(){
        heading("SEU FARM, EM TEMPO REAL","Cada drop conta.","Quatro personagens. Um só lugar.");
        FrameLayout hero=new FrameLayout(this);GradientDrawable bg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{0xff153b3b,0xff112b37,0xff101e2e});bg.setCornerRadius(dp(23));bg.setStroke(dp(1),0xff2e5955);hero.setBackground(bg);
        DropUi.Relic art=new DropUi.Relic(this);FrameLayout.LayoutParams artP=new FrameLayout.LayoutParams(dp(157),dp(180),Gravity.END|Gravity.CENTER_VERTICAL);artP.rightMargin=dp(3);hero.addView(art,artP);
        LinearLayout values=column();values.setPadding(dp(21),dp(23),dp(128),dp(23));values.addView(label("ESPÓLIO DO FARM",GREEN));gap(values,14);
        totalValue=text("—",43,TEXT,true);totalValue.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD));values.addView(totalValue);gap(values,7);values.addView(text("itens nas mochilas",13,0xffb5cdc9,false));gap(values,20);values.addView(pill("INVENTÁRIO ATUAL",GREEN,0xff1d4844));hero.addView(values,new FrameLayout.LayoutParams(-1,-2));content.addView(hero);gap(content,13);
        LinearLayout assets=card();GradientDrawable assetBg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{0xff26392f,0xff182b30});assetBg.setCornerRadius(dp(20));assetBg.setStroke(dp(1),0xff49614a);assets.setBackground(assetBg);
        assets.addView(label("SEU TOTAL ESTIMADO · EM REAIS",GOLD));gap(assets,13);
        assetsBrl=text("—",27,TEXT,true);assetsBrl.setMaxLines(1);assetsBrl.setAutoSizeTextTypeUniformWithConfiguration(16,27,1,android.util.TypedValue.COMPLEX_UNIT_SP);assets.addView(assetsBrl,lp(-1,40));gap(assets,8);
        assetsDetail=text("Gold disponível + itens cotados das mochilas",12,MUTED,false);assets.addView(assetsDetail);gap(assets,12);
        quoteLabel=pill(quote.label(),GOLD,0xff323c2e);assets.addView(quoteLabel);gap(assets,10);assets.addView(action("Editar cotação",false,this::editarCotacao));content.addView(assets);gap(content,13);
        LinearLayout wallet=card();wallet.setBackground(DropUi.surface(0xff132f2c,dp(20),0xff315c51));wallet.addView(label("GOLD NAS CONTAS",GREEN));gap(wallet,12);
        walletValue=text("—",29,GREEN,true);walletValue.setMaxLines(1);walletValue.setAutoSizeTextTypeUniformWithConfiguration(16,29,1,android.util.TypedValue.COMPLEX_UNIT_SP);wallet.addView(walletValue,lp(-1,42));gap(wallet,5);walletBrl=text("—",16,TEXT,true);wallet.addView(walletBrl);gap(wallet,7);walletDetail=text("Aguardando leitura dos saldos",11,0xffadcdc3,false);wallet.addView(walletDetail);content.addView(wallet);gap(content,13);
        LinearLayout gold=card();gold.setBackground(DropUi.surface(0xff28261e,dp(20),0xff665634));gold.addView(label("VALOR ESTIMADO DOS ITENS",GOLD));gap(gold,12);
        goldValue=text("—",29,GOLD,true);goldValue.setMaxLines(1);goldValue.setAutoSizeTextTypeUniformWithConfiguration(16,29,1,android.util.TypedValue.COMPLEX_UNIT_SP);gold.addView(goldValue,lp(-1,42));gap(gold,5);itemsBrl=text("—",16,TEXT,true);gold.addView(itemsBrl);gap(gold,7);goldDetail=text("Aguardando cotação",11,0xffc2b491,false);gold.addView(goldDetail);content.addView(gold);gap(content,13);
        LinearLayout rate=card();rate.addView(label("LOOT/H · ÚLTIMOS 10 MINUTOS",0xff86b8ff));gap(rate,12);rateValue=text("Medindo…",28,0xff86b8ff,true);rateValue.setMaxLines(1);rateValue.setAutoSizeTextTypeUniformWithConfiguration(15,28,1,android.util.TypedValue.COMPLEX_UNIT_SP);rate.addView(rateValue,lp(-1,42));gap(rate,5);rateBrl=text("—",16,TEXT,true);rate.addView(rateBrl);gap(rate,7);rateDetail=text("Média móvel de até 10 minutos",11,MUTED,false);rate.addView(rateDetail);gap(rate,10);forecastBrl=text("Aguardando ritmo para projetar",12,GREEN,false);rate.addView(forecastBrl);gap(rate,12);rate.addView(action("Ver itens da média",false,()->showLootRate("")));content.addView(rate);gap(content,13);
        buildFarmHistory();
        LinearLayout stats=row();LinearLayout online=card(),rare=card();online.setPadding(dp(16),dp(14),dp(16),dp(14));rare.setPadding(dp(16),dp(14),dp(16),dp(14));
        onlineLabel=label("PERSONAGENS ONLINE",MUTED);online.addView(onlineLabel);gap(online,10);onlineValue=text("— / 4",23,GREEN,true);online.addView(onlineValue);
        rare.addView(label("ITENS MONITORADOS",MUTED));gap(rare,10);rareValue=text("—",23,GOLD,true);rare.addView(rareValue);rare.setOnClickListener(v->{page=1;onlyRare=true;showPage();});
        LinearLayout.LayoutParams half=new LinearLayout.LayoutParams(0,-2,1);half.setMargins(0,0,dp(10),0);stats.addView(online,half);stats.addView(rare,new LinearLayout.LayoutParams(0,-2,1));content.addView(stats);gap(content,26);
        section("Seu esquadrão",null,null);accountCards=column();content.addView(accountCards);gap(content,22);
        section("Histórico de entradas",null,null);recentRows=column();content.addView(recentRows);gap(content,19);
        section("Mensagens recebidas",null,null);chatRows=column();content.addView(chatRows);gap(content,15);
        content.addView(text("Totais da última mochila lida: vender, consumir ou retirar reduz a quantidade. Sem leitura, mostramos o último inventário conhecido. O saldo de gold fica separado da cotação dos itens; os dois não representam lucro do farm. O histórico de entradas fica separado.",11,0xff6d839a,false));renderFarm();
    }
    private void editarCotacao(){
        LinearLayout form=column();form.setPadding(dp(20),dp(12),dp(20),0);
        form.addView(text("Reais por 1 milhão de gold",14,TEXT,true));gap(form,12);
        EditText input=field(quote.rate().toPlainString().replace('.', ','),"Ex.: 2,50");
        input.setContentDescription("Cotação em reais por milhão de gold");
        input.setKeyListener(android.text.method.DigitsKeyListener.getInstance("0123456789.,"));
        input.setRawInputType(android.text.InputType.TYPE_CLASS_NUMBER|android.text.InputType.TYPE_NUMBER_FLAG_DECIMAL);
        input.setSelectAllOnFocus(true);form.addView(input);gap(form,12);
        form.addView(text("Atualiza totais, projeções e gráfico. Fica salva neste celular.",12,MUTED,false));
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Cotação do gold").setView(form)
            .setNegativeButton("Cancelar",null).setPositiveButton("Salvar",null).create();
        dialog.setOnShowListener(ignored->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            try{quote.save(input.getText().toString());renderFarm();dialog.dismiss();toast("Cotação atualizada");}
            catch(IllegalArgumentException error){input.setError(error.getMessage());input.requestFocus();}
        }));
        dialog.show();input.requestFocus();
        dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
    }
    private void buildFarmHistory(){
        LinearLayout panel=card();panel.addView(label("SEU FARM · EM REAIS",GREEN));gap(panel,10);
        panel.addView(text("O que entrou nas mochilas",19,TEXT,true));gap(panel,12);
        LinearLayout periods=row();historyShort=action("2 horas",false,()->{historyPeriod="2h";renderFarmHistory();});periods.addView(historyShort,new LinearLayout.LayoutParams(0,dp(50),1));View separator=new View(this);periods.addView(separator,lp(8,1));historyLong=action("24 horas",false,()->{historyPeriod="24h";renderFarmHistory();});periods.addView(historyLong,new LinearLayout.LayoutParams(0,dp(50),1));panel.addView(periods);gap(panel,15);
        historyValue=text("—",23,GREEN,true);panel.addView(historyValue);gap(panel,6);
        historyDetail=text("Aguardando histórico de farm",11,MUTED,false);panel.addView(historyDetail);gap(panel,12);
        farmChart=new FarmChart(this);panel.addView(farmChart,lp(-1,185));gap(panel,8);
        historySelection=text("Toque em uma barra para ver o intervalo",12,TEXT,false);historySelection.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);panel.addView(historySelection);gap(panel,10);
        panel.addView(text("Barras: itens cotados recebidos. Valores calculados pela cotação que você definiu. Intervalos sem registros podem incluir tempo offline. O último intervalo ainda está em andamento.",11,MUTED,false));
        content.addView(panel);gap(content,13);
    }
    private void renderFarmHistory(){
        if(farmChart==null||historyValue==null)return;
        boolean recent="2h".equals(historyPeriod);historyShort.setSelected(recent);historyLong.setSelected(!recent);
        historyShort.setTextColor(recent?GREEN:MUTED);historyLong.setTextColor(recent?MUTED:GREEN);
        historyShort.setBackground(DropUi.surface(recent?0xff1a4038:0xff192a3b,dp(14),recent?0xff386e58:DropUi.LINE));historyLong.setBackground(DropUi.surface(recent?0xff192a3b:0xff1a4038,dp(14),recent?DropUi.LINE:0xff386e58));
        JSONObject history=FarmHistoryData.newest(snapshot==null?null:snapshot.optJSONObject("farm_history"),paired()?cloudHistory:null),periods=history==null?null:history.optJSONObject("periods");
        JSONObject period=periods==null?null:periods.optJSONObject(historyPeriod);
        JSONArray points=period==null?null:period.optJSONArray("points");
        historyValue.setText(period==null?"—":quote.range(period.optLong("estimated_gold")));
        historyDetail.setText(period==null?"Aguardando histórico de farm":("2h".equals(historyPeriod)?"Últimas 2h · barras de 10 min":"Últimas 24h · barras de 1h")+"\n"+numbers.format(period.optLong("quantity"))+" itens · "+numbers.format(period.optLong("unpriced_quantity"))+" sem cotação · quatro contas");
        historySelection.setText("Toque em uma barra para ver o intervalo");
        farmChart.setPoints(points,index->{
            JSONObject point=points==null?null:points.optJSONObject(index);if(point==null)return;
            java.time.format.DateTimeFormatter clock=java.time.format.DateTimeFormatter.ofPattern("dd/MM HH:mm").withZone(java.time.ZoneId.of("America/Sao_Paulo"));
            historySelection.setText(clock.format(java.time.Instant.ofEpochSecond(point.optLong("start_epoch")))+" → "+clock.format(java.time.Instant.ofEpochSecond(point.optLong("end_epoch")))+(point.optBoolean("partial")?" · em andamento":"")+"\n"+quote.range(point.optLong("estimated_gold"))+" · "+numbers.format(point.optLong("quantity"))+" itens"+(point.optLong("unpriced_quantity")>0?" · "+numbers.format(point.optLong("unpriced_quantity"))+" sem cotação":"")+(point.optLong("quantity")==0?" · sem entradas registradas":""));
        });
    }
    private void renderFarm(){
        if(page==0&&accountCards!=null){
            JSONObject accounts=snapshot==null?null:snapshot.optJSONObject("accounts"),totals=snapshot==null?null:snapshot.optJSONObject("totals");long qty=0,rareQty=0;int online=0;
            for(String id:accountIds){JSONObject t=totals==null?null:totals.optJSONObject(id);if(t!=null)qty+=t.optLong("quantity");if(isOnline(accounts,id))online++;}
            JSONArray items=snapshot==null?null:snapshot.optJSONArray("items");if(items!=null)for(int i=0;i<items.length();i++){JSONObject item=items.optJSONObject(i);if(item!=null&&isRare(item))rareQty+=item.optLong("quantity");}
            totalValue.setText(snapshot==null?"—":numbers.format(qty));rareValue.setText(snapshot==null?"—":numbers.format(rareQty));onlineValue.setText(online+" / "+accountIds.length);accountCards.removeAllViews();
            JSONObject valuation=snapshot==null?null:snapshot.optJSONObject("valuation");
            JSONObject wallet=snapshot==null?null:snapshot.optJSONObject("wallet");
            quoteLabel.setText(quote.label());
            assetsBrl.setText(quote.assets(snapshot));
            walletBrl.setText(GoldQuote.known(wallet,"gold")?quote.range(wallet.optLong("gold")):"Saldo ainda não disponível");
            itemsBrl.setText(GoldQuote.known(valuation,"estimated_gold")?quote.range(valuation.optLong("estimated_gold")):"Cotação ainda não disponível");
            walletValue.setText(wallet==null||wallet.isNull("gold")?"—":numbers.format(wallet.optLong("gold"))+" gold");
            int known=wallet==null?0:wallet.optInt("known_accounts"),expected=wallet==null?4:wallet.optInt("total_accounts",4);
            JSONArray stale=wallet==null?null:wallet.optJSONArray("stale_accounts");int staleCount=stale==null?0:stale.length();
            boolean incomplete=!GoldQuote.known(wallet,"gold")||!GoldQuote.known(valuation,"estimated_gold")||known<expected;
            assetsDetail.setText("Gold + itens cotados · "+(incomplete?"total parcial":staleCount>0?"inclui saldos anteriores":(accountIds.length==1?"1 conta":accountIds.length+" contas"))+"\n"+(valuation!=null&&valuation.optLong("unpriced_quantity")>0?"Itens sem cotação ficam fora da soma":"Cotação de referência informada por você"));
            walletDetail.setText(wallet==null?"Atualize o coletor para receber os saldos":known+" / "+expected+" contas com saldo"+(known<expected?" · leitura parcial":staleCount>0?" · "+staleCount+" com saldo anterior":" · separado do valor dos itens"));
            goldValue.setText(valuation==null?"—":numbers.format(valuation.optLong("estimated_gold"))+" gold");
            goldDetail.setText(valuation==null?"Atualize o coletor para receber as cotações":numbers.format(valuation.optLong("unpriced_quantity"))+" unidades sem cotação · fora da soma");
            JSONObject rate=snapshot==null?null:snapshot.optJSONObject("farm_rate");
            rateBrl.setText(GoldQuote.known(rate,"gold_per_hour")?quote.range(rate.optLong("gold_per_hour"))+" / hora":"Medindo valor por hora…");
            forecastBrl.setText(GoldQuote.known(rate,"gold_per_hour")?"Se mantiver o ritmo, em 8h:\n"+quote.projection(rate.optLong("gold_per_hour"),8)+(rate.optBoolean("partial")?" · parcial":""):"A projeção aparece após 1 minuto de amostra");
            renderFarmHistory();
            rateValue.setText(rate==null||rate.isNull("gold_per_hour")?"Medindo…":numbers.format(rate.optLong("gold_per_hour"))+" gold/h");
            rateDetail.setText(rate==null?"Aguardando estimativa do coletor":rate.isNull("gold_per_hour")?"Aguardando 1 minuto de amostra":"Últimos "+numbers.format(rate.optLong("elapsed_seconds")/60)+" min · "+numbers.format(rate.optLong("quantity"))+" itens · "+numbers.format(rate.optLong("unpriced_quantity"))+" sem cotação"+(rate.optBoolean("partial")?" · contas medindo":""));
            for(int r=0;r<(accountIds.length+1)/2;r++){
                LinearLayout line=row();line.setGravity(Gravity.TOP);
                for(int col=0;col<2;col++){
                    final int i=r*2+col;if(i>=accountIds.length){if(accountIds.length>1)line.addView(new View(this),new LinearLayout.LayoutParams(0,-2,1));continue;}final String id=accountIds[i];JSONObject t=totals==null?null:totals.optJSONObject(id);boolean live=isOnline(accounts,id);LinearLayout tile=card();tile.setPadding(dp(14),dp(14),dp(14),dp(14));
                    LinearLayout top=row();top.addView(new DropUi.Crest(this,i),lp(38,38));View spacer=new View(this);top.addView(spacer,new LinearLayout.LayoutParams(0,1,1));top.addView(pill(live?"● LIVE":"○ OFF",live?GREEN:MUTED,live?0xff153a33:0xff1e2b3a));tile.addView(top);gap(tile,13);
                    tile.addView(text(accountNames[i],15,TEXT,true));gap(tile,7);TextView count=text(snapshot==null?"—":numbers.format(t==null?0:t.optLong("quantity")),25,DropUi.ACCOUNT[i],true);tile.addView(count);gap(tile,4);tile.addView(text((t==null?0:t.optInt("types"))+" tipos de item",11,MUTED,false));
                    JSONObject owner=accounts==null?null:accounts.optJSONObject(id);
                    gap(tile,7);tile.addView(text(owner==null||owner.isNull("gold")?"Saldo: aguardando": "Saldo: "+numbers.format(owner.optLong("gold"))+" gold",12,GREEN,true));
                    gap(tile,5);tile.addView(text(valuation==null?"Cotação pendente":"Itens: "+numbers.format(t==null?0:t.optLong("estimated_gold"))+" gold",12,GOLD,true));
                    JSONObject ownerAssets=new JSONObject();try{ownerAssets.put("wallet",owner).put("valuation",t);}catch(JSONException ignored){}
                    gap(tile,6);tile.addView(text((GoldQuote.known(owner,"gold")&&GoldQuote.known(t,"estimated_gold")?"Total estimado":"Total parcial estimado")+"\n"+quote.assets(ownerAssets),12,TEXT,true));
                    JSONObject ownerRate=rate==null||rate.optJSONObject("per_account")==null?null:rate.optJSONObject("per_account").optJSONObject(id);
                    gap(tile,6);TextView rhythm=text(ownerRate==null||ownerRate.isNull("gold_per_hour")?"Loot/h: medindo…":"Loot/h: "+numbers.format(ownerRate.optLong("gold_per_hour")),12,0xff86b8ff,true);tile.addView(rhythm);
                    rhythm.setOnClickListener(v->showLootRate(id));
                    tile.setContentDescription("Ver drops de "+accountNames[i]);tile.setOnClickListener(v->{account=id;page=1;onlyRare=false;showPage();});
                    LinearLayout.LayoutParams tp=new LinearLayout.LayoutParams(0,-2,1);if(col==0)tp.rightMargin=dp(10);line.addView(tile,tp);
                }
                accountCards.addView(line);gap(accountCards,10);
            }
            recentRows.removeAllViews();JSONArray events=snapshot==null?null:snapshot.optJSONArray("recent");if(events==null||events.length()==0)empty(recentRows,"Seu próximo drop aparece aqui","O painel acompanha as quatro contas automaticamente.");
            else for(int i=0;i<Math.min(5,events.length());i++){JSONObject e=events.optJSONObject(i);if(e!=null)addItemRow(recentRows,e,true);}
            renderChat();
        }
        if(page==1)renderItems();updateFreshness();
    }
    private void showLootRate(String owner){
        JSONObject all=snapshot==null?null:snapshot.optJSONObject("farm_rate");
        JSONObject rate=owner.isEmpty()?all:all==null||all.optJSONObject("per_account")==null?null:all.optJSONObject("per_account").optJSONObject(owner);
        LinearLayout box=column();box.setPadding(dp(20),dp(14),dp(20),dp(16));
        box.addView(text("Quantidade recebida na janela × preço unitário. A média usa até 10 minutos de observação de cada personagem.",12,MUTED,false));gap(box,12);
        JSONArray items=rate==null?null:rate.optJSONArray("items");
        if(items==null||items.length()==0)box.addView(text("Sem entradas novas nesta janela.",14,TEXT,false));
        else for(int i=0;i<items.length();i++){
            JSONObject item=items.optJSONObject(i);if(item==null)continue;
            box.addView(text(item.optString("name"),14,TEXT,true));gap(box,4);
            String units=item.isNull("quantity_per_hour")?"medindo unidades/h":String.format(new Locale("pt","BR"),"%.1f unidades/h",item.optDouble("quantity_per_hour"));
            box.addView(text(numbers.format(item.optLong("quantity"))+" na janela · "+units,12,MUTED,false));
            String value=item.isNull("unit_gold")?"Sem cotação":numbers.format(item.optLong("unit_gold"))+" gold/un · "+(item.isNull("gold_per_hour")?"medindo gold/h":numbers.format(item.optLong("gold_per_hour"))+" gold/h");
            box.addView(text(value,12,0xff86b8ff,false));gap(box,15);
        }
        ScrollView details=new ScrollView(this);details.addView(box);
        new AlertDialog.Builder(this).setTitle("Loot/h · "+(owner.isEmpty()?(accountIds.length==1?accountNames[0]:"todas as contas"):owner)).setView(details).setPositiveButton("Fechar",null).show();
    }
    private boolean isOnline(JSONObject accounts,String id){JSONObject a=accounts==null?null:accounts.optJSONObject(id);return a!=null&&"online".equals(a.optString("status"));}
    private String normalize(String value){return Normalizer.normalize(value,Normalizer.Form.NFD).replaceAll("\\p{M}+","").toLowerCase(Locale.ROOT);}
    private boolean isRare(JSONObject item){
        String name=normalize(item.optString("name"));int id=item.optInt("item_id");
        for(String part:prefs.getString("rules","enterrada").split("[,;\\n]")){String rule=part.trim();if(rule.isEmpty())continue;if(rule.matches("#[0-9]{1,5}")){if(id==Integer.parseInt(rule.substring(1)))return true;}else if(name.contains(normalize(rule)))return true;}return false;
    }
    private void showFarm(){
        heading("INVENTÁRIO ATUAL","Seus drops.","O que está nas mochilas agora.");
        LinearLayout searchBox=row();searchBox.setPadding(dp(14),0,dp(4),0);searchBox.setBackground(DropUi.surface(PANEL,dp(15),DropUi.LINE));searchBox.addView(new DropUi.Icon(this,"search",MUTED),lp(19,19));
        searchInput=field(search,"Buscar no espólio…");searchInput.setBackgroundColor(Color.TRANSPARENT);searchBox.addView(searchInput,new LinearLayout.LayoutParams(0,dp(54),1));content.addView(searchBox);gap(content,16);
        searchInput.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int a,int c,int f){}public void onTextChanged(CharSequence s,int a,int b,int c){search=s.toString();limit=60;renderItems();}public void afterTextChanged(Editable e){}});
        HorizontalScrollView accounts=new HorizontalScrollView(this);accounts.setHorizontalScrollBarEnabled(false);LinearLayout chips=row();
        for(int i=-1;i<accountIds.length;i++){final String id=i<0?"":accountIds[i];String name=i<0?"Todas":accountNames[i];TextView chip=pill(name,account.equals(id)?0xff102c25:MUTED,account.equals(id)?GREEN:PANEL);chip.setTextSize(12);chip.setPadding(dp(14),dp(11),dp(14),dp(11));chip.setOnClickListener(v->{account=id;limit=60;showPage();});LinearLayout.LayoutParams cp=lp(-2,48);cp.rightMargin=dp(7);chips.addView(chip,cp);}accounts.addView(chips);content.addView(accounts);gap(content,18);
        LinearLayout filters=row();TextView all=action("Todos os itens",!onlyRare,()->{onlyRare=false;showPage();}),rare=action("Só monitorados",onlyRare,()->{onlyRare=true;showPage();});all.setTextSize(12);rare.setTextSize(12);LinearLayout.LayoutParams a=new LinearLayout.LayoutParams(0,dp(43),1);a.rightMargin=dp(9);filters.addView(all,a);filters.addView(rare,new LinearLayout.LayoutParams(0,dp(43),1));content.addView(filters);gap(content,21);
        summary=label("CARREGANDO ITENS",MUTED);content.addView(summary);gap(content,12);itemRows=column();content.addView(itemRows);renderItems();
    }
    private void renderItems(){
        if(page!=1||itemRows==null)return;itemRows.removeAllViews();JSONArray items=snapshot==null?null:snapshot.optJSONArray("items");int shown=0,matched=0;long quantity=0,gold=0,unpriced=0;
        if(items!=null)for(int i=0;i<items.length();i++){
            JSONObject r=items.optJSONObject(i);if(r==null||!account.isEmpty()&&!account.equals(r.optString("account"))||!normalize(r.optString("name")).contains(normalize(search))||onlyRare&&!isRare(r))continue;
            matched++;quantity+=r.optLong("quantity");if(r.isNull("unit_gold"))unpriced+=r.optLong("quantity");else gold+=r.optLong("estimated_gold");if(shown++<limit)addItemRow(itemRows,r,false);
        }
        summary.setText(numbers.format(matched)+" REGISTROS  ·  "+numbers.format(quantity)+" ITENS"+(snapshot!=null&&snapshot.has("valuation")?"\n"+numbers.format(gold)+" GOLD ESTIMADOS · "+numbers.format(unpriced)+" SEM COTAÇÃO":""));
        if(matched==0)empty(itemRows,snapshot==null?"Conectando ao seu espólio":onlyRare?"À espera do próximo raro":"Nenhum item por aqui",snapshot==null?"Os drops aparecerão assim que o coletor responder.":"Tente outra busca ou selecione outra conta.");
        if(matched>limit){gap(itemRows,12);itemRows.addView(action("Mostrar mais itens",false,()->{limit+=60;renderItems();}));}
    }
    private void addItemRow(LinearLayout target,JSONObject item,boolean recent){
        boolean rare=isRare(item);String name=item.optString("name"),owner=item.optString("account");int tint=rare?GOLD:GREEN;
        LinearLayout line=row();line.setGravity(Gravity.CENTER_VERTICAL);line.setPadding(dp(13),dp(14),dp(13),dp(14));line.setBackground(DropUi.surface(rare?0xff29271e:PANEL,dp(16),rare?0xff615137:DropUi.LINE));
        String n=normalize(name),kind=n.contains("espada")||n.contains("arma")?"sword":n.contains("armadura")||n.contains("escudo")?"shield":rare?"spark":"gem";
        ItemIconView itemIcon=new ItemIconView(this,item.optInt("item_id"),name,kind,tint);
        itemIcon.setBackground(DropUi.surface(rare?0xff423824:0xff183039,dp(13),rare?0xff6a5632:0xff254751));line.addView(itemIcon,lp(45,45));
        LinearLayout info=column();info.setPadding(dp(12),0,dp(7),0);TextView itemName=text(name,14,rare?0xfff0d5a3:TEXT,true);itemName.setMaxLines(2);info.addView(itemName);gap(info,6);
        info.addView(text(displayAccount(owner)+(recent?"  ·  "+eventTime(item.optString("at")):"  ·  #"+item.optInt("item_id")),11,MUTED,false));if(rare){gap(info,6);info.addView(label("ITEM MONITORADO",GOLD));}
        if(!recent){gap(info,6);info.addView(text(item.isNull("unit_gold")?"Sem cotação":numbers.format(item.optLong("unit_gold"))+" gold/un. · "+numbers.format(item.optLong("estimated_gold"))+" gold",11,GOLD,false));}
        line.addView(info,new LinearLayout.LayoutParams(0,-2,1));TextView qty=text((recent?"+":"×")+numbers.format(item.optLong("quantity")),17,tint,true);line.addView(qty);
        LinearLayout.LayoutParams params=lp(-1,-2);params.bottomMargin=dp(9);target.addView(line,params);
    }
    private void renderChat(){
        if(chatRows==null)return;chatRows.removeAllViews();JSONObject chat=snapshot==null?null:snapshot.optJSONObject("chat");JSONArray events=chat==null?null:chat.optJSONArray("recent");
        if(events==null||events.length()==0){LinearLayout c=card();c.addView(text("Seu radar de conversas",16,TEXT,true));gap(c,8);c.addView(text(paired()?"Mensagens novas do chat próximo e sussurros aparecem aqui. Escolha os canais na aba Alertas.":"Vincule o celular à nuvem para receber as mensagens do jogo.",12,MUTED,false));chatRows.addView(c);return;}
        for(int i=0;i<Math.min(6,events.length());i++){
            JSONObject e=events.optJSONObject(i);if(e==null)continue;boolean whisper="whisper".equals(e.optString("channel"));LinearLayout c=card();
            c.addView(label((whisper?"SUSSURRO":"CHAT PRÓXIMO")+" · "+displayAccount(e.optString("account")),whisper?0xffc4a2ff:GREEN));gap(c,10);c.addView(text(e.optString("sender"),16,TEXT,true));gap(c,7);c.addView(text(e.optString("text"),14,TEXT,false));gap(c,9);c.addView(text(eventTime(e.optString("at")),11,MUTED,false));LinearLayout.LayoutParams cp=lp(-1,-2);cp.bottomMargin=dp(9);chatRows.addView(c,cp);
            if(paired()){gap(c,10);c.addView(action("Responder",false,()->startActivity(ReplyActivity.intent(this,e))));}
        }
    }
    private Switch chatSwitch(String label,String key){Switch s=new Switch(this);s.setText(label);s.setTextSize(14);s.setTextColor(TEXT);s.setMinHeight(dp(49));s.setChecked(prefs.getBoolean(key,true));s.setThumbTintList(new ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{GREEN,0xff8c9eaf}));s.setTrackTintList(ColorStateList.valueOf(0xff31554d));return s;}
    private void updateOverlayStatus(){if(overlayStatus!=null)overlayStatus.setText(ChatOverlay.permitted(this)?"Permissão ativa: o aviso fica sobre os outros apps até Abrir ou Parar.":"Autorize aparecer sobre outros apps para manter o aviso fixo na tela. Sem isso, ele fica na barra de notificações.");}
    private void requestOverlay(){try{startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION,android.net.Uri.parse("package:"+getPackageName())));}catch(RuntimeException e){toast("Abra Configurações → Apps → Aika Drops → Aparecer sobre outros apps.");}}
    private String eventTime(String value){try{return OffsetDateTime.parse(value).atZoneSameInstant(java.time.ZoneId.of("America/Sao_Paulo")).toLocalTime().withNano(0).toString();}catch(Exception e){return "agora";}}
    private void empty(LinearLayout parent,String title,String description){LinearLayout c=card();c.setGravity(Gravity.CENTER);c.setPadding(dp(20),dp(31),dp(20),dp(31));c.addView(new DropUi.Icon(this,"chest",0xff58758c),lp(34,34));gap(c,16);TextView t=text(title,17,TEXT,true);t.setGravity(Gravity.CENTER);c.addView(t);gap(c,8);TextView d=text(description,12,MUTED,false);d.setGravity(Gravity.CENTER);c.addView(d);parent.addView(c);}
    private String displayAccount(String id){for(int i=0;i<accountIds.length;i++)if(accountIds[i].equals(id))return accountNames[i];return id;}
    private void showAlerts(){
        heading("SEU RADAR DE RAROS","Não deixe passar.","O item certo. O aviso na hora que importa.");
        LinearLayout enabledCard=card(),enabledRow=row();LinearLayout ecopy=column();ecopy.addView(text("Alertas de drops",17,TEXT,true));gap(ecopy,6);ecopy.addView(text("Receba mesmo com a tela apagada",11,MUTED,false));enabledRow.addView(ecopy,new LinearLayout.LayoutParams(0,-2,1));
        Switch enabled=new Switch(this);enabled.setContentDescription("Ativar alertas de drops raros");enabled.setChecked(prefs.getBoolean("alerts_enabled",true));enabled.setThumbTintList(new ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{GREEN,0xff8c9eaf}));enabled.setTrackTintList(ColorStateList.valueOf(0xff31554d));enabledRow.addView(enabled);enabledCard.addView(enabledRow);content.addView(enabledCard);gap(content,19);
        LinearLayout rulesCard=card();rulesCard.addView(label("O QUE VALE O ALERTA",GOLD));gap(rulesCard,11);rulesCard.addView(text("Sua lista de raros",20,TEXT,true));gap(rulesCard,8);rulesCard.addView(text("Separe os nomes por vírgula. Se preferir, use # seguido do ID do item.",12,MUTED,false));gap(rulesCard,15);
        rulesInput=field(prefs.getString("rules","enterrada"),"enterrada, nome do item, #1234");rulesInput.setSingleLine(false);rulesInput.setMinLines(3);rulesInput.setGravity(Gravity.TOP);rulesCard.addView(rulesInput);gap(rulesCard,10);rulesCard.addView(text("Qualquer item que contenha o nome cadastrado entra no radar.",11,MUTED,false));content.addView(rulesCard);gap(content,24);
        section("Personagens monitorados",null,null);ArrayList<CheckBox> boxes=new ArrayList<>();Set<String> selected=prefs.getStringSet("alert_accounts",new HashSet<>(Arrays.asList(accountIds)));LinearLayout grid=column();
        for(int row=0;row<(accountIds.length+1)/2;row++){LinearLayout line=row();for(int col=0;col<2;col++){int i=row*2+col;if(i>=accountIds.length)continue;CheckBox b=new CheckBox(this);b.setText(accountNames[i]);b.setTextColor(TEXT);b.setTextSize(13);b.setChecked(selected.contains(accountIds[i]));b.setButtonTintList(new ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{GREEN,0xff5b7187}));b.setPadding(dp(8),dp(10),dp(6),dp(10));b.setBackground(DropUi.surface(PANEL,dp(13),DropUi.LINE));boxes.add(b);LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(0,dp(53),1);if(col==0)cp.rightMargin=dp(9);line.addView(b,cp);}grid.addView(line);gap(grid,9);}content.addView(grid);gap(content,16);
        LinearLayout chatCard=card();chatCard.addView(label("MENSAGENS DO JOGO",0xffc4a2ff));gap(chatCard,10);chatCard.addView(text("Alguém falou com você?",20,TEXT,true));gap(chatCard,9);chatCard.addView(text("Receba as mensagens e toque em Responder para escrever pela conta que recebeu. Sussurros continuam privados; chat próximo é público.",12,MUTED,false));gap(chatCard,12);
        Switch localChat=chatSwitch("Chat próximo · branco","chat_local"),whisperChat=chatSwitch("Sussurros recebidos","chat_whisper"),ringChat=chatSwitch("Tocar e vibrar por 10 segundos","chat_ring");chatCard.addView(localChat);chatCard.addView(whisperChat);chatCard.addView(ringChat);gap(chatCard,10);chatCard.addView(text("Usa o volume de ALARME para tocar mesmo no silencioso. Não aumenta o volume sozinho. Para Não Perturbe, autorize o acesso abaixo; modos que bloqueiam alarmes ainda podem impedir o som.",12,MUTED,false));gap(chatCard,10);
        Switch floating=chatSwitch("Aviso fixo sobre outros apps","chat_overlay");chatCard.addView(floating);floating.setOnCheckedChangeListener((button,checked)->{prefs.edit().putBoolean("chat_overlay",checked).apply();if(!checked)ChatAlertService.dismiss(this);else if(!ChatOverlay.permitted(this))requestOverlay();});
        overlayStatus=text("",12,MUTED,false);chatCard.addView(overlayStatus);updateOverlayStatus();gap(chatCard,10);chatCard.addView(action("Permitir aviso sobre outros apps",false,this::requestOverlay));gap(chatCard,9);
        chatCard.addView(action("Permitir no Não Perturbe",false,()->{try{startActivity(new Intent(android.provider.Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS));}catch(Exception e){toast("Abra o acesso a Não Perturbe nas configurações do Android.");}}));gap(chatCard,9);
        chatCard.addView(action("Testar aviso fixo",false,()->{requestNotificationPermission();DropApplication.updateChatChannel(this);if(!ChatAlertService.launch(this,new Intent().putExtra("title","Aika · teste de mensagem").putExtra("body","Som por 10 segundos. O aviso fica até você tocar em Abrir ou Parar.")))toast("Permita as notificações do app e do canal Mensagens do Aika.");}));gap(chatCard,12);chatCard.addView(label("CONTAS DOS AVISOS DE CHAT",MUTED));gap(chatCard,8);
        ArrayList<CheckBox> chatBoxes=new ArrayList<>();Set<String> chatSelected=prefs.getStringSet("chat_accounts",new HashSet<>(Arrays.asList(accountIds)));
        for(int i=0;i<accountIds.length;i++){CheckBox b=new CheckBox(this);b.setText(accountNames[i]);b.setTextColor(TEXT);b.setTextSize(13);b.setMinHeight(dp(44));b.setChecked(chatSelected.contains(accountIds[i]));b.setButtonTintList(new ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{GREEN,0xff5b7187}));chatBoxes.add(b);chatCard.addView(b);}
        gap(chatCard,10);chatCard.addView(text("O chat branco indica uma conversa na área; não detecta alguém que se aproxima em silêncio. O texto dos canais escolhidos passa pelo Firebase para chegar a este celular.",11,MUTED,false));content.addView(chatCard);gap(content,18);
        content.addView(action("Salvar meus alertas",true,()->{
            Set<String> ids=new HashSet<>();for(int i=0;i<boxes.size();i++)if(boxes.get(i).isChecked())ids.add(accountIds[i]);
            Set<String> chatIds=new HashSet<>();for(int i=0;i<chatBoxes.size();i++)if(chatBoxes.get(i).isChecked())chatIds.add(accountIds[i]);
            prefs.edit().putBoolean("chat_ring",ringChat.isChecked()).putBoolean("chat_enabled",true).putBoolean("chat_local",localChat.isChecked()).putBoolean("chat_whisper",whisperChat.isChecked()).putStringSet("chat_accounts",chatIds).putBoolean("alerts_enabled",enabled.isChecked()).putString("rules",rulesInput.getText().toString()).putStringSet("alert_accounts",ids).apply();
            try{JSONObject settings=preferences();if(paired()&&FirebaseAuth.getInstance().getCurrentUser()!=null){FirebaseFirestore.getInstance().document(settingsPath()).set(toMap(settings),SetOptions.merge()).addOnSuccessListener(v->toast("Alertas salvos no celular e na nuvem.")).addOnFailureListener(e->toast("Salvo no celular; aguardando conexão com o Firebase."));}else toast("Alertas salvos. Vincule seu celular na aba Conexão.");}catch(Exception e){toast(e.getMessage());}
        }));gap(content,10);content.addView(action("Enviar aviso de teste",false,this::testNotification));gap(content,18);
        content.addView(text(paired()?"Seu radar está vinculado. Mantenha o coletor e a internet do PC ligados para receber os avisos.":"Vincule este celular na aba Conexão para ativar os avisos pela internet.",12,MUTED,false));
    }
    private void showConnection(){
        heading("SEMPRE PERTO DO FARM","Seu ponto de conexão.","No Wi-Fi ou longe do PC. Seu esquadrão com você.");
        LinearLayout state=card();LinearLayout line=row();line.addView(new DropUi.Icon(this,paired()?"shield":"link",GREEN),lp(30,30));LinearLayout copy=column();copy.setPadding(dp(13),0,0,0);copy.addView(text(paired()?"Celular vinculado":"Vamos conectar seu celular",17,TEXT,true));gap(copy,6);copy.addView(text(paired()?"Nuvem ativa · pode usar 4G ou 5G":"Use o Wi-Fi do PC ou o Tailscale",12,MUTED,false));line.addView(copy,new LinearLayout.LayoutParams(0,-2,1));state.addView(line);content.addView(state);gap(content,20);
        LinearLayout local=card();local.addView(label("SEU COLETOR",MUTED));gap(local,10);local.addView(text("Endereço do PC",19,TEXT,true));gap(local,12);urlInput=field(prefs.getString("server_url","http://100.82.233.47:7891"),"http://IP-DO-PC:7891");urlInput.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);local.addView(urlInput);gap(local,13);
        local.addView(action(paired()?"Usar painel pela rede local":"Conectar painel local",false,()->{try{String url=validUrl(urlInput.getText().toString());prefs.edit().putString("server_url",url).putBoolean("paired",false).apply();if(cloudListener!=null){cloudListener.remove();cloudListener=null;}page=0;showPage();fetchLocal();}catch(Exception e){toast(e.getMessage());}}));content.addView(local);gap(content,17);
        LinearLayout cloud=card();cloud.addView(label("VÍNCULO COM A NUVEM",GOLD));gap(cloud,10);cloud.addView(text(paired()?"Vincular novamente":"Leve seu farm com você",21,TEXT,true));gap(cloud,8);cloud.addView(text("No PC, abra a página /mobile do coletor e use o código de 8 dígitos. Depois do vínculo, o Tailscale pode ficar desligado.",12,MUTED,false));gap(cloud,16);
        EditText code=field("","Código de 8 dígitos");code.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);code.setLetterSpacing(.18f);code.setTextSize(22);code.setGravity(Gravity.CENTER);cloud.addView(code);gap(cloud,13);
        cloud.addView(action("Vincular celular",true,()->{try{String url=validUrl(urlInput.getText().toString());prefs.edit().putString("server_url",url).apply();pair(url,code.getText().toString().trim());}catch(Exception e){toast(e.getMessage());}}));content.addView(cloud);gap(content,22);TextView version=text("AIKA DROPS  /  COMPANION 1.9",10,0xff627a91,true);version.setGravity(Gravity.CENTER);version.setLetterSpacing(.12f);content.addView(version);
    }
    private String validUrl(String raw)throws Exception{
        String clean=raw.trim().replaceAll("/+$","");URI u=new URI(clean);String h=u.getHost();if(h==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||!u.getPath().isEmpty())throw new Exception("Use apenas o endereço do coletor, sem caminho ou senha.");
        if(!"https".equals(u.getScheme())&&!("http".equals(u.getScheme())&&privateHost(h)))throw new Exception("Use HTTPS na internet ou HTTP apenas na rede privada do PC.");return clean;
    }
    private boolean privateHost(String host){
        if(host.equals("localhost")||host.equals("127.0.0.1"))return true;
        try{String[] s=host.split("\\.");if(s.length!=4)return false;for(String part:s){int x=Integer.parseInt(part);if(x<0||x>255)return false;}int a=Integer.parseInt(s[0]),b=Integer.parseInt(s[1]);return a==10||a==192&&b==168||a==172&&b>=16&&b<=31||a==100&&b>=64&&b<=127;}catch(Exception e){return false;}
    }
    private void fetchLocal(){
        if(loading||!resumed)return;loading=true;
        io.execute(()->{try{JSONObject state=request(prefs.getString("server_url","http://100.82.233.47:7891")+"/api/drops",null);handler.post(()->{snapshot=state;loading=false;renderFarm();updateFreshness();});}catch(Exception e){handler.post(()->{loading=false;status.setText("Sem conexão local · confira o IP e a rede do PC");status.setTextColor(0xffffb69d);});}});
    }
    private JSONObject request(String url,JSONObject body)throws Exception{
        HttpURLConnection c=(HttpURLConnection)new URL(url).openConnection();c.setConnectTimeout(10000);c.setReadTimeout(20000);c.setRequestProperty("Accept","application/json");
        try{if(body!=null){c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");try(OutputStream out=c.getOutputStream()){out.write(body.toString().getBytes(StandardCharsets.UTF_8));}}
            int code=c.getResponseCode();InputStream stream=code<400?c.getInputStream():c.getErrorStream();if(stream==null)throw new Exception("Servidor indisponível ("+code+")");ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] buffer=new byte[8192];try(InputStream in=stream){int r;while((r=in.read(buffer))!=-1){bytes.write(buffer,0,r);if(bytes.size()>2000000)throw new Exception("Resposta do servidor muito grande");}}
            JSONObject value=new JSONObject(bytes.toString("UTF-8"));if(code>=400)throw new Exception(value.optString("detail","Falha no servidor ("+code+")"));return value;
        }finally{c.disconnect();}
    }
    private void pair(String url,String code){
        if(!code.matches("[0-9]{8}")){toast("Digite o código de 8 dígitos mostrado no PC.");return;}requestNotificationPermission();status.setText("Vinculando este celular…");
        io.execute(()->{try{JSONObject body=new JSONObject().put("code",code);JSONObject config=request(url+"/api/mobile/bootstrap",body);
            handler.post(()->{try{DropApplication.initialize(this,config.getJSONObject("firebase"));FirebaseAuth.getInstance().signInAnonymously().addOnSuccessListener(auth->{auth.getUser().getIdToken(true).addOnSuccessListener(id->{FirebaseMessaging.getInstance().getToken().addOnSuccessListener(token->{
                DropApplication.syncToken(this,token);io.execute(()->{try{JSONObject register=new JSONObject().put("code",code).put("id_token",id.getToken()).put("fcm_token",token).put("preferences",preferences());request(url+"/api/mobile/register",register);prefs.edit().putBoolean("paired",true).apply();handler.post(()->{try{FirebaseFirestore.getInstance().document(settingsPath()).set(toMap(preferences()),SetOptions.merge());}catch(Exception ignored){}startCloud();if(page==3)showPage();toast(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED?"Celular vinculado. Permita as notificações do Android para receber os avisos.":"Celular vinculado. Alertas online ativados.");});}catch(Exception e){handler.post(()->toast(e.getMessage()));}});
            }).addOnFailureListener(e->toast("Não foi possível obter o token de notificações: "+e.getMessage()));}).addOnFailureListener(e->toast("Falha ao validar o celular: "+e.getMessage()));}).addOnFailureListener(e->toast("Ative o login anônimo no Firebase: "+e.getMessage()));}catch(Exception e){toast(e.getMessage());}});
        }catch(Exception e){handler.post(()->toast(e.getMessage()));}});
    }
    private void startCloud(){
        if(!paired()||!resumed)return;if(FirebaseAuth.getInstance().getCurrentUser()==null){prefs.edit().putBoolean("paired",false).apply();return;}
        String uid=FirebaseAuth.getInstance().getCurrentUser().getUid();
        if(historyCloudListener==null&&System.currentTimeMillis()>=historyRetryAt){
            historyCloudListener=FirebaseFirestore.getInstance().document("drop_devices/"+uid+"/state/farm_history").addSnapshotListener((doc,error)->{
                if(error!=null){if(historyCloudListener!=null)historyCloudListener.remove();historyCloudListener=null;historyRetryAt=System.currentTimeMillis()+30000;return;}
                if(doc==null||!doc.exists())return;
                try{String raw=doc.getString("history_json");if(raw!=null){cloudHistory=new JSONObject(raw);if(page==0)renderFarmHistory();}}catch(Exception ignored){}
            });
        }
        if(cloudListener!=null||System.currentTimeMillis()<cloudRetryAt)return;
        cloudListener=FirebaseFirestore.getInstance().document("drop_devices/"+uid+"/state/current").addSnapshotListener((doc,error)->{
            if(error!=null){status.setText("Nuvem sem conexão · confira as regras do Firebase");status.setTextColor(0xffffb69d);if(cloudListener!=null)cloudListener.remove();cloudListener=null;cloudRetryAt=System.currentTimeMillis()+15000;return;}
            if(doc==null||!doc.exists()){status.setText("Vinculado · aguardando a primeira sincronização do PC");return;}
            try{String raw=doc.getString("snapshot_json");if(raw!=null){snapshot=new JSONObject(raw);renderFarm();updateFreshness();}}catch(Exception e){status.setText("Dados da nuvem inválidos; aguardando nova leitura");}
        });
        FirebaseMessaging.getInstance().getToken().addOnSuccessListener(t->DropApplication.syncToken(this,t));
    }
    private String settingsPath(){return "drop_devices/"+FirebaseAuth.getInstance().getCurrentUser().getUid()+"/settings/main";}
    private JSONObject preferences()throws Exception{
        JSONArray keywords=new JSONArray(),ids=new JSONArray(),accounts=new JSONArray();
        for(String part:prefs.getString("rules","enterrada").split("[,;\\n]")){String s=part.trim();if(s.isEmpty())continue;if(s.matches("#[0-9]{1,5}"))ids.put(Integer.parseInt(s.substring(1)));else keywords.put(s);}
        for(String a:prefs.getStringSet("alert_accounts",new HashSet<>(Arrays.asList(accountIds))))accounts.put(a);
        JSONArray chatAccounts=new JSONArray();for(String a:prefs.getStringSet("chat_accounts",new HashSet<>(Arrays.asList(accountIds))))chatAccounts.put(a);
        return new JSONObject().put("chat_app_version",3).put("chat_ring",prefs.getBoolean("chat_ring",true)).put("chat_enabled",prefs.getBoolean("chat_enabled",true)).put("chat_local",prefs.getBoolean("chat_local",true)).put("chat_whisper",prefs.getBoolean("chat_whisper",true)).put("chat_accounts",chatAccounts).put("enabled",prefs.getBoolean("alerts_enabled",true)).put("keywords",keywords).put("item_ids",ids).put("accounts",accounts).put("fcm_token",prefs.getString("fcm_token",""));
    }
    private Map<String,Object> toMap(JSONObject j)throws Exception{
        Map<String,Object> result=new HashMap<>();Iterator<String> keys=j.keys();while(keys.hasNext()){String k=keys.next();Object v=j.get(k);if(v instanceof JSONArray){ArrayList<Object> list=new ArrayList<>();JSONArray a=(JSONArray)v;for(int i=0;i<a.length();i++)list.add(a.get(i));v=list;}result.put(k,v);}return result;
    }
    private void updateFreshness(){
        if(snapshot==null)return;boolean stale=false;String time=snapshot.optString("server_time");try{stale=System.currentTimeMillis()-OffsetDateTime.parse(time).toInstant().toEpochMilli()>60000;}catch(Exception e){stale=true;}
        status.setText(stale?"Última leitura antiga · confira o coletor no PC":paired()?"● Online pela internet · atualização em até 15 s":"● Online na rede do PC · "+(accountIds.length==1?"1 conta":accountIds.length+" contas"));status.setTextColor(stale?0xffffb69d:GREEN);
    }
    private void requestNotificationPermission(){if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},100);}
    private void testNotification(){
        requestNotificationPermission();if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){toast("Permita as notificações e toque novamente em Testar aviso.");return;}
        Notification.Builder b=Build.VERSION.SDK_INT>=26?new Notification.Builder(this,"rare_drops"):new Notification.Builder(this).setPriority(Notification.PRIORITY_HIGH);
        getSystemService(NotificationManager.class).notify("test",1,b.setSmallIcon(R.drawable.ic_drop).setContentTitle("Aika Drops · teste").setContentText("As notificações deste celular estão liberadas.").setAutoCancel(true).build());
    }
    private void toast(String s){Toast.makeText(this,s==null?"Não foi possível concluir a operação.":s,Toast.LENGTH_LONG).show();}
}
