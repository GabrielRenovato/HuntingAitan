package com.huntingaitan.drops;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.BitmapRegionDecoder;
import android.graphics.Rect;
import android.os.Handler;
import android.os.Looper;
import android.util.LruCache;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.ref.WeakReference;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** Ícones originais incluídos no APK; lê só o recorte pedido, fora da UI. */
final class ItemIcons {
    private static ItemIcons instance;
    static synchronized ItemIcons get(Context context){
        if(instance==null)instance=new ItemIcons(context.getApplicationContext());
        return instance;
    }
    private final Context context;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final Handler main=new Handler(Looper.getMainLooper());
    private final Map<Integer,List<WeakReference<ItemIconView>>> pending=new HashMap<>();
    private final Set<Integer> missing=new HashSet<>();
    private final LruCache<Integer,Bitmap> cache=new LruCache<Integer,Bitmap>(2*1024*1024){
        @Override protected int sizeOf(Integer key,Bitmap bitmap){return bitmap.getAllocationByteCount();}
    };
    private final LinkedHashMap<Integer,BitmapRegionDecoder> atlases=new LinkedHashMap<>(4,.75f,true);
    private JSONObject items;
    private ItemIcons(Context context){this.context=context;}

    void bind(ItemIconView view){
        int id=view.itemId;
        if(id<=0||id>=31000)return;
        Bitmap ready=cache.get(id);
        if(ready!=null){view.showBitmap(ready);return;}
        synchronized(pending){
            if(missing.contains(id))return;
            List<WeakReference<ItemIconView>> waiting=pending.get(id);
            if(waiting!=null){waiting.add(new WeakReference<>(view));return;}
            waiting=new ArrayList<>();waiting.add(new WeakReference<>(view));pending.put(id,waiting);
        }
        worker.execute(()->{
            Bitmap bitmap=null;
            try{bitmap=read(id);}catch(IOException|JSONException|IllegalArgumentException ignored){}
            if(bitmap!=null)cache.put(id,bitmap);
            List<WeakReference<ItemIconView>> waiting;
            synchronized(pending){waiting=pending.remove(id);if(bitmap==null)missing.add(id);}
            final Bitmap result=bitmap;
            if(result!=null&&waiting!=null)main.post(()->{
                for(WeakReference<ItemIconView> reference:waiting){
                    ItemIconView target=reference.get();
                    if(target!=null&&target.itemId==id)target.showBitmap(result);
                }
            });
        });
    }

    @SuppressWarnings("deprecation")
    private Bitmap read(int id)throws IOException,JSONException{
        if(items==null){
            try(InputStream input=context.getAssets().open("item_icons/index.json");ByteArrayOutputStream data=new ByteArrayOutputStream()){
                byte[] buffer=new byte[8192];int n;
                while((n=input.read(buffer))!=-1)data.write(buffer,0,n);
                JSONObject index=new JSONObject(new String(data.toByteArray(),StandardCharsets.UTF_8));
                if(index.getInt("version")!=1||index.getInt("columns")!=24||index.getInt("stride")!=42||index.getInt("icon_size")!=40||index.getInt("per_atlas")!=576)
                    throw new IOException("Catálogo de imagens incompatível");
                items=index.getJSONObject("items");
            }
        }
        int icon=items.optInt(String.valueOf(id),0);
        if(icon<=0||icon>=12*576)return null;
        int sheet=icon/576+1,slot=icon%576,x=slot%24*42,y=slot/24*42;
        BitmapRegionDecoder decoder=atlases.get(sheet);
        if(decoder==null){
            try(InputStream input=context.getAssets().open(String.format(Locale.ROOT,"item_icons/atlas_%02d.png",sheet))){
                decoder=BitmapRegionDecoder.newInstance(input,false);
            }
            if(decoder==null||decoder.getWidth()!=1024||decoder.getHeight()!=1024)throw new IOException("Textura de itens inválida");
            atlases.put(sheet,decoder);
            if(atlases.size()>2){Iterator<BitmapRegionDecoder> old=atlases.values().iterator();BitmapRegionDecoder first=old.next();old.remove();first.recycle();}
        }
        BitmapFactory.Options options=new BitmapFactory.Options();options.inPreferredConfig=Bitmap.Config.ARGB_8888;options.inScaled=false;
        return decoder.decodeRegion(new Rect(x,y,x+40,y+40),options);
    }

    // Barreira de testes: aguarda leituras já enfileiradas, sem acesso à rede.
    Future<?> idle(){return worker.submit(()->{});}
}
