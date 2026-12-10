package com.huntingaitan.drops;

import static org.junit.Assert.*;
import android.app.AlertDialog;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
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
import org.robolectric.annotation.LooperMode;
import org.robolectric.shadows.ShadowAlertDialog;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,qualifiers="w393dp-h852dp-xhdpi")
@LooperMode(LooperMode.Mode.PAUSED)
public class LootRateTest {
    private JSONObject item(String name,int quantity,int units,int price,int rate)throws Exception{
        return new JSONObject().put("name",name).put("quantity",quantity).put("quantity_per_hour",units)
            .put("unit_gold",price).put("gold_per_hour",rate);
    }
    private void set(MainActivity a,String key,Object value)throws Exception{Field f=MainActivity.class.getDeclaredField(key);f.setAccessible(true);f.set(a,value);}
    private Object get(MainActivity a,String key)throws Exception{Field f=MainActivity.class.getDeclaredField(key);f.setAccessible(true);return f.get(a);}
    private void render(MainActivity a)throws Exception{Method m=MainActivity.class.getDeclaredMethod("renderFarm");m.setAccessible(true);m.invoke(a);}
    private boolean contains(View v,String text){
        if(v instanceof TextView&&((TextView)v).getText().toString().contains(text))return true;
        if(v instanceof ViewGroup)for(int i=0;i<((ViewGroup)v).getChildCount();i++)if(contains(((ViewGroup)v).getChildAt(i),text))return true;
        return false;
    }
    @Test public void mediaMovelMostraQuantidadeESeparaDetalheDoPersonagem()throws Exception{
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            MainActivity a=c.get();JSONObject hira=item("Hira -Rango C-",4,24,30875,741000),kaiji=item("Kaiji -Rango B-",2,12,11668,140016);
            JSONObject owner=new JSONObject().put("gold_per_hour",741000).put("items",new JSONArray().put(hira));
            JSONObject rate=new JSONObject().put("gold_per_hour",881016).put("elapsed_seconds",600).put("quantity",6)
                .put("unpriced_quantity",0).put("items",new JSONArray().put(hira).put(kaiji)).put("per_account",new JSONObject().put("domination",owner));
            set(a,"snapshot",new JSONObject().put("farm_rate",rate));render(a);
            assertEquals("881.016 gold/h",((TextView)get(a,"rateValue")).getText().toString());
            assertTrue(((TextView)get(a,"rateDetail")).getText().toString().contains("Últimos 10 min"));
            assertTrue(((TextView)get(a,"rateDetail")).getText().toString().contains("6 itens"));
            Method dialog=MainActivity.class.getDeclaredMethod("showLootRate",String.class);dialog.setAccessible(true);dialog.invoke(a,"domination");
            AlertDialog shown=ShadowAlertDialog.getLatestAlertDialog();View root=shown.getWindow().getDecorView();
            assertTrue(contains(root,"Hira -Rango C-"));assertFalse(contains(root,"Kaiji -Rango B-"));
            assertTrue(contains(root,"24,0 unidades/h"));assertTrue(contains(root,"741.000 gold/h"));shown.dismiss();
        }
    }
    @Test public void aquecimentoENomeSemCotacaoNaoViramGoldZero()throws Exception{
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).create().start().visible()){
            MainActivity a=c.get();JSONObject unknown=item("Sem preço",3,18,0,0).put("unit_gold",JSONObject.NULL).put("gold_per_hour",JSONObject.NULL);
            JSONObject rate=new JSONObject().put("gold_per_hour",JSONObject.NULL).put("items",new JSONArray().put(unknown));
            set(a,"snapshot",new JSONObject().put("farm_rate",rate));render(a);
            assertEquals("Medindo…",((TextView)get(a,"rateValue")).getText().toString());
            Method dialog=MainActivity.class.getDeclaredMethod("showLootRate",String.class);dialog.setAccessible(true);dialog.invoke(a,"");
            AlertDialog shown=ShadowAlertDialog.getLatestAlertDialog();assertTrue(contains(shown.getWindow().getDecorView(),"Sem cotação"));shown.dismiss();
        }
    }
}
