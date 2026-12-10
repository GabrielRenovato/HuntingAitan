package com.huntingaitan.drops;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import org.json.JSONObject;

/** Percorre as telas no emulador com dados locais; não cadastra celular na nuvem. */
public final class DesignSmoke extends Instrumentation {
    private MainActivity activity;
    @Override public void onCreate(Bundle args){super.onCreate(args);start();}
    @Override public void onStart(){
        Bundle result=new Bundle();
        try{
            getTargetContext().getSharedPreferences("drops",0).edit().putBoolean("paired",false)
                .putString("server_url","http://10.0.2.2:7891").putString("rules","enterrada").apply();
            activity=(MainActivity)startActivitySync(new Intent(getTargetContext(),MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            Field snapshot=MainActivity.class.getDeclaredField("snapshot");snapshot.setAccessible(true);
            long deadline=System.currentTimeMillis()+30000;
            while(snapshot.get(activity)==null&&System.currentTimeMillis()<deadline)Thread.sleep(200);
            require(snapshot.get(activity)!=null,"Coletor local não respondeu ao app");
            waitForIdleSync();require(text("Seu esquadrão")!=null,"Painel não renderizado");capture("overview");
            click("Drops");require(text("Seus drops.")!=null,"Aba de drops não abriu");capture("drops");
            runOnMainSync(()->{EditText input=(EditText)first(activity.getWindow().getDecorView(),EditText.class);input.setText("item-inexistente-teste-xyz");});
            waitForIdleSync();require(text("Nenhum item por aqui")!=null,"Busca não filtrou a lista");
            runOnMainSync(()->((EditText)first(activity.getWindow().getDecorView(),EditText.class)).setText(""));waitForIdleSync();
            TextView character=text("Domination");require(character!=null,"Filtro de personagem ausente");runOnMainSync(()->character.performClick());waitForIdleSync();
            Field account=MainActivity.class.getDeclaredField("account");account.setAccessible(true);require("domination".equals(account.get(activity)),"Filtro por conta não aplicado");
            click("Alertas");require(text("Sua lista de raros")!=null,"Configuração de alertas ausente");
            EditText rules=(EditText)first(activity.getWindow().getDecorView(),EditText.class);require("enterrada".contentEquals(rules.getText()),"Regra de raros não preservada");capture("alerts");
            click("Conexão");require(text("Vincular celular")!=null,"Botão de pareamento ausente");capture("connection");
            click("Visão geral");require(text("Cada drop conta.")!=null,"Navegação de volta falhou");
            result.putString("stream","Telas, dados reais, busca, filtro por conta, regra de raros e navegação: OK\n");finish(Activity.RESULT_OK,result);
        }catch(Throwable error){result.putString("stream",android.util.Log.getStackTraceString(error));finish(Activity.RESULT_CANCELED,result);}
    }
    private void require(boolean valid,String message){if(!valid)throw new AssertionError(message);}
    private View first(View root,Class<?> type){if(type.isInstance(root))return root;if(root instanceof ViewGroup){ViewGroup group=(ViewGroup)root;for(int i=0;i<group.getChildCount();i++){View found=first(group.getChildAt(i),type);if(found!=null)return found;}}return null;}
    private TextView text(String value){return findText(activity.getWindow().getDecorView(),value);}
    private TextView findText(View root,String value){if(root instanceof TextView&&value.contentEquals(((TextView)root).getText()))return (TextView)root;if(root instanceof ViewGroup){ViewGroup group=(ViewGroup)root;for(int i=0;i<group.getChildCount();i++){TextView found=findText(group.getChildAt(i),value);if(found!=null)return found;}}return null;}
    private View named(View root,String value){if(value.equals(root.getContentDescription()))return root;if(root instanceof ViewGroup){ViewGroup group=(ViewGroup)root;for(int i=0;i<group.getChildCount();i++){View found=named(group.getChildAt(i),value);if(found!=null)return found;}}return null;}
    private void click(String name){View tab=named(activity.getWindow().getDecorView(),name);require(tab!=null,"Navegação ausente: "+name);runOnMainSync(()->tab.performClick());waitForIdleSync();}
    private void capture(String name)throws Exception{
        Thread.sleep(250);Bitmap image=getUiAutomation().takeScreenshot();require(image!=null,"Captura do emulador indisponível");
        try(FileOutputStream out=new FileOutputStream(new File(getTargetContext().getExternalFilesDir(null),"design-"+name+".png"))){image.compress(Bitmap.CompressFormat.PNG,100,out);}image.recycle();
    }
}
