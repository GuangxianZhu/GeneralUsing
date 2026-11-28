#include "tank.h"
#include "../valve/valve.h"
#include "../pump/pump.h"
#include "../alarm/alarm_def.h"
#include "../alarm/alarm.h"

#define LEVEL_LIMIT 95   /* 液位上限 [%] */

static int s_level = 0;

/* 槽の初期化。ポンプ準備まで行う */
void tank_init(void)
{
    level_sensor_init();
    pump_prepare();
}

static void pump_prepare(void)
{
    valve_close_all();           /* 先に全バルブを閉じる */
    pump_start(PUMP_MAIN);
}

/* 給液。インターロック不成立なら警報を出して戻る */
void tank_fill(int target)
{
    if (!interlock_ok()) {
        alarm_raise(ALM_INTERLOCK);
        return;
    }
    valve_open(VALVE_FILL);
    while (s_level < target) {
        s_level = level_read();
        if (s_level > LEVEL_LIMIT) {
            alarm_raise(ALM_TANK_OVERFLOW);
            break;
        }
    }
    valve_close(VALVE_FILL);
}

/* 排液。注意: valve_open( をここ以外で直接呼ばないこと */
void tank_drain(void)
{
    valve_open(VALVE_DRAIN);
    while (level_read() > 0) {
        ;
    }
    valve_close(VALVE_DRAIN);
}

void level_sensor_init(void) { s_level = 0; }
int level_read(void) { return s_level; }
int interlock_ok(void) { return 1; }
