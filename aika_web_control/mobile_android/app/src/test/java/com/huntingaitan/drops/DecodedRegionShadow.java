package com.huntingaitan.drops;

import android.graphics.*;
import java.io.*;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;
import org.robolectric.shadow.api.Shadow;
import org.robolectric.shadows.ShadowBitmapRegionDecoder;

/** Robolectric 4.14 só cria regiões vazias. Usa os pixels reais nos testes. */
@Implements(BitmapRegionDecoder.class)
public class DecodedRegionShadow extends ShadowBitmapRegionDecoder {
    private Bitmap source;
    @Implementation protected static BitmapRegionDecoder newInstance(InputStream input,boolean shareable)throws IOException{
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] buffer=new byte[8192];int n;
        while((n=input.read(buffer))!=-1)bytes.write(buffer,0,n);
        byte[] data=bytes.toByteArray();
        BitmapRegionDecoder decoder=ShadowBitmapRegionDecoder.newInstance(data,0,data.length,shareable);
        DecodedRegionShadow shadow=Shadow.extract(decoder);shadow.source=BitmapFactory.decodeByteArray(data,0,data.length);
        return decoder;
    }
    @Implementation protected Bitmap decodeRegion(Rect rect,BitmapFactory.Options options){
        return Bitmap.createBitmap(source,rect.left,rect.top,rect.width(),rect.height());
    }
}
