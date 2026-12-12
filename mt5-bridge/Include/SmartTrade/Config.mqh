#ifndef SMARTTRADE_CONFIG_MQH
#define SMARTTRADE_CONFIG_MQH
input string BackendBaseUrl="http://localhost:8080/api/v1";
input string ConnectionId="";
input string BridgeApiKey="";
input string Symbols="XAUUSDc";
input string Timeframes="M15,H1,H4";
input int QuoteIntervalMs=1000;
input int HeartbeatIntervalSeconds=10;
input int HistoricalBarsPerTimeframe=1000;
input int CandleSyncIntervalSeconds=5;
input int SymbolSpecSyncIntervalSeconds=300;
input int AccountSyncIntervalSeconds=30;
input int RequestTimeoutMs=3000;
input int MaximumRetryAttempts=8;
input bool EnableAccountSync=false;
input bool EnableDebugLogging=false;
#endif
