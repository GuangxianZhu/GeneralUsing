#include "maint.h"
extern "C" {
#include "../valve/valve.h"
}

class Maintenance {
public:
    void flush();
    int count() const { return m_count; }
private:
    int m_count = 0;
};

void Maintenance::flush()
{
    // フラッシング: 給液バルブを開けて流す
    valve_open(VALVE_FILL);
    m_count++;
    valve_close(VALVE_FILL);
}

static Maintenance g_maint;

extern "C" void maint_task(void)
{
    if (g_maint.count() < 3) {
        g_maint.flush();
    }
}
