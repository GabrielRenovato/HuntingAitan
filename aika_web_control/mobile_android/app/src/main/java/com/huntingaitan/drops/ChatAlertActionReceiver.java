package com.huntingaitan.drops;

import android.content.*;

/** Parar também funciona quando só a notificação de fallback foi publicada. */
public final class ChatAlertActionReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context,Intent intent){ChatAlertService.dismiss(context);}
}
