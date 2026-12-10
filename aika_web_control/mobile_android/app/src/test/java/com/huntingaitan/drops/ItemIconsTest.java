package com.huntingaitan.drops;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import android.app.Application;
import android.graphics.*;
import android.graphics.drawable.BitmapDrawable;
import android.os.Looper;
import java.io.InputStream;
import java.util.concurrent.TimeUnit;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.annotation.LooperMode;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,shadows=DecodedRegionShadow.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class ItemIconsTest {
    private void ready(Application app)throws Exception{
        ItemIcons.get(app).idle().get(15,TimeUnit.SECONDS);shadowOf(Looper.getMainLooper()).idle();
    }
    @Test public void idDoItemMostraRecorteCorretoDoJogoSemRede()throws Exception{
        Application app=RuntimeEnvironment.getApplication();
        ItemIconView view=new ItemIconView(app,4944,"Timo Scroll","gem",0xffffffff);ready(app);
        assertNotNull(view.image.getDrawable());Bitmap actual=((BitmapDrawable)view.image.getDrawable()).getBitmap();
        assertEquals(40,actual.getWidth());assertEquals(40,actual.getHeight());
        try(InputStream input=app.getAssets().open("item_icons/atlas_01.png")){
            Bitmap atlas=BitmapFactory.decodeStream(input),expected=Bitmap.createBitmap(atlas,294,672,40,40);
            // Timo Scroll: ícone 391, linha 16 e coluna 7 do primeiro atlas.
            assertTrue(expected.sameAs(actual));
        }
    }
    @Test public void itensDaMesmaCategoriaRecebemImagensDiferentes()throws Exception{
        Application app=RuntimeEnvironment.getApplication();
        ItemIconView hira=new ItemIconView(app,4543,"Hira C","gem",0xffffffff);
        ItemIconView kaiji=new ItemIconView(app,4563,"Kaiji C","gem",0xffffffff);ready(app);
        Bitmap a=((BitmapDrawable)hira.image.getDrawable()).getBitmap(),b=((BitmapDrawable)kaiji.image.getDrawable()).getBitmap();
        assertFalse(a.sameAs(b));
    }
    @Test public void repeticoesReutilizamBitmapEIdAusenteMantemAlternativa()throws Exception{
        Application app=RuntimeEnvironment.getApplication();
        ItemIconView first=new ItemIconView(app,4642,"Agiotita","gem",0xffffffff);ready(app);
        ItemIconView second=new ItemIconView(app,4642,"Agiotita","gem",0xffffffff);
        assertSame(((BitmapDrawable)first.image.getDrawable()).getBitmap(),((BitmapDrawable)second.image.getDrawable()).getBitmap());
        ItemIconView absent=new ItemIconView(app,40000,"Item novo","gem",0xffffffff);ready(app);
        assertNull(absent.image.getDrawable());assertEquals("Ícone de Item novo",absent.getContentDescription());
    }
}
