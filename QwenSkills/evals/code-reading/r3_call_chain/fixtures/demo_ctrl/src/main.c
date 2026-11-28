#include "system.h"
#include "sched.h"

static volatile int g_run = 1;

int main(void)
{
    system_init();
    while (g_run) {
        scheduler_tick();
    }
    return 0;
}
