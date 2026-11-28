#include "comm.h"
#include <stdio.h>

static int s_last_code;

void comm_init(void)
{
    s_last_code = 0;
}

void comm_send_alarm(int code)
{
    s_last_code = code;
    printf("alarm %x\n", code);
}

/* 通知用。ログの文言に関数名が出てくるが呼んではいない */
void comm_report(int code)
{
    printf("valve_open failed: %d\n", code);
}

/* コマンド 000 の処理 */
int comm_handler_000(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 1;
    }
    if (sum % 3 == 0) {
        s_last_code = 0;
    }
    return sum & 0xff;
}

/* コマンド 001 の処理 */
int comm_handler_001(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 2;
    }
    if (sum % 4 == 0) {
        s_last_code = 1;
    }
    return sum & 0xff;
}

/* コマンド 002 の処理 */
int comm_handler_002(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 3;
    }
    if (sum % 5 == 0) {
        s_last_code = 2;
    }
    return sum & 0xff;
}

/* コマンド 003 の処理 */
int comm_handler_003(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 4;
    }
    if (sum % 6 == 0) {
        s_last_code = 3;
    }
    return sum & 0xff;
}

/* コマンド 004 の処理 */
int comm_handler_004(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 5;
    }
    if (sum % 7 == 0) {
        s_last_code = 4;
    }
    return sum & 0xff;
}

/* コマンド 005 の処理 */
int comm_handler_005(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 6;
    }
    if (sum % 3 == 0) {
        s_last_code = 5;
    }
    return sum & 0xff;
}

/* コマンド 006 の処理 */
int comm_handler_006(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 7;
    }
    if (sum % 4 == 0) {
        s_last_code = 6;
    }
    return sum & 0xff;
}

/* コマンド 007 の処理 */
int comm_handler_007(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 8;
    }
    if (sum % 5 == 0) {
        s_last_code = 7;
    }
    return sum & 0xff;
}

/* コマンド 008 の処理 */
int comm_handler_008(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 9;
    }
    if (sum % 6 == 0) {
        s_last_code = 8;
    }
    return sum & 0xff;
}

/* コマンド 009 の処理 */
int comm_handler_009(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 10;
    }
    if (sum % 7 == 0) {
        s_last_code = 9;
    }
    return sum & 0xff;
}

/* コマンド 010 の処理 */
int comm_handler_010(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 11;
    }
    if (sum % 3 == 0) {
        s_last_code = 10;
    }
    return sum & 0xff;
}

/* コマンド 011 の処理 */
int comm_handler_011(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 12;
    }
    if (sum % 4 == 0) {
        s_last_code = 11;
    }
    return sum & 0xff;
}

/* コマンド 012 の処理 */
int comm_handler_012(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 13;
    }
    if (sum % 5 == 0) {
        s_last_code = 12;
    }
    return sum & 0xff;
}

/* コマンド 013 の処理 */
int comm_handler_013(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 14;
    }
    if (sum % 6 == 0) {
        s_last_code = 13;
    }
    return sum & 0xff;
}

/* コマンド 014 の処理 */
int comm_handler_014(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 15;
    }
    if (sum % 7 == 0) {
        s_last_code = 14;
    }
    return sum & 0xff;
}

/* コマンド 015 の処理 */
int comm_handler_015(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 16;
    }
    if (sum % 3 == 0) {
        s_last_code = 15;
    }
    return sum & 0xff;
}

/* コマンド 016 の処理 */
int comm_handler_016(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 17;
    }
    if (sum % 4 == 0) {
        s_last_code = 16;
    }
    return sum & 0xff;
}

/* コマンド 017 の処理 */
int comm_handler_017(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 18;
    }
    if (sum % 5 == 0) {
        s_last_code = 17;
    }
    return sum & 0xff;
}

/* コマンド 018 の処理 */
int comm_handler_018(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 19;
    }
    if (sum % 6 == 0) {
        s_last_code = 18;
    }
    return sum & 0xff;
}

/* コマンド 019 の処理 */
int comm_handler_019(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 20;
    }
    if (sum % 7 == 0) {
        s_last_code = 19;
    }
    return sum & 0xff;
}

