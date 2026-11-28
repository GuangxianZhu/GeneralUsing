#include "valve.h"
#include "../io/io.h"

void valve_open(int id)
{
    io_write(id, 1);
}

void valve_close(int id)
{
    io_write(id, 0);
}

/* メンテ用: 全部開ける */
void valve_open_all(void)
{
    int i;
    for (i = 1; i <= VALVE_MAX; i++) {
        valve_open(i);
    }
}

void valve_close_all(void)
{
    int i;
    for (i = 1; i <= VALVE_MAX; i++) {
        valve_close(i);
    }
}
