#ifndef SMARTTRADE_HTTP_CLIENT_MQH
#define SMARTTRADE_HTTP_CLIENT_MQH
#include "JsonSerializer.mqh"
#include "RetryService.mqh"
string ApiBase(){ string base=BackendBaseUrl; while(StringSubstr(base,StringLen(base)-1,1)=="/") base=StringSubstr(base,0,StringLen(base)-1); return base; }
bool HttpPost(string path,string body,string &response){ if(!RetryReady()) return false; string headers="Authorization: Bearer "+BridgeApiKey+"\r\nContent-Type: application/json\r\nX-Bridge-Timestamp: "+IntegerToString((long)TimeGMT())+"\r\nX-Request-ID: "+NewEventId()+"\r\n"; char data[],result[]; StringToCharArray(body,data,0,WHOLE_ARRAY,CP_UTF8); if(ArraySize(data)>0) ArrayResize(data,ArraySize(data)-1); string response_headers; ResetLastError(); int status=WebRequest("POST",ApiBase()+path,headers,RequestTimeoutMs,data,result,response_headers); response=CharArrayToString(result,0,WHOLE_ARRAY,CP_UTF8); if(status>=200 && status<300){ RetryReset(); return true; } if(status==401 || status==403 || status==422){ Print("Bridge request rejected (HTTP ",status,"). Check bridge key and configured connection."); retry_after_ms=(ulong)-1; return false; } if(status==429 || status==0 || status>=500){ RetrySchedule(); BridgeLog("temporary HTTP failure "+IntegerToString(status)); return false; } Print("Bridge request failed (HTTP ",status,")."); return false; }
#endif
