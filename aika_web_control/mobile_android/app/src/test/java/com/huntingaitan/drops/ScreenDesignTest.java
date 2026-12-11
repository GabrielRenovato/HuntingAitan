package com.huntingaitan.drops;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.time.Duration;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.annotation.LooperMode;

/** Renderiza as Views Android reais. Os dados são isolados e nunca chegam ao coletor. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,qualifiers="w393dp-h852dp-xhdpi",shadows=DecodedRegionShadow.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class ScreenDesignTest {
    private MainActivity activity;
    @Test public void imagensOriginaisNaMochilaEHistorico()throws Exception{
        try(ActivityController<MainActivity> controller=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            activity=controller.get();JSONArray items=new JSONArray();
            int[] ids={4543,4563,4944,4642,4643,29963};
            String[] names={"Hira -Rango C-","Kaiji -Rango C-","Timo Scroll","Agiotita","Lingote de agiotita","Brazalete del Cazador de Demonios"};
            for(int i=0;i<ids.length;i++)items.put(new JSONObject().put("account","salamito").put("item_id",ids[i]).put("name",names[i]).put("quantity",i+1));
            set("snapshot",new JSONObject().put("items",items).put("recent",items).put("totals",new JSONObject()).put("accounts",new JSONObject()));
            click("Drops");ItemIcons.get(activity).idle().get(15,java.util.concurrent.TimeUnit.SECONDS);
            shadowOf(Looper.getMainLooper()).idle();capture("drops-icons");
            ItemIconView icon=(ItemIconView)findType(root(),ItemIconView.class);
            assertNotNull(icon);assertNotNull(icon.image.getDrawable());
        }
    }
    @Test public void saldoSeparadoDaCotacaoELeituraParcial()throws Exception{
        try(ActivityController<MainActivity> controller=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            activity=controller.get();
            JSONObject wallet=new JSONObject().put("gold",4294967419L).put("known_accounts",4).put("total_accounts",4).put("stale_accounts",new JSONArray());
            JSONObject state=new JSONObject().put("wallet",wallet).put("valuation",new JSONObject().put("estimated_gold",154375).put("unpriced_quantity",0)).put("accounts",new JSONObject()).put("totals",new JSONObject()).put("items",new JSONArray()).put("recent",new JSONArray()).put("server_time",java.time.OffsetDateTime.now().toString());
            state.put("farm_rate",new JSONObject().put("gold_per_hour",123500).put("elapsed_seconds",600).put("quantity",12).put("window_seconds",600).put("unpriced_quantity",2));
            set("snapshot",state);call("renderFarm");
            assertEquals("4.294.967.419 gold",((TextView)get("walletValue")).getText().toString());
            assertEquals("154.375 gold",((TextView)get("goldValue")).getText().toString());
            assertEquals("123.500 gold/h",((TextView)get("rateValue")).getText().toString());
            assertNotNull(findText(root(),"GOLD NAS CONTAS"));assertNotNull(findText(root(),"VALOR ESTIMADO DOS ITENS"));capture("wallet-gold");
            wallet.put("gold",200).put("known_accounts",3);call("renderFarm");
            assertEquals("200 gold",((TextView)get("walletValue")).getText().toString());
            assertTrue(((TextView)get("walletDetail")).getText().toString().contains("leitura parcial"));
            assertEquals("154.375 gold",((TextView)get("goldValue")).getText().toString());
            wallet.put("known_accounts",4).put("stale_accounts",new JSONArray().put("salamito"));call("renderFarm");
            assertTrue(((TextView)get("walletDetail")).getText().toString().contains("saldo anterior"));
            wallet.put("gold",JSONObject.NULL);call("renderFarm");assertEquals("—",((TextView)get("walletValue")).getText().toString());
            state.getJSONObject("farm_rate").put("gold_per_hour",JSONObject.NULL);call("renderFarm");assertEquals("Medindo…",((TextView)get("rateValue")).getText().toString());
        }
    }
    @Test public void mochilaAtualECotacaoDiminuemAposVenda()throws Exception{
        try(ActivityController<MainActivity> controller=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            activity=controller.get();
            JSONObject totals=new JSONObject().put("salamito",new JSONObject().put("quantity",7).put("types",2).put("estimated_gold",154375));
            JSONArray items=new JSONArray().put(new JSONObject().put("account","salamito").put("item_id",4543).put("name","Hira -Rango C-").put("quantity",5).put("unit_gold",30875).put("estimated_gold",154375))
                .put(new JSONObject().put("account","salamito").put("item_id",999).put("name","Item sem preço").put("quantity",2).put("unit_gold",JSONObject.NULL).put("estimated_gold",JSONObject.NULL));
            JSONObject valuation=new JSONObject().put("estimated_gold",154375).put("unpriced_quantity",2);
            JSONObject state=new JSONObject().put("inventory_mode","current").put("totals",totals).put("items",items).put("valuation",valuation).put("accounts",new JSONObject()).put("recent",new JSONArray());
            set("snapshot",state);call("renderFarm");
            assertEquals("7",((TextView)get("totalValue")).getText().toString());
            assertEquals("154.375 gold",((TextView)get("goldValue")).getText().toString());capture("inventory-gold");
            click("Drops");assertNotNull(findText(root(),"30.875 gold/un. · 154.375 gold"));assertNotNull(findText(root(),"Sem cotação"));
            items.remove(0);totals.getJSONObject("salamito").put("quantity",2).put("types",1).put("estimated_gold",0);valuation.put("estimated_gold",0);call("renderFarm");
            assertNull(findText(root(),"Hira -Rango C-"));assertTrue(((TextView)get("summary")).getText().toString().contains("0 GOLD ESTIMADOS"));
            click("Visão geral");assertEquals("2",((TextView)get("totalValue")).getText().toString());assertEquals("0 gold",((TextView)get("goldValue")).getText().toString());
        }
    }
    @Test public void telasBuscaFiltroERarosPreservamDados()throws Exception{
        try(ActivityController<MainActivity> controller=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            activity=controller.get();
            JSONObject state=new JSONObject();JSONObject totals=new JSONObject(),accounts=new JSONObject();JSONArray items=new JSONArray(),recent=new JSONArray();
            String[] ids={"salamito","swethc","salamito","alfeim"};int[] counts={1248,986,1542,763};
            for(int i=0;i<4;i++){totals.put(ids[i],new JSONObject().put("quantity",counts[i]).put("types",18+i));accounts.put(ids[i],new JSONObject().put("status","online"));}
            String[] names={"Arma Enterrada","Cerimita","Kaiji C","Mithril","Poeira de Hira"};
            for(int i=0;i<names.length;i++){JSONObject item=new JSONObject().put("name",names[i]).put("item_id",100+i).put("account",ids[i%4]).put("quantity",i==0?1:46+i*17).put("at","2026-12-05T18:24:00Z");items.put(item);recent.put(item);}
            state.put("totals",totals).put("accounts",accounts).put("items",items).put("recent",recent).put("server_time",java.time.OffsetDateTime.now().toString());set("snapshot",state);call("renderFarm");
            assertNotNull(findText(root(),"Seu esquadrão"));capture("overview");
            click("Drops");assertNotNull(findText(root(),"Seus drops."));capture("drops");
            EditText search=(EditText)findType(root(),EditText.class);search.setText("nenhum-item-teste");assertNotNull(findText(root(),"Nenhum item por aqui"));search.setText("");
            findText(root(),"Salamito").performClick();assertEquals("salamito",get("account"));
            findText(root(),"Só monitorados").performClick();assertNotNull(findText(root(),"Arma Enterrada"));assertNull(findText(root(),"Cerimita"));
            click("Alertas");assertNotNull(findText(root(),"Sussurros recebidos"));assertNotNull(findText(root(),"Tocar e vibrar por 10 segundos"));assertEquals("enterrada",((EditText)findType(root(),EditText.class)).getText().toString());capture("alerts");
            click("Conexão");assertNotNull(findText(root(),"Vincular celular"));capture("connection");
            click("Visão geral");assertNotNull(findText(root(),"Cada drop conta."));
        }
    }
    private View root(){return activity.getWindow().getDecorView();}
    private void set(String name,Object value)throws Exception{Field f=MainActivity.class.getDeclaredField(name);f.setAccessible(true);f.set(activity,value);}
    private Object get(String name)throws Exception{Field f=MainActivity.class.getDeclaredField(name);f.setAccessible(true);return f.get(activity);}
    private void call(String name)throws Exception{Method m=MainActivity.class.getDeclaredMethod(name);m.setAccessible(true);m.invoke(activity);}
    private void click(String name){View v=named(root(),name);assertNotNull(v);v.performClick();}
    private View named(View v,String name){if(name.equals(v.getContentDescription()))return v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){View found=named(g.getChildAt(i),name);if(found!=null)return found;}}return null;}
    private TextView findText(View v,String value){if(v instanceof TextView&&value.contentEquals(((TextView)v).getText()))return (TextView)v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){TextView found=findText(g.getChildAt(i),value);if(found!=null)return found;}}return null;}
    private View findType(View v,Class<?> type){if(type.isInstance(v))return v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){View found=findType(g.getChildAt(i),type);if(found!=null)return found;}}return null;}
    private void capture(String name)throws Exception{
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(300));View view=root();view.scrollTo(0,0);int width=786,height=1704;view.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));view.layout(0,0,width,height);
        View content=(View)get("content");content.animate().cancel();content.setAlpha(1);Bitmap image=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);view.draw(new Canvas(image));
        File folder=new File("build/reports/design");folder.mkdirs();try(FileOutputStream out=new FileOutputStream(new File(folder,name+".png"))){image.compress(Bitmap.CompressFormat.PNG,100,out);}image.recycle();
    }
}
