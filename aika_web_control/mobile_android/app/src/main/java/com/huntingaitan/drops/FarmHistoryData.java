package com.huntingaitan.drops;

import java.time.Instant;
import org.json.JSONObject;

final class FarmHistoryData {
    private static Instant at(JSONObject data){try{return Instant.parse(data.optString("generated_at"));}catch(Exception ignored){return Instant.MIN;}}
    static JSONObject newest(JSONObject primary,JSONObject auxiliary){
        if(primary==null)return auxiliary;if(auxiliary==null)return primary;
        return at(auxiliary).isAfter(at(primary))?auxiliary:primary;
    }
}
