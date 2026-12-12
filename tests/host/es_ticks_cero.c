/* H-100, caso negativo: NO debe compilar (ES_TICKS(2) = 0 ticks a 100 Hz). Lo usa CMake. */
#include "es_ticks.h"
TickType_t espera(void) { return ES_TICKS(2); }
