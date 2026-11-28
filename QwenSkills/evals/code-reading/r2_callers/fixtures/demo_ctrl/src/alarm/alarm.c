#include "alarm.h"
#include "../comm/comm.h"

void alarm_raise(int code)
{
    comm_send_alarm(code);
}
