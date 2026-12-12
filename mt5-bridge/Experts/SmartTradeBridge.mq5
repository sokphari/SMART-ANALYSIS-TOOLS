#property strict
#property version "2.00"
#property description "Read-only SmartTrade AI market data bridge"
#include <SmartTrade/Config.mqh>
#include <SmartTrade/Logger.mqh>
#include <SmartTrade/Authentication.mqh>
#include <SmartTrade/HeartbeatService.mqh>

ulong last_quote=0,last_heartbeat=0,last_candle=0,last_specs=0,last_account=0;
bool handshake_complete=false;
string BuildHandshake(){return "{\"schema_version\":1,\"connection_id\":"+JsonQuote(ConnectionId)+",\"bridge_version\":\"2.0.0\",\"terminal_version\":"+JsonQuote(IntegerToString((int)TerminalInfoInteger(TERMINAL_BUILD)))+",\"broker_server\":"+JsonQuote(AccountInfoString(ACCOUNT_SERVER))+",\"terminal_connected\":"+((bool)TerminalInfoInteger(TERMINAL_CONNECTED)?"true":"false")+"}";}
bool SendHandshake(){string response;return HttpPost("/mt5/handshake",BuildHandshake(),response);}
int OnInit(){MathSrand((int)TimeLocal());if(!ValidateBridgeConfig())return INIT_PARAMETERS_INCORRECT;if(!SelectConfiguredSymbols())return INIT_PARAMETERS_INCORRECT;if(!EventSetMillisecondTimer(250)){Print("Could not start bridge timer: ",GetLastError());return INIT_FAILED;}last_quote=last_heartbeat=last_candle=last_specs=last_account=GetTickCount64();BridgeLog("initialized; quote sampling is best effort");return INIT_SUCCEEDED;}
void OnTick(){// Keep event work constant-time; quote polling is handled by OnTimer.
}
void OnTimer(){ulong now=GetTickCount64();if(!TerminalInfoInteger(TERMINAL_CONNECTED))return;if(!handshake_complete&&RetryReady()){handshake_complete=SendHandshake();if(!handshake_complete)return;}if(now-last_specs>=(ulong)SymbolSpecSyncIntervalSeconds*1000){string body=BuildSymbolPayload(),response;if(body!="")HttpPost("/mt5/symbols",body,response);last_specs=now;}if(now-last_quote>=(ulong)QuoteIntervalMs){SendQuotes();last_quote=now;}if(now-last_candle>=(ulong)CandleSyncIntervalSeconds*1000){SendCandles();last_candle=now;}if(now-last_heartbeat>=(ulong)HeartbeatIntervalSeconds*1000){SendHeartbeat();last_heartbeat=now;}if(EnableAccountSync&&now-last_account>=(ulong)AccountSyncIntervalSeconds*1000){SendAccount();last_account=now;}}
void OnDeinit(const int reason){EventKillTimer();BridgeLog("stopped, reason="+IntegerToString(reason));}
