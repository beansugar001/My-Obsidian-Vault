#ifndef F103_POWER16_H
#define F103_POWER16_H
#include "gate.h"
/* Caller owns pins exclusively. PB12 is an active-high switch EN.
   Power-good check must observe the actual downstream supply. */
typedef struct {
    CalibrationPort cal;
    int (*rail_ok)(unsigned on);
    int (*open_session)(void);
    int (*close_session)(void);
} Fixture;
typedef struct {
    int trial_rc;
    unsigned started,attempted,close_error,pin_error,rail_error;
    Result result;
} Run16;
int powered16(const Fixture *, Run16 *);
int en_init_low(void);
int en_write(unsigned on);
int hold_bus_low(void);
void release_bus(void);
#endif
