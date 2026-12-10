package com.huntingaitan.drops;

import java.math.BigDecimal;
import android.content.SharedPreferences;
import java.text.NumberFormat;
import java.util.Locale;
import org.json.JSONObject;

/** Cotação informada pelo usuário, em reais por um milhão de gold. */
final class GoldQuote {
    static final BigDecimal MILLION=new BigDecimal("1000000");
    static final BigDecimal DEFAULT_RATE=new BigDecimal("2.50");
    static final String PREFERENCE_KEY="gold_brl_per_million";
    private final SharedPreferences prefs;
    GoldQuote(){this(null);}
    GoldQuote(SharedPreferences prefs){this.prefs=prefs;}
    static BigDecimal parse(String input){
        String value=input==null?"":input.trim().replace(',', '.');
        if(!value.matches("[0-9]+(\\.[0-9]{1,2})?"))throw new IllegalArgumentException("Informe um valor como 2,50, com até duas casas decimais.");
        BigDecimal result=new BigDecimal(value);
        if(result.signum()<=0||result.compareTo(MILLION)>0)throw new IllegalArgumentException("A cotação deve ser maior que zero e até 1.000.000 reais.");
        return result;
    }
    BigDecimal rate(){
        if(prefs==null)return DEFAULT_RATE;
        try{return parse(prefs.getString(PREFERENCE_KEY,DEFAULT_RATE.toPlainString()));}
        catch(IllegalArgumentException|ClassCastException error){return DEFAULT_RATE;}
    }
    void save(String input){
        BigDecimal value=parse(input);
        if(prefs==null)throw new IllegalStateException("Armazenamento da cotação indisponível.");
        prefs.edit().putString(PREFERENCE_KEY,value.toPlainString()).apply();
    }
    String label(){return "1 KK = "+range(MILLION);}
    static boolean known(JSONObject value,String key){return value!=null&&value.has(key)&&!value.isNull(key)&&value.optLong(key,-1)>=0;}
    String range(long gold){return range(BigDecimal.valueOf(gold));}
    String projection(long goldPerHour,int hours){return range(BigDecimal.valueOf(goldPerHour).multiply(BigDecimal.valueOf(hours)));}
    String range(BigDecimal gold){
        NumberFormat money=NumberFormat.getCurrencyInstance(new Locale("pt","BR"));
        return money.format(gold.multiply(rate()).divide(MILLION));
    }
    String assets(JSONObject snapshot){
        JSONObject wallet=snapshot==null?null:snapshot.optJSONObject("wallet"),items=snapshot==null?null:snapshot.optJSONObject("valuation");
        if(!known(wallet,"gold")&&!known(items,"estimated_gold"))return "—";
        BigDecimal sum=BigDecimal.ZERO;
        if(known(wallet,"gold"))sum=sum.add(BigDecimal.valueOf(wallet.optLong("gold")));
        if(known(items,"estimated_gold"))sum=sum.add(BigDecimal.valueOf(items.optLong("estimated_gold")));
        return range(sum);
    }
}