/* コマンド 020 の処理 */
int comm_handler_020(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 21;
    }
    if (sum % 3 == 0) {
        s_last_code = 20;
    }
    return sum & 0xff;
}

/* コマンド 021 の処理 */
int comm_handler_021(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 22;
    }
    if (sum % 4 == 0) {
        s_last_code = 21;
    }
    return sum & 0xff;
}

/* コマンド 022 の処理 */
int comm_handler_022(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 23;
    }
    if (sum % 5 == 0) {
        s_last_code = 22;
    }
    return sum & 0xff;
}

/* コマンド 023 の処理 */
int comm_handler_023(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 24;
    }
    if (sum % 6 == 0) {
        s_last_code = 23;
    }
    return sum & 0xff;
}

/* コマンド 024 の処理 */
int comm_handler_024(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 25;
    }
    if (sum % 7 == 0) {
        s_last_code = 24;
    }
    return sum & 0xff;
}

/* コマンド 025 の処理 */
int comm_handler_025(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 26;
    }
    if (sum % 3 == 0) {
        s_last_code = 25;
    }
    return sum & 0xff;
}

/* コマンド 026 の処理 */
int comm_handler_026(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 27;
    }
    if (sum % 4 == 0) {
        s_last_code = 26;
    }
    return sum & 0xff;
}

/* コマンド 027 の処理 */
int comm_handler_027(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 28;
    }
    if (sum % 5 == 0) {
        s_last_code = 27;
    }
    return sum & 0xff;
}

/* コマンド 028 の処理 */
int comm_handler_028(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 29;
    }
    if (sum % 6 == 0) {
        s_last_code = 28;
    }
    return sum & 0xff;
}

/* コマンド 029 の処理 */
int comm_handler_029(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 30;
    }
    if (sum % 7 == 0) {
        s_last_code = 29;
    }
    return sum & 0xff;
}

/* コマンド 030 の処理 */
int comm_handler_030(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 31;
    }
    if (sum % 3 == 0) {
        s_last_code = 30;
    }
    return sum & 0xff;
}

/* コマンド 031 の処理 */
int comm_handler_031(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 32;
    }
    if (sum % 4 == 0) {
        s_last_code = 31;
    }
    return sum & 0xff;
}

/* コマンド 032 の処理 */
int comm_handler_032(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 33;
    }
    if (sum % 5 == 0) {
        s_last_code = 32;
    }
    return sum & 0xff;
}

/* コマンド 033 の処理 */
int comm_handler_033(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 34;
    }
    if (sum % 6 == 0) {
        s_last_code = 33;
    }
    return sum & 0xff;
}

/* コマンド 034 の処理 */
int comm_handler_034(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 35;
    }
    if (sum % 7 == 0) {
        s_last_code = 34;
    }
    return sum & 0xff;
}

/* コマンド 035 の処理 */
int comm_handler_035(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 36;
    }
    if (sum % 3 == 0) {
        s_last_code = 35;
    }
    return sum & 0xff;
}

/* コマンド 036 の処理 */
int comm_handler_036(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 37;
    }
    if (sum % 4 == 0) {
        s_last_code = 36;
    }
    return sum & 0xff;
}

/* コマンド 037 の処理 */
int comm_handler_037(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 38;
    }
    if (sum % 5 == 0) {
        s_last_code = 37;
    }
    return sum & 0xff;
}

/* コマンド 038 の処理 */
int comm_handler_038(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 39;
    }
    if (sum % 6 == 0) {
        s_last_code = 38;
    }
    return sum & 0xff;
}

/* コマンド 039 の処理 */
int comm_handler_039(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 40;
    }
    if (sum % 7 == 0) {
        s_last_code = 39;
    }
    return sum & 0xff;
}

/* コマンド 040 の処理 */
int comm_handler_040(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 41;
    }
    if (sum % 3 == 0) {
        s_last_code = 40;
    }
    return sum & 0xff;
}

/* コマンド 041 の処理 */
int comm_handler_041(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 42;
    }
    if (sum % 4 == 0) {
        s_last_code = 41;
    }
    return sum & 0xff;
}

