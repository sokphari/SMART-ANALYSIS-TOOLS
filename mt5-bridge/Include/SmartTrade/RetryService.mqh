#ifndef SMARTTRADE_RETRY_SERVICE_MQH
#define SMARTTRADE_RETRY_SERVICE_MQH
int retry_count=0; ulong retry_after_ms=0;
void RetryReset(){ retry_count=0; retry_after_ms=0; }
void RetrySchedule(){ retry_count++; if(retry_count>=MaximumRetryAttempts){ Print("Bridge retry limit reached; pending quote snapshots may be coalesced. Retrying after cooldown."); retry_count=0; retry_after_ms=GetTickCount64()+60000; return; } int exp=(int)MathMin(retry_count,8); int base=(int)MathMin(60000,500*(1<<exp)); int jitter=(int)(MathRand()%500); retry_after_ms=GetTickCount64()+(ulong)(base+jitter); }
bool RetryReady(){ return GetTickCount64()>=retry_after_ms; }
#endif
