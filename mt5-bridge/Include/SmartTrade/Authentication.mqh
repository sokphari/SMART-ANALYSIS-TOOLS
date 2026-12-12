#ifndef SMARTTRADE_AUTHENTICATION_MQH
#define SMARTTRADE_AUTHENTICATION_MQH
bool ValidateBridgeConfig(){ if(StringLen(BackendBaseUrl)<10 || StringLen(ConnectionId)!=36 || StringLen(BridgeApiKey)<20){ Print("Configure BackendBaseUrl, ConnectionId and BridgeApiKey."); return false; } if(QuoteIntervalMs<500 || HeartbeatIntervalSeconds<5 || RequestTimeoutMs<500 || RequestTimeoutMs>10000 || HistoricalBarsPerTimeframe<1 || HistoricalBarsPerTimeframe>5000){ Print("Bridge timing or history settings are outside safe bounds."); return false; } return true; }
#endif