/* コマンド 042 の処理 */
int comm_handler_042(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 43;
    }
    if (sum % 5 == 0) {
        s_last_code = 42;
    }
    return sum & 0xff;
}

/* コマンド 043 の処理 */
int comm_handler_043(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 44;
    }
    if (sum % 6 == 0) {
        s_last_code = 43;
    }
    return sum & 0xff;
}

/* コマンド 044 の処理 */
int comm_handler_044(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 45;
    }
    if (sum % 7 == 0) {
        s_last_code = 44;
    }
    return sum & 0xff;
}

/* コマンド 045 の処理 */
int comm_handler_045(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 46;
    }
    if (sum % 3 == 0) {
        s_last_code = 45;
    }
    return sum & 0xff;
}

/* コマンド 046 の処理 */
int comm_handler_046(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 47;
    }
    if (sum % 4 == 0) {
        s_last_code = 46;
    }
    return sum & 0xff;
}

/* コマンド 047 の処理 */
int comm_handler_047(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 48;
    }
    if (sum % 5 == 0) {
        s_last_code = 47;
    }
    return sum & 0xff;
}

/* コマンド 048 の処理 */
int comm_handler_048(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 49;
    }
    if (sum % 6 == 0) {
        s_last_code = 48;
    }
    return sum & 0xff;
}

/* コマンド 049 の処理 */
int comm_handler_049(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 50;
    }
    if (sum % 7 == 0) {
        s_last_code = 49;
    }
    return sum & 0xff;
}

/* コマンド 050 の処理 */
int comm_handler_050(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 51;
    }
    if (sum % 3 == 0) {
        s_last_code = 50;
    }
    return sum & 0xff;
}

/* コマンド 051 の処理 */
int comm_handler_051(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 52;
    }
    if (sum % 4 == 0) {
        s_last_code = 51;
    }
    return sum & 0xff;
}

/* コマンド 052 の処理 */
int comm_handler_052(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 53;
    }
    if (sum % 5 == 0) {
        s_last_code = 52;
    }
    return sum & 0xff;
}

/* コマンド 053 の処理 */
int comm_handler_053(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 54;
    }
    if (sum % 6 == 0) {
        s_last_code = 53;
    }
    return sum & 0xff;
}

/* コマンド 054 の処理 */
int comm_handler_054(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 55;
    }
    if (sum % 7 == 0) {
        s_last_code = 54;
    }
    return sum & 0xff;
}

/* コマンド 055 の処理 */
int comm_handler_055(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 56;
    }
    if (sum % 3 == 0) {
        s_last_code = 55;
    }
    return sum & 0xff;
}

/* コマンド 056 の処理 */
int comm_handler_056(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 57;
    }
    if (sum % 4 == 0) {
        s_last_code = 56;
    }
    return sum & 0xff;
}

/* コマンド 057 の処理 */
int comm_handler_057(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 58;
    }
    if (sum % 5 == 0) {
        s_last_code = 57;
    }
    return sum & 0xff;
}

/* コマンド 058 の処理 */
int comm_handler_058(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 59;
    }
    if (sum % 6 == 0) {
        s_last_code = 58;
    }
    return sum & 0xff;
}

/* コマンド 059 の処理 */
int comm_handler_059(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 60;
    }
    if (sum % 7 == 0) {
        s_last_code = 59;
    }
    return sum & 0xff;
}

/* コマンド 060 の処理 */
int comm_handler_060(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 61;
    }
    if (sum % 3 == 0) {
        s_last_code = 60;
    }
    return sum & 0xff;
}

/* コマンド 061 の処理 */
int comm_handler_061(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 62;
    }
    if (sum % 4 == 0) {
        s_last_code = 61;
    }
    return sum & 0xff;
}

/* コマンド 062 の処理 */
int comm_handler_062(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 63;
    }
    if (sum % 5 == 0) {
        s_last_code = 62;
    }
    return sum & 0xff;
}

/* コマンド 063 の処理 */
int comm_handler_063(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 64;
    }
    if (sum % 6 == 0) {
        s_last_code = 63;
    }
    return sum & 0xff;
}

