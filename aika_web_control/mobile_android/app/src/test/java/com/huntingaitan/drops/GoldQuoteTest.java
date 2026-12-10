package com.huntingaitan.drops;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import android.os.Looper;
import android.graphics.Bitmap;
import android.app.AlertDialog;
import android.widget.EditText;
import org.robolectric.shadows.ShadowAlertDialog;
import org.robolectric.RuntimeEnvironment;
import android.graphics.Canvas;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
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

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,qualifiers="w393dp-h852dp-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class GoldQuoteTest {
    private Object get(MainActivity a,String key)throws Exception{Field f=MainActivity.class.getDeclaredField(key);f.setAccessible(true);return f.get(a);}
    private void set(MainActivity a,String key,Object value)throws Exception{Field f=MainActivity.class.getDeclaredField(key);f.setAccessible(true);f.set(a,value);}
    private void render(MainActivity a)throws Exception{Method m=MainActivity.class.getDeclaredMethod("renderFarm");m.setAccessible(true);m.invoke(a);}
    private String text(MainActivity a,String key)throws Exception{return ((TextView)get(a,key)).getText().toString().replace('\u00a0',' ');}
    private TextView find(View root,String value){
        if(root instanceof TextView&&value.contentEquals(((TextView)root).getText()))return (TextView)root;
        if(root instanceof ViewGroup)for(int i=0;i<((ViewGroup)root).getChildCount();i++){TextView v=find(((ViewGroup)root).getChildAt(i),value);if(v!=null)return v;}
        return null;
    }
    private EditText input(View root){
        if(root instanceof EditText)return (EditText)root;
        if(root instanceof ViewGroup)for(int i=0;i<((ViewGroup)root).getChildCount();i++){EditText value=input(((ViewGroup)root).getChildAt(i));if(value!=null)return value;}
        return null;
    }
    @Test public void cotacaoAceitaVirgulaOuPontoRejeitaInvalidosEPreservaPreferencia(){
        android.content.SharedPreferences prefs=DropApplication.prefs(RuntimeEnvironment.getApplication());
        prefs.edit().remove(GoldQuote.PREFERENCE_KEY).commit();GoldQuote quote=new GoldQuote(prefs);
        assertEquals("2.50",quote.rate().toPlainString());
        quote.save(" 3,75 ");assertEquals("R$ 3,75",quote.range(1000000).replace('\u00a0',' '));
        assertEquals("3.75",new GoldQuote(prefs).rate().toPlainString());
        quote.save("2.50");
        for(String bad:new String[]{"", "0", "-1", "NaN", "1.234", "1,2.3", "1000000.01", "1e3"}){
            try{quote.save(bad);fail("Aceitou valor inválido: "+bad);}catch(IllegalArgumentException expected){}
            assertEquals("2.50",quote.rate().toPlainString());
        }
        prefs.edit().putString(GoldQuote.PREFERENCE_KEY,"inválida").commit();
        assertEquals("2.50",quote.rate().toPlainString());prefs.edit().remove(GoldQuote.PREFERENCE_KEY).commit();
    }
    @Test public void campoSalvaRecalculaEReabreSemPerderCotacao()throws Exception{
        android.content.SharedPreferences prefs=DropApplication.prefs(RuntimeEnvironment.getApplication());
        prefs.edit().remove(GoldQuote.PREFERENCE_KEY).commit();
        try{
            try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
                MainActivity a=c.get();set(a,"snapshot",new JSONObject().put("wallet",new JSONObject().put("gold",1000000)).put("valuation",new JSONObject().put("estimated_gold",1000000)));render(a);
                find((View)get(a,"content"),"Editar cotação").performClick();shadowOf(Looper.getMainLooper()).idle();
                AlertDialog dialog=ShadowAlertDialog.getLatestAlertDialog();EditText field=input(dialog.getWindow().getDecorView());
                field.setText("0");dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
                assertTrue(dialog.isShowing());assertNotNull(field.getError());assertFalse(prefs.contains(GoldQuote.PREFERENCE_KEY));
                field.setText("3,75");dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
                assertFalse(dialog.isShowing());assertEquals("R$ 7,50",text(a,"assetsBrl"));
                assertEquals("R$ 3,75",text(a,"walletBrl"));assertEquals("R$ 3,75",text(a,"itemsBrl"));
                assertEquals("1 KK = R$ 3,75",text(a,"quoteLabel"));
            }
            try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
                assertEquals("1 KK = R$ 3,75",text(c.get(),"quoteLabel"));
                find((View)get(c.get(),"content"),"Editar cotação").performClick();shadowOf(Looper.getMainLooper()).idle();
                AlertDialog dialog=ShadowAlertDialog.getLatestAlertDialog();input(dialog.getWindow().getDecorView()).setText("9,00");
                dialog.getButton(AlertDialog.BUTTON_NEGATIVE).performClick();assertEquals("3.75",new GoldQuote(prefs).rate().toPlainString());
            }
        }finally{prefs.edit().remove(GoldQuote.PREFERENCE_KEY).commit();}
    }
    private JSONObject period(int count)throws Exception{
        JSONArray points=new JSONArray();long total=0;
        for(int i=0;i<count;i++){long gold=(i%4+1)*1000000L;total+=gold;points.put(new JSONObject().put("start_epoch",1796750000+i*600).put("end_epoch",1796750600+i*600).put("estimated_gold",gold).put("quantity",i+1));}
        return new JSONObject().put("points",points).put("estimated_gold",total).put("quantity",35).put("unpriced_quantity",2);
    }
    @Test public void conversaoExataSemDivisaoInteiraNemSaldoInventado()throws Exception{
        assertEquals("R$ 2,50",new GoldQuote().range(1000000).replace('\u00a0',' '));
        assertEquals("R$ 50,00",new GoldQuote().range(20000000).replace('\u00a0',' '));
        assertTrue(new GoldQuote().range(4294967419L).contains("10.737,42"));
        assertEquals("—",new GoldQuote().assets(new JSONObject()));
        JSONObject partial=new JSONObject().put("valuation",new JSONObject().put("estimated_gold",5000000));
        assertTrue(new GoldQuote().assets(partial).contains("12,50"));
        assertFalse(GoldQuote.known(new JSONObject().put("gold",JSONObject.NULL),"gold"));
    }
    @Test public void escolheHistoricoMaisRecenteEntreColetorENuvem()throws Exception{
        JSONObject old=new JSONObject().put("generated_at","2026-12-08T12:00:00+00:00"),recent=new JSONObject().put("generated_at","2026-12-08T13:00:00+00:00");
        assertSame(recent,FarmHistoryData.newest(old,recent));assertSame(recent,FarmHistoryData.newest(recent,old));
        assertSame(old,FarmHistoryData.newest(old,new JSONObject()));assertSame(recent,FarmHistoryData.newest(null,recent));
    }
    @Test public void totalNaoSomaPrevisaoEGraficoTrocaPeriodos()throws Exception{
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            MainActivity a=c.get();JSONObject state=new JSONObject()
                .put("wallet",new JSONObject().put("gold",20000000).put("known_accounts",4).put("total_accounts",4))
                .put("valuation",new JSONObject().put("estimated_gold",5000000).put("unpriced_quantity",2))
                .put("farm_rate",new JSONObject().put("gold_per_hour",3000000).put("elapsed_seconds",600))
                .put("farm_history",new JSONObject().put("periods",new JSONObject().put("2h",period(12)).put("24h",period(24))));
            set(a,"snapshot",state);render(a);
            assertEquals("R$ 62,50",text(a,"assetsBrl"));
            assertTrue(text(a,"rateBrl").contains("R$ 7,50"));
            assertTrue(text(a,"forecastBrl").contains("60,00"));
            assertTrue(text(a,"assetsDetail").contains("fora da soma"));
            FarmChart chart=(FarmChart)get(a,"farmChart");assertEquals(12,chart.pointCount());
            View content=(View)get(a,"content");content.animate().cancel();content.setAlpha(1);
            content.measure(View.MeasureSpec.makeMeasureSpec(786,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(0,View.MeasureSpec.UNSPECIFIED));content.layout(0,0,786,content.getMeasuredHeight());
            Bitmap image=Bitmap.createBitmap(786,content.getHeight(),Bitmap.Config.ARGB_8888);content.draw(new Canvas(image));
            File folder=new File("build/reports/design");folder.mkdirs();try(FileOutputStream out=new FileOutputStream(new File(folder,"gold-reais.png"))){image.compress(Bitmap.CompressFormat.PNG,100,out);}image.recycle();
            find(content,"24 horas").performClick();assertEquals(24,chart.pointCount());assertTrue(text(a,"historyDetail").contains("barras de 1h"));
            MotionEvent down=MotionEvent.obtain(0,0,MotionEvent.ACTION_DOWN,150,50,0),up=MotionEvent.obtain(0,10,MotionEvent.ACTION_UP,150,50,0);
            chart.onTouchEvent(down);chart.onTouchEvent(up);down.recycle();up.recycle();
            assertTrue(text(a,"historySelection").contains("→"));assertTrue(text(a,"historySelection").contains("R$"));
            state.getJSONObject("farm_rate").put("gold_per_hour",JSONObject.NULL);render(a);assertFalse(text(a,"forecastBrl").contains("60,00"));
        }
    }
}
