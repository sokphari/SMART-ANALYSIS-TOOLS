#ifndef SMARTTRADE_JSON_SERIALIZER_MQH
#define SMARTTRADE_JSON_SERIALIZER_MQH
string JsonEscape(string value){ StringReplace(value,"\\","\\\\"); StringReplace(value,"\"","\\\""); StringReplace(value,"\r","\\r"); StringReplace(value,"\n","\\n"); StringReplace(value,"\t","\\t"); return value; }
string JsonQuote(string value){ return "\""+JsonEscape(value)+"\""; }
string JsonNumber(double value,int digits=10){ return DoubleToString(value,digits); }
string IsoUtc(datetime value){ MqlDateTime parts; TimeToStruct(value,parts); return StringFormat("%04d-%02d-%02dT%02d:%02d:%02dZ",parts.year,parts.mon,parts.day,parts.hour,parts.min,parts.sec); }
string BrokerDateTime(datetime value){ MqlDateTime parts; TimeToStruct(value,parts); return StringFormat("%04d-%02d-%02dT%02d:%02d:%02d",parts.year,parts.mon,parts.day,parts.hour,parts.min,parts.sec); }
string NewEventId(){ return StringFormat("%I64d-%I64d-%d",(long)TimeLocal(),(long)GetTickCount64(),(int)MathRand()); }
#endif