/* コマンド 064 の処理 */
int comm_handler_064(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 65;
    }
    if (sum % 7 == 0) {
        s_last_code = 64;
    }
    return sum & 0xff;
}

/* コマンド 065 の処理 */
int comm_handler_065(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 66;
    }
    if (sum % 3 == 0) {
        s_last_code = 65;
    }
    return sum & 0xff;
}

/* コマンド 066 の処理 */
int comm_handler_066(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 67;
    }
    if (sum % 4 == 0) {
        s_last_code = 66;
    }
    return sum & 0xff;
}

/* コマンド 067 の処理 */
int comm_handler_067(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 68;
    }
    if (sum % 5 == 0) {
        s_last_code = 67;
    }
    return sum & 0xff;
}

/* コマンド 068 の処理 */
int comm_handler_068(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 69;
    }
    if (sum % 6 == 0) {
        s_last_code = 68;
    }
    return sum & 0xff;
}

/* コマンド 069 の処理 */
int comm_handler_069(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 70;
    }
    if (sum % 7 == 0) {
        s_last_code = 69;
    }
    return sum & 0xff;
}

/* コマンド 070 の処理 */
int comm_handler_070(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 71;
    }
    if (sum % 3 == 0) {
        s_last_code = 70;
    }
    return sum & 0xff;
}

/* コマンド 071 の処理 */
int comm_handler_071(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 72;
    }
    if (sum % 4 == 0) {
        s_last_code = 71;
    }
    return sum & 0xff;
}

/* コマンド 072 の処理 */
int comm_handler_072(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 73;
    }
    if (sum % 5 == 0) {
        s_last_code = 72;
    }
    return sum & 0xff;
}

/* コマンド 073 の処理 */
int comm_handler_073(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 74;
    }
    if (sum % 6 == 0) {
        s_last_code = 73;
    }
    return sum & 0xff;
}

/* コマンド 074 の処理 */
int comm_handler_074(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 75;
    }
    if (sum % 7 == 0) {
        s_last_code = 74;
    }
    return sum & 0xff;
}

/* コマンド 075 の処理 */
int comm_handler_075(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 76;
    }
    if (sum % 3 == 0) {
        s_last_code = 75;
    }
    return sum & 0xff;
}

/* コマンド 076 の処理 */
int comm_handler_076(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 77;
    }
    if (sum % 4 == 0) {
        s_last_code = 76;
    }
    return sum & 0xff;
}

/* コマンド 077 の処理 */
int comm_handler_077(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 78;
    }
    if (sum % 5 == 0) {
        s_last_code = 77;
    }
    return sum & 0xff;
}

/* コマンド 078 の処理 */
int comm_handler_078(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 79;
    }
    if (sum % 6 == 0) {
        s_last_code = 78;
    }
    return sum & 0xff;
}

/* コマンド 079 の処理 */
int comm_handler_079(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 80;
    }
    if (sum % 7 == 0) {
        s_last_code = 79;
    }
    return sum & 0xff;
}

/* コマンド 080 の処理 */
int comm_handler_080(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 81;
    }
    if (sum % 3 == 0) {
        s_last_code = 80;
    }
    return sum & 0xff;
}

/* コマンド 081 の処理 */
int comm_handler_081(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 82;
    }
    if (sum % 4 == 0) {
        s_last_code = 81;
    }
    return sum & 0xff;
}

/* コマンド 082 の処理 */
int comm_handler_082(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 83;
    }
    if (sum % 5 == 0) {
        s_last_code = 82;
    }
    return sum & 0xff;
}

/* コマンド 083 の処理 */
int comm_handler_083(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 84;
    }
    if (sum % 6 == 0) {
        s_last_code = 83;
    }
    return sum & 0xff;
}

/* コマンド 084 の処理 */
int comm_handler_084(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 85;
    }
    if (sum % 7 == 0) {
        s_last_code = 84;
    }
    return sum & 0xff;
}

/* コマンド 085 の処理 */
int comm_handler_085(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 86;
    }
    if (sum % 3 == 0) {
        s_last_code = 85;
    }
    return sum & 0xff;
}

