#ifndef SMARTTRADE_SYNC_SERVICE_MQH
#define SMARTTRADE_SYNC_SERVICE_MQH
#include "HttpClient.mqh"
string configured_symbols[]; ENUM_TIMEFRAMES configured_periods[]; string configured_period_names[];
int SplitSymbols(){ return StringSplit(Symbols,',',configured_symbols); }
string TimeframeName(ENUM_TIMEFRAMES timeframe){ switch(timeframe){case PERIOD_M1:return "M1";case PERIOD_M5:return "M5";case PERIOD_M15:return "M15";case PERIOD_M30:return "M30";case PERIOD_H1:return "H1";case PERIOD_H4:return "H4";case PERIOD_D1:return "D1";} return ""; }
ENUM_TIMEFRAMES ParseTimeframe(string value){ if(value=="M1")return PERIOD_M1;if(value=="M5")return PERIOD_M5;if(value=="M15")return PERIOD_M15;if(value=="M30")return PERIOD_M30;if(value=="H1")return PERIOD_H1;if(value=="H4")return PERIOD_H4;if(value=="D1")return PERIOD_D1;return PERIOD_CURRENT; }
int SplitPeriods(){ string names[]; int n=StringSplit(Timeframes,',',names); ArrayResize(configured_periods,0); ArrayResize(configured_period_names,0); for(int i=0;i<n;i++){ StringTrimLeft(names[i]);StringTrimRight(names[i]); ENUM_TIMEFRAMES p=ParseTimeframe(names[i]); if(p==PERIOD_CURRENT)continue; int at=ArraySize(configured_periods);ArrayResize(configured_periods,at+1);ArrayResize(configured_period_names,at+1);configured_periods[at]=p;configured_period_names[at]=names[i]; } return ArraySize(configured_periods); }
bool SelectConfiguredSymbols(){ int n=SplitSymbols(); if(n<1)return false; for(int i=0;i<n;i++){StringTrimLeft(configured_symbols[i]);StringTrimRight(configured_symbols[i]);if(configured_symbols[i]==""||!SymbolSelect(configured_symbols[i],true)){Print("Unable to select configured symbol: ",configured_symbols[i]);return false;}} return SplitPeriods()>0; }
#endif
