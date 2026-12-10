package com.huntingaitan.drops;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import android.app.KeyguardManager;
import android.content.Context;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.TextView;
import java.io.*;
import java.time.Duration;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;
import org.robolectric.shadows.ShadowSettings;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,qualifiers="w393dp-h852dp-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class ChatOverlayTest {
    private Context context(){Context c=RuntimeEnvironment.getApplication();ShadowSettings.setCanDrawOverlays(true);shadowOf(c.getSystemService(PowerManager.class)).setIsInteractive(true);shadowOf(c.getSystemService(KeyguardManager.class)).setKeyguardLocked(false);return c;}
    @Test public void avisoFicaAteAcaoComBotoesEApenasSuaAreaRecebeToque()throws Exception{
        Context c=context();ChatOverlay overlay=new ChatOverlay(c);int[] calls={0,0};try{
            assertTrue(overlay.show("Sussurro · Domination","alfeim: tá por aí?",2,()->calls[0]++,()->calls[1]++));
            View v=overlay.view();WindowManager.LayoutParams p=(WindowManager.LayoutParams)v.getLayoutParams();
            assertEquals(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,p.type);assertTrue((p.flags&WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE)!=0);assertTrue((p.flags&WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL)!=0);
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMinutes(5));assertSame(v,overlay.view());
            text(v,"Abrir").performClick();text(v,"Parar").performClick();assertEquals(1,calls[0]);assertEquals(1,calls[1]);
            v.measure(View.MeasureSpec.makeMeasureSpec(738,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(1000,View.MeasureSpec.AT_MOST));v.layout(0,0,738,v.getMeasuredHeight());
            Bitmap bitmap=Bitmap.createBitmap(738,v.getMeasuredHeight(),Bitmap.Config.ARGB_8888);v.draw(new Canvas(bitmap));File folder=new File("build/reports/design");folder.mkdirs();try(FileOutputStream out=new FileOutputStream(new File(folder,"chat-overlay.png"))){bitmap.compress(Bitmap.CompressFormat.PNG,100,out);}bitmap.recycle();
        }finally{overlay.hide();}assertNull(overlay.view());
    }
    @Test public void permissaoNegadaOuTelaBloqueadaNaoMostramTextoSobreOutrosApps(){
        Context c=context();ChatOverlay overlay=new ChatOverlay(c);try{
            ShadowSettings.setCanDrawOverlays(false);assertFalse(overlay.show("privado","texto",1,()->{},()->{}));
            ShadowSettings.setCanDrawOverlays(true);shadowOf(c.getSystemService(KeyguardManager.class)).setKeyguardLocked(true);
            assertFalse(overlay.show("privado","texto",1,()->{},()->{}));assertNull(overlay.view());
        }finally{overlay.hide();}
    }
    private TextView text(View v,String value){if(v instanceof TextView&&value.contentEquals(((TextView)v).getText()))return (TextView)v;if(v instanceof ViewGroup)for(int i=0;i<((ViewGroup)v).getChildCount();i++){TextView t=text(((ViewGroup)v).getChildAt(i),value);if(t!=null)return t;}return null;}
}