/* コマンド 086 の処理 */
int comm_handler_086(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 87;
    }
    if (sum % 4 == 0) {
        s_last_code = 86;
    }
    return sum & 0xff;
}

/* コマンド 087 の処理 */
int comm_handler_087(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 88;
    }
    if (sum % 5 == 0) {
        s_last_code = 87;
    }
    return sum & 0xff;
}

/* コマンド 088 の処理 */
int comm_handler_088(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 89;
    }
    if (sum % 6 == 0) {
        s_last_code = 88;
    }
    return sum & 0xff;
}

/* コマンド 089 の処理 */
int comm_handler_089(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 90;
    }
    if (sum % 7 == 0) {
        s_last_code = 89;
    }
    return sum & 0xff;
}

/* コマンド 090 の処理 */
int comm_handler_090(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 91;
    }
    if (sum % 3 == 0) {
        s_last_code = 90;
    }
    return sum & 0xff;
}

/* コマンド 091 の処理 */
int comm_handler_091(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 92;
    }
    if (sum % 4 == 0) {
        s_last_code = 91;
    }
    return sum & 0xff;
}

/* コマンド 092 の処理 */
int comm_handler_092(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 93;
    }
    if (sum % 5 == 0) {
        s_last_code = 92;
    }
    return sum & 0xff;
}

/* コマンド 093 の処理 */
int comm_handler_093(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 94;
    }
    if (sum % 6 == 0) {
        s_last_code = 93;
    }
    return sum & 0xff;
}

/* コマンド 094 の処理 */
int comm_handler_094(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 95;
    }
    if (sum % 7 == 0) {
        s_last_code = 94;
    }
    return sum & 0xff;
}

/* コマンド 095 の処理 */
int comm_handler_095(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 96;
    }
    if (sum % 3 == 0) {
        s_last_code = 95;
    }
    return sum & 0xff;
}

/* コマンド 096 の処理 */
int comm_handler_096(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 97;
    }
    if (sum % 4 == 0) {
        s_last_code = 96;
    }
    return sum & 0xff;
}

/* コマンド 097 の処理 */
int comm_handler_097(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 98;
    }
    if (sum % 5 == 0) {
        s_last_code = 97;
    }
    return sum & 0xff;
}

/* コマンド 098 の処理 */
int comm_handler_098(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 99;
    }
    if (sum % 6 == 0) {
        s_last_code = 98;
    }
    return sum & 0xff;
}

/* コマンド 099 の処理 */
int comm_handler_099(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 100;
    }
    if (sum % 7 == 0) {
        s_last_code = 99;
    }
    return sum & 0xff;
}

/* コマンド 100 の処理 */
int comm_handler_100(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 101;
    }
    if (sum % 3 == 0) {
        s_last_code = 100;
    }
    return sum & 0xff;
}

/* コマンド 101 の処理 */
int comm_handler_101(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 102;
    }
    if (sum % 4 == 0) {
        s_last_code = 101;
    }
    return sum & 0xff;
}

/* コマンド 102 の処理 */
int comm_handler_102(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 103;
    }
    if (sum % 5 == 0) {
        s_last_code = 102;
    }
    return sum & 0xff;
}

/* コマンド 103 の処理 */
int comm_handler_103(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 104;
    }
    if (sum % 6 == 0) {
        s_last_code = 103;
    }
    return sum & 0xff;
}

/* コマンド 104 の処理 */
int comm_handler_104(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 105;
    }
    if (sum % 7 == 0) {
        s_last_code = 104;
    }
    return sum & 0xff;
}

/* コマンド 105 の処理 */
int comm_handler_105(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 106;
    }
    if (sum % 3 == 0) {
        s_last_code = 105;
    }
    return sum & 0xff;
}

/* コマンド 106 の処理 */
int comm_handler_106(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 107;
    }
    if (sum % 4 == 0) {
        s_last_code = 106;
    }
    return sum & 0xff;
}

