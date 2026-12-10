package com.huntingaitan.drops;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.View;

/** Desenhos vetoriais leves: a identidade visual não depende da rede. */
final class DropUi {
    static final int BG=0xff080f18, PANEL=0xff111e2c, LINE=0xff243447;
    static final int TEXT=0xffeef4fa, MUTED=0xff92a5b9, JADE=0xff79ead1, GOLD=0xffedcc8c;
    static final int[] ACCOUNT={0xff86b8ff,0xffc4a2ff,0xffffa89d,0xff79ead1};

    static GradientDrawable surface(int color,float radius,int border){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(radius);
        if(border!=0)d.setStroke(1,border);return d;
    }
    static void touch(View v,int color,float radius,int border){
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(0x2879ead1),surface(color,radius,border),surface(Color.WHITE,radius,0)));
    }

    static final class Icon extends View {
        private final String kind;private final Paint p=new Paint(3);private int color;
        Icon(Context c,String kind,int color){super(c);this.kind=kind;this.color=color;setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
        void color(int value){color=value;invalidate();}
        private void line(Canvas c,float...xy){Path a=new Path();a.moveTo(xy[0],xy[1]);for(int i=2;i<xy.length;i+=2)a.lineTo(xy[i],xy[i+1]);c.drawPath(a,p);}
        @Override protected void onDraw(Canvas canvas){
            super.onDraw(canvas);canvas.save();float scale=Math.min(getWidth(),getHeight())/24f;
            canvas.translate((getWidth()-24*scale)/2,(getHeight()-24*scale)/2);canvas.scale(scale,scale);
            p.setColor(color);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.65f);p.setStrokeJoin(Paint.Join.ROUND);p.setStrokeCap(Paint.Cap.ROUND);
            switch(kind){
                case "home":line(canvas,3,10,12,3,21,10);line(canvas,5,9,5,21,10,21,10,15,14,15,14,21,19,21,19,9);break;
                case "chest":canvas.drawRoundRect(3,7,21,21,3,3,p);line(canvas,3,12,21,12);canvas.drawRoundRect(10,10,14,15,1,1,p);line(canvas,8,7,8,4,16,4,16,7);break;
                case "bell":line(canvas,5,17,7,14,7,9);canvas.drawArc(7,4,17,14,180,180,false,p);line(canvas,17,9,17,14,19,17,5,17);canvas.drawArc(9,17,15,22,10,160,false,p);line(canvas,12,2,12,4);break;
                case "link":canvas.rotate(-38,12,12);canvas.drawRoundRect(8,1,16,13,4,4,p);canvas.drawRoundRect(8,11,16,23,4,4,p);line(canvas,12,8,12,16);break;
                case "search":canvas.drawCircle(10,10,6,p);line(canvas,14.5f,14.5f,21,21);break;
                case "arrow":line(canvas,5,12,19,12,14,7);line(canvas,19,12,14,17);break;
                case "refresh":canvas.drawArc(4,4,20,20,35,285,false,p);line(canvas,18,3,19,8,14,7);break;
                case "check":line(canvas,5,12,10,17,20,7);break;
                case "sword":line(canvas,9,15,19,3,21,3,21,5,10,17);line(canvas,5,12,12,19);line(canvas,8,16,3,21);break;
                case "shield":line(canvas,12,2,21,6,19,16,12,22,5,16,3,6,12,2);line(canvas,8,11,11,14,16,8);break;
                case "spark":line(canvas,12,2,15,9,22,12,15,15,12,22,9,15,2,12,9,9,12,2);break;
                default:gem(canvas,p,color,3,3,18);break;
            }
            canvas.restore();
        }
    }

    static void gem(Canvas c,Paint p,int color,float x,float y,float size){
        c.save();c.translate(x,y);c.scale(size/100,size/100);p.setStyle(Paint.Style.FILL);
        Path path=new Path();path.moveTo(23,7);path.lineTo(77,7);path.lineTo(98,36);path.lineTo(50,96);path.lineTo(2,36);path.close();
        p.setShader(new LinearGradient(0,0,100,100,new int[]{Color.WHITE,color,0xff123d49},null,Shader.TileMode.CLAMP));c.drawPath(path,p);p.setShader(null);
        p.setColor(0x4affffff);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.2f);c.drawPath(path,p);
        path=new Path();path.moveTo(2,36);path.lineTo(98,36);path.moveTo(23,7);path.lineTo(34,36);path.lineTo(50,96);path.lineTo(67,36);path.lineTo(77,7);path.moveTo(34,36);path.lineTo(50,7);path.lineTo(67,36);c.drawPath(path,p);c.restore();
    }

    static final class Relic extends View {
        final Paint p=new Paint(3);
        Relic(Context c){super(c);setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
        @Override protected void onDraw(Canvas c){
            super.onDraw(c);float w=getWidth(),h=getHeight(),s=Math.min(w,h);c.save();c.translate(w/2,h/2);
            p.setStyle(Paint.Style.FILL);p.setShader(new RadialGradient(0,0,s*.6f,new int[]{0x4979ead1,0x0879ead1,0},null,Shader.TileMode.CLAMP));c.drawCircle(0,0,s*.6f,p);p.setShader(null);
            p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1);p.setColor(0x386dbaa9);c.drawCircle(0,0,s*.39f,p);c.drawCircle(0,0,s*.48f,p);
            c.save();c.rotate(24);c.drawRect(-s*.31f,-s*.31f,s*.31f,s*.31f,p);c.restore();
            for(int i=0;i<8;i++){double a=i*Math.PI/4;p.setColor(i%2==0?GOLD:0x7c79ead1);p.setStyle(Paint.Style.FILL);c.drawCircle((float)Math.cos(a)*s*.48f,(float)Math.sin(a)*s*.48f,s*.011f,p);}
            gem(c,p,JADE,-s*.31f,-s*.31f,s*.62f);c.restore();
        }
    }

    static final class Crest extends View {
        final Paint p=new Paint(3);final int color,index;
        Crest(Context c,int index){super(c);this.index=index;color=ACCOUNT[index];setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
        @Override protected void onDraw(Canvas c){
            float s=Math.min(getWidth(),getHeight());c.save();c.translate((getWidth()-s)/2,(getHeight()-s)/2);c.scale(s/48,s/48);
            p.setStyle(Paint.Style.FILL);p.setColor((color&0xffffff)|0x18000000);c.drawRoundRect(0,0,48,48,14,14,p);
            p.setStyle(Paint.Style.STROKE);p.setColor((color&0xffffff)|0x50000000);p.setStrokeWidth(1);c.drawRoundRect(.5f,.5f,47.5f,47.5f,14,14,p);
            p.setColor(color);p.setStrokeWidth(1.7f);Path a=new Path();a.moveTo(24,9);a.lineTo(35,14);a.lineTo(33,29);a.lineTo(24,38);a.lineTo(15,29);a.lineTo(13,14);a.close();c.drawPath(a,p);
            if(index==0||index==2){a=new Path();a.moveTo(20,19);a.lineTo(29,29);a.moveTo(29,19);a.lineTo(20,29);c.drawPath(a,p);}else{a=new Path();a.moveTo(24,16);a.lineTo(28,24);a.lineTo(24,32);a.lineTo(20,24);a.close();c.drawPath(a,p);}
            c.restore();
        }
    }
}
