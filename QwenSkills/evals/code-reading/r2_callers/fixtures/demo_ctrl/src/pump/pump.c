#include "pump.h"
#include "../io/io.h"

void pump_start(int id)
{
    io_write(100 + id, 1);
}

void pump_stop(int id)
{
    io_write(100 + id, 0);
}
