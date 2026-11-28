#include "../src/pump/pump.h"

static void test_pump(void)
{
    pump_start(1);
    pump_stop(1);
}

int main(void)
{
    test_pump();
    return 0;
}
