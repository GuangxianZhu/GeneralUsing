#include "sched.h"
#include "tank/tank.h"
#include "maint/maint.h"

static int s_tick = 0;

void scheduler_tick(void)
{
    s_tick++;
    if (s_tick % 10 == 0) {
        tank_fill(80);
    }
    if (s_tick % 100 == 0) {
        maint_task();
    }
}
