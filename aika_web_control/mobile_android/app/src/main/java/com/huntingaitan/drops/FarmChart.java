package com.huntingaitan.drops;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Shader;
import android.view.MotionEvent;
import android.view.View;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.function.IntConsumer;
import org.json.JSONArray;
import org.json.JSONObject;

/** Barras nativas convertidas pela mesma cotação dos totais e projeções. */
public final class FarmChart extends View {
    private final GoldQuote quote;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private JSONArray points=new JSONArray();
    private int selected=-1;
    private IntConsumer listener;
    private final DateTimeFormatter time=DateTimeFormatter.ofPattern("HH:mm").withZone(ZoneId.of("America/Sao_Paulo"));
    public FarmChart(Context context){super(context);quote=new GoldQuote(DropApplication.prefs(context));setFocusable(true);setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);}
    private float dp(float value){return value*getResources().getDisplayMetrics().density;}
    public void setPoints(JSONArray data,IntConsumer onSelect){
        points=data==null?new JSONArray():data;listener=onSelect;
        if(selected>=points.length())selected=-1;
        setContentDescription("Histórico de farm em reais. "+points.length()+" intervalos. Toque em uma barra para ver os valores.");invalidate();
        if(listener!=null&&selected>=0)listener.accept(selected);
    }
    int pointCount(){return points.length();}
    private double gold(int i){JSONObject p=points.optJSONObject(i);return p==null?0:Math.max(0,p.optDouble("estimated_gold",0));}
    @Override protected void onDraw(Canvas canvas){
        super.onDraw(canvas);float left=dp(49),right=getWidth()-dp(4),top=dp(13),bottom=getHeight()-dp(28);
        if(right<=left||bottom<=top)return;
        double rate=quote.rate().doubleValue();
        double max=0;for(int i=0;i<points.length();i++)max=Math.max(max,gold(i)*rate/1000000.);
        double scale=max>0?max*1.12:1;
        NumberFormat money=NumberFormat.getCurrencyInstance(new Locale("pt","BR"));
        paint.setTextSize(dp(9));paint.setStrokeWidth(dp(1));
        for(int tick=0;tick<3;tick++){
            float y=bottom-(bottom-top)*tick/2;paint.setColor(0xff24394b);canvas.drawLine(left,y,right,y,paint);
            paint.setColor(DropUi.MUTED);canvas.drawText(money.format(scale*tick/2),0,y+dp(3),paint);
        }
        if(points.length()==0){paint.setColor(DropUi.MUTED);paint.setTextSize(dp(12));canvas.drawText("Aguardando histórico do coletor",left,top+dp(60),paint);return;}
        float slot=(right-left)/points.length(),width=Math.max(dp(2),slot*.62f);
        for(int i=0;i<points.length();i++){
            float x=left+slot*(i+.5f),high=bottom-(float)(gold(i)*rate/1000000./scale)*(bottom-top);
            if(gold(i)>0){
                paint.setShader(new LinearGradient(0,high,0,bottom,0xff83e3bd,0xff285d56,Shader.TileMode.CLAMP));
                canvas.drawRoundRect(x-width/2,high,x+width/2,bottom,dp(3),dp(3),paint);paint.setShader(null);
            }else{paint.setColor(0xff3b5062);canvas.drawCircle(x,bottom-dp(2),dp(2),paint);}
            if(i==selected){paint.setColor(DropUi.GOLD);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(dp(1.5f));canvas.drawRoundRect(x-width/2-dp(2),high-dp(3),x+width/2+dp(2),bottom+dp(3),dp(4),dp(4),paint);paint.setStyle(Paint.Style.FILL);}
            if(i==0||i==points.length()/2||i==points.length()-1){
                JSONObject p=points.optJSONObject(i);String label=p==null?"":time.format(Instant.ofEpochSecond(p.optLong("start_epoch")));
                paint.setColor(DropUi.MUTED);paint.setTextSize(dp(9));float lx=Math.max(left,Math.min(x-paint.measureText(label)/2,right-paint.measureText(label)));canvas.drawText(label,lx,bottom+dp(20),paint);
            }
        }
    }
    @Override public boolean onTouchEvent(MotionEvent event){
        if(event.getAction()==MotionEvent.ACTION_DOWN)return true;
        if(event.getAction()==MotionEvent.ACTION_UP){
            if(points.length()>0){float width=getWidth()-dp(53);selected=Math.max(0,Math.min(points.length()-1,(int)((event.getX()-dp(49))/Math.max(1,width)*points.length())));invalidate();performClick();}
            return true;
        }
        return super.onTouchEvent(event);
    }
    @Override public boolean performClick(){super.performClick();if(selected<0&&points.length()>0)selected=points.length()-1;if(listener!=null&&selected>=0)listener.accept(selected);invalidate();return true;}
}
