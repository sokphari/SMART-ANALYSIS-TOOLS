#ifndef SMARTTRADE_LOGGER_MQH
#define SMARTTRADE_LOGGER_MQH
void BridgeLog(string message){ if(EnableDebugLogging) Print("SmartTradeBridge: ",message); }
#endif
