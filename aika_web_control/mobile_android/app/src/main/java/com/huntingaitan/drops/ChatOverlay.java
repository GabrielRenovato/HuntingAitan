package com.huntingaitan.drops;

import android.app.KeyguardManager;
import android.content.Context;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.os.PowerManager;
import android.provider.Settings;
import android.view.*;
import android.widget.*;

/** Aviso pequeno e interativo; não ocupa nem intercepta o restante da tela. */
final class ChatOverlay {
    private final Context context;private final WindowManager windows;private View view;
    ChatOverlay(Context context){this.context=context;windows=context.getSystemService(WindowManager.class);}
    static boolean permitted(Context c){return Settings.canDrawOverlays(c);}
    private int dp(int n){return Math.round(n*context.getResources().getDisplayMetrics().density);}
    private TextView text(String value,int size,int color,boolean bold){TextView t=new TextView(context);t.setText(value);t.setTextSize(size);t.setTextColor(color);if(bold)t.setTypeface(null,Typeface.BOLD);return t;}
    boolean show(String title,String body,int count,Runnable open,Runnable stop){
        hide();
        if(!permitted(context)||!DropApplication.prefs(context).getBoolean("chat_overlay",true)
                ||context.getSystemService(KeyguardManager.class).isKeyguardLocked()
                ||!context.getSystemService(PowerManager.class).isInteractive())return false;
        LinearLayout card=new LinearLayout(context);card.setOrientation(LinearLayout.VERTICAL);card.setPadding(dp(17),dp(15),dp(17),dp(14));
        card.setBackground(DropUi.surface(0xff111e2c,dp(21),0xff568d80));card.setElevation(dp(12));
        TextView tag=text(count>1?count+" MENSAGENS DO AIKA":"MENSAGEM DO AIKA",11,DropUi.JADE,true);card.addView(tag);
        TextView heading=text(title,17,DropUi.TEXT,true);heading.setPadding(0,dp(8),0,dp(6));heading.setMaxLines(2);card.addView(heading);
        TextView message=text(body,14,DropUi.TEXT,false);message.setMaxLines(4);card.addView(message);
        LinearLayout actions=new LinearLayout(context);actions.setPadding(0,dp(14),0,0);
        String[] names={"Abrir","Parar"};Runnable[] clicks={open,stop};
        for(int i=0;i<2;i++){final Runnable click=clicks[i];TextView button=text(names[i],15,i==0?0xff09261f:DropUi.TEXT,true);button.setGravity(Gravity.CENTER);button.setContentDescription(names[i]+" alerta do Aika");DropUi.touch(button,i==0?DropUi.JADE:0xff243447,dp(12),0);button.setOnClickListener(v->click.run());LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(48),1);if(i==0)p.rightMargin=dp(9);actions.addView(button,p);}card.addView(actions);
        WindowManager.LayoutParams p=new WindowManager.LayoutParams(Math.min(context.getResources().getDisplayMetrics().widthPixels-dp(24),dp(420)),WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,PixelFormat.TRANSLUCENT);
        p.gravity=Gravity.TOP|Gravity.CENTER_HORIZONTAL;p.y=dp(54);p.setTitle("Mensagem do Aika");
        try{windows.addView(card,p);view=card;return true;}catch(RuntimeException denied){return false;}
    }
    void hide(){if(view!=null){try{windows.removeView(view);}catch(RuntimeException ignored){}view=null;}}
    View view(){return view;}
}