/* コマンド 107 の処理 */
int comm_handler_107(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 108;
    }
    if (sum % 5 == 0) {
        s_last_code = 107;
    }
    return sum & 0xff;
}

/* コマンド 108 の処理 */
int comm_handler_108(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 109;
    }
    if (sum % 6 == 0) {
        s_last_code = 108;
    }
    return sum & 0xff;
}

/* コマンド 109 の処理 */
int comm_handler_109(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 110;
    }
    if (sum % 7 == 0) {
        s_last_code = 109;
    }
    return sum & 0xff;
}

/* コマンド 110 の処理 */
int comm_handler_110(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 111;
    }
    if (sum % 3 == 0) {
        s_last_code = 110;
    }
    return sum & 0xff;
}

/* コマンド 111 の処理 */
int comm_handler_111(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 112;
    }
    if (sum % 4 == 0) {
        s_last_code = 111;
    }
    return sum & 0xff;
}

/* コマンド 112 の処理 */
int comm_handler_112(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 113;
    }
    if (sum % 5 == 0) {
        s_last_code = 112;
    }
    return sum & 0xff;
}

/* コマンド 113 の処理 */
int comm_handler_113(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 114;
    }
    if (sum % 6 == 0) {
        s_last_code = 113;
    }
    return sum & 0xff;
}

/* コマンド 114 の処理 */
int comm_handler_114(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 115;
    }
    if (sum % 7 == 0) {
        s_last_code = 114;
    }
    return sum & 0xff;
}

/* コマンド 115 の処理 */
int comm_handler_115(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 116;
    }
    if (sum % 3 == 0) {
        s_last_code = 115;
    }
    return sum & 0xff;
}

/* コマンド 116 の処理 */
int comm_handler_116(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 117;
    }
    if (sum % 4 == 0) {
        s_last_code = 116;
    }
    return sum & 0xff;
}

/* コマンド 117 の処理 */
int comm_handler_117(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 118;
    }
    if (sum % 5 == 0) {
        s_last_code = 117;
    }
    return sum & 0xff;
}

/* コマンド 118 の処理 */
int comm_handler_118(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 119;
    }
    if (sum % 6 == 0) {
        s_last_code = 118;
    }
    return sum & 0xff;
}

/* コマンド 119 の処理 */
int comm_handler_119(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 120;
    }
    if (sum % 7 == 0) {
        s_last_code = 119;
    }
    return sum & 0xff;
}

/* コマンド 120 の処理 */
int comm_handler_120(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 121;
    }
    if (sum % 3 == 0) {
        s_last_code = 120;
    }
    return sum & 0xff;
}

/* コマンド 121 の処理 */
int comm_handler_121(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 122;
    }
    if (sum % 4 == 0) {
        s_last_code = 121;
    }
    return sum & 0xff;
}

/* コマンド 122 の処理 */
int comm_handler_122(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 123;
    }
    if (sum % 5 == 0) {
        s_last_code = 122;
    }
    return sum & 0xff;
}

/* コマンド 123 の処理 */
int comm_handler_123(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 124;
    }
    if (sum % 6 == 0) {
        s_last_code = 123;
    }
    return sum & 0xff;
}

/* コマンド 124 の処理 */
int comm_handler_124(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 125;
    }
    if (sum % 7 == 0) {
        s_last_code = 124;
    }
    return sum & 0xff;
}

/* コマンド 125 の処理 */
int comm_handler_125(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 126;
    }
    if (sum % 3 == 0) {
        s_last_code = 125;
    }
    return sum & 0xff;
}

/* コマンド 126 の処理 */
int comm_handler_126(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 127;
    }
    if (sum % 4 == 0) {
        s_last_code = 126;
    }
    return sum & 0xff;
}

/* コマンド 127 の処理 */
int comm_handler_127(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 128;
    }
    if (sum % 5 == 0) {
        s_last_code = 127;
    }
    return sum & 0xff;
}

/* コマンド 128 の処理 */
int comm_handler_128(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 129;
    }
    if (sum % 6 == 0) {
        s_last_code = 128;
    }
    return sum & 0xff;
}

