package com.huntingaitan.drops;

import android.content.Context;
import android.graphics.Bitmap;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;

/** Mantém a alternativa visual enquanto o ícone original é carregado. */
final class ItemIconView extends FrameLayout {
    final int itemId;
    final ImageView image;
    private final View placeholder;
    ItemIconView(Context context,int id,String name,String fallback,int tint){
        super(context);itemId=id;
        int unit=Math.round(24*getResources().getDisplayMetrics().density);
        placeholder=new DropUi.Icon(context,fallback,tint);
        addView(placeholder,new LayoutParams(unit,unit,Gravity.CENTER));
        image=new ImageView(context);image.setScaleType(ImageView.ScaleType.FIT_CENTER);
        image.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LayoutParams params=new LayoutParams(-1,-1);int inset=Math.round(3*getResources().getDisplayMetrics().density);
        params.setMargins(inset,inset,inset,inset);addView(image,params);
        setContentDescription("Ícone de "+name);ItemIcons.get(context).bind(this);
    }
    void showBitmap(Bitmap bitmap){image.setImageBitmap(bitmap);placeholder.setVisibility(GONE);}
}
