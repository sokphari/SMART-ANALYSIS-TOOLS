#ifndef SMARTTRADE_CANDLE_SERVICE_MQH
#define SMARTTRADE_CANDLE_SERVICE_MQH
#include "TickService.mqh"
int candle_pair_cursor=0;
int candle_offsets[];
bool candle_initial_done[];
string BuildCandlePayload(){
 string items="";
 int symbols=ArraySize(configured_symbols),periods=ArraySize(configured_periods),pairs=symbols*periods;
 if(pairs<1)return "";
 if(ArraySize(candle_offsets)!=pairs){ArrayResize(candle_offsets,pairs);ArrayResize(candle_initial_done,pairs);}
 // One symbol/timeframe per request keeps the server batch cap and event workload bounded.
 int symbol_index=candle_pair_cursor/periods, period_index=candle_pair_cursor%periods;
 MqlRates rates[]; ArraySetAsSeries(rates,false);
 int history_offset=candle_initial_done[candle_pair_cursor]?0:candle_offsets[candle_pair_cursor];
 int limit=candle_initial_done[candle_pair_cursor]?2:(int)MathMin(HistoricalBarsPerTimeframe,500);
 int copied=CopyRates(configured_symbols[symbol_index],configured_periods[period_index],history_offset,limit,rates);
 if(copied<=0){if(history_offset>0){candle_offsets[candle_pair_cursor]=0;candle_initial_done[candle_pair_cursor]=true;}candle_pair_cursor=(candle_pair_cursor+1)%pairs;return "";}
 int available=(int)MathMax(0,Bars(configured_symbols[symbol_index],configured_periods[period_index]));
 int synchronized=(int)MathMin(HistoricalBarsPerTimeframe,history_offset+copied);
 if(candle_initial_done[candle_pair_cursor])synchronized=(int)MathMin(HistoricalBarsPerTimeframe,available);
 string sync_status=(available<HistoricalBarsPerTimeframe && synchronized>=available)?"PARTIAL":(synchronized>=HistoricalBarsPerTimeframe?"COMPLETED":"SYNCING");
 for(int i=0;i<copied;i++){
  if(items!="")items+=",";
  bool current_forming=(history_offset==0 && i==copied-1);
  items+="{\"symbol\":"+JsonQuote(configured_symbols[symbol_index])+
   ",\"timeframe\":"+JsonQuote(configured_period_names[period_index])+
   ",\"broker_open_time\":"+JsonQuote(BrokerDateTime(rates[i].time))+
   ",\"timestamp_quality\":\"broker_time_unverified\",\"open\":"+JsonNumber(rates[i].open,10)+
   ",\"high\":"+JsonNumber(rates[i].high,10)+",\"low\":"+JsonNumber(rates[i].low,10)+
   ",\"close\":"+JsonNumber(rates[i].close,10)+",\"tick_volume\":"+IntegerToString((long)rates[i].tick_volume)+
   ",\"real_volume\":"+IntegerToString((long)rates[i].real_volume)+",\"spread\":"+IntegerToString((long)rates[i].spread)+
   ",\"is_complete\":"+(current_forming?"false":"true")+",\"observed_at\":"+JsonQuote(IsoUtc(TimeGMT()))+"}";
 }
 if(!candle_initial_done[candle_pair_cursor]){
  if(synchronized>=HistoricalBarsPerTimeframe || synchronized>=available){candle_initial_done[candle_pair_cursor]=true;candle_offsets[candle_pair_cursor]=0;}
  else candle_offsets[candle_pair_cursor]=history_offset+copied;
 }
 candle_pair_cursor=(candle_pair_cursor+1)%pairs;
 string progress="[{\"symbol\":"+JsonQuote(configured_symbols[symbol_index])+",\"timeframe\":"+JsonQuote(configured_period_names[period_index])+",\"status\":"+JsonQuote(sync_status)+",\"available_count\":"+IntegerToString(available)+",\"synchronized_count\":"+IntegerToString(synchronized)+",\"target_count\":"+IntegerToString(HistoricalBarsPerTimeframe)+"}]";
 return "{\"schema_version\":1,\"connection_id\":"+JsonQuote(ConnectionId)+",\"event_id\":"+JsonQuote(NewEventId())+",\"candles\":["+items+"],\"sync_progress\":"+progress+"}";
}
bool SendCandles(){string body=BuildCandlePayload(),response;if(body=="")return false;return HttpPost("/mt5/candles",body,response);}
#endif
