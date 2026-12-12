#ifndef SMARTTRADE_HEARTBEAT_SERVICE_MQH
#define SMARTTRADE_HEARTBEAT_SERVICE_MQH
#include "AccountService.mqh"
bool SendHeartbeat(){string sym="[";for(int i=0;i<ArraySize(configured_symbols);i++){if(i)sym+=",";sym+=JsonQuote(configured_symbols[i]);}sym+="]";string tf="[";for(int i=0;i<ArraySize(configured_period_names);i++){if(i)tf+=",";tf+=JsonQuote(configured_period_names[i]);}tf+="]";string body="{\"schema_version\":1,\"connection_id\":"+JsonQuote(ConnectionId)+",\"event_id\":"+JsonQuote(NewEventId())+",\"bridge_version\":\"2.0.0\",\"terminal_connected\":"+((bool)TerminalInfoInteger(TERMINAL_CONNECTED)?"true":"false")+",\"broker_connected\":"+((bool)TerminalInfoInteger(TERMINAL_CONNECTED)?"true":"false")+",\"pending_retry_count\":"+IntegerToString(retry_count)+",\"enabled_symbols\":"+sym+",\"enabled_timeframes\":"+tf+",\"sync_progress\":[]}";string response;return HttpPost("/mt5/heartbeat",body,response);}
#endif