/* コマンド 129 の処理 */
int comm_handler_129(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 130;
    }
    if (sum % 7 == 0) {
        s_last_code = 129;
    }
    return sum & 0xff;
}

/* コマンド 130 の処理 */
int comm_handler_130(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 131;
    }
    if (sum % 3 == 0) {
        s_last_code = 130;
    }
    return sum & 0xff;
}

/* コマンド 131 の処理 */
int comm_handler_131(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 132;
    }
    if (sum % 4 == 0) {
        s_last_code = 131;
    }
    return sum & 0xff;
}

/* コマンド 132 の処理 */
int comm_handler_132(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 133;
    }
    if (sum % 5 == 0) {
        s_last_code = 132;
    }
    return sum & 0xff;
}

/* コマンド 133 の処理 */
int comm_handler_133(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 134;
    }
    if (sum % 6 == 0) {
        s_last_code = 133;
    }
    return sum & 0xff;
}

/* コマンド 134 の処理 */
int comm_handler_134(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 135;
    }
    if (sum % 7 == 0) {
        s_last_code = 134;
    }
    return sum & 0xff;
}

/* コマンド 135 の処理 */
int comm_handler_135(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 136;
    }
    if (sum % 3 == 0) {
        s_last_code = 135;
    }
    return sum & 0xff;
}

/* コマンド 136 の処理 */
int comm_handler_136(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 137;
    }
    if (sum % 4 == 0) {
        s_last_code = 136;
    }
    return sum & 0xff;
}

/* コマンド 137 の処理 */
int comm_handler_137(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 138;
    }
    if (sum % 5 == 0) {
        s_last_code = 137;
    }
    return sum & 0xff;
}

/* コマンド 138 の処理 */
int comm_handler_138(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 139;
    }
    if (sum % 6 == 0) {
        s_last_code = 138;
    }
    return sum & 0xff;
}

/* コマンド 139 の処理 */
int comm_handler_139(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 140;
    }
    if (sum % 7 == 0) {
        s_last_code = 139;
    }
    return sum & 0xff;
}

/* コマンド 140 の処理 */
int comm_handler_140(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 141;
    }
    if (sum % 3 == 0) {
        s_last_code = 140;
    }
    return sum & 0xff;
}

/* コマンド 141 の処理 */
int comm_handler_141(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 142;
    }
    if (sum % 4 == 0) {
        s_last_code = 141;
    }
    return sum & 0xff;
}

/* コマンド 142 の処理 */
int comm_handler_142(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 143;
    }
    if (sum % 5 == 0) {
        s_last_code = 142;
    }
    return sum & 0xff;
}

/* コマンド 143 の処理 */
int comm_handler_143(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 5) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 144;
    }
    if (sum % 6 == 0) {
        s_last_code = 143;
    }
    return sum & 0xff;
}

/* コマンド 144 の処理 */
int comm_handler_144(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 6) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 145;
    }
    if (sum % 7 == 0) {
        s_last_code = 144;
    }
    return sum & 0xff;
}

/* コマンド 145 の処理 */
int comm_handler_145(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 7) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 146;
    }
    if (sum % 3 == 0) {
        s_last_code = 145;
    }
    return sum & 0xff;
}

/* コマンド 146 の処理 */
int comm_handler_146(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 8) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 147;
    }
    if (sum % 4 == 0) {
        s_last_code = 146;
    }
    return sum & 0xff;
}

/* コマンド 147 の処理 */
int comm_handler_147(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 2) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 148;
    }
    if (sum % 5 == 0) {
        s_last_code = 147;
    }
    return sum & 0xff;
}

/* コマンド 148 の処理 */
int comm_handler_148(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 3) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 149;
    }
    if (sum % 6 == 0) {
        s_last_code = 148;
    }
    return sum & 0xff;
}

/* コマンド 149 の処理 */
int comm_handler_149(const unsigned char *buf, int len)
{
    int sum = 0;
    int k;
    if (len < 4) {
        return -1;
    }
    for (k = 0; k < len; k++) {
        sum += buf[k] * 150;
    }
    if (sum % 7 == 0) {
        s_last_code = 149;
    }
    return sum & 0xff;
}
