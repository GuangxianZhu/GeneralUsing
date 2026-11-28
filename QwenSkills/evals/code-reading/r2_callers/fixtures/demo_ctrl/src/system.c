#include "system.h"
#include "hw.h"
#include "tank/tank.h"
#include "comm/comm.h"

/* 起動時の初期化順序: HW -> 槽 -> 通信 */
void system_init(void)
{
    hw_init();
    tank_init();
    comm_init();
}

void hw_init(void)
{
    /* nothing */
}
