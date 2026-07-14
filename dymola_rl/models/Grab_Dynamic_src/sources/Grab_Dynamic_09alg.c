/* Algebraic */
#include "Grab_Dynamic_model.h"

#ifdef __cplusplus
extern "C" {
#endif

/* forwarded equations */
extern void Grab_Dynamic_eqFunction_29(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_30(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_37(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_39(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_42(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_46(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_47(DATA* data, threadData_t *threadData);

static void functionAlg_system0(DATA *data, threadData_t *threadData)
{
  int id;

  static void (*const eqFunctions[7])(DATA*, threadData_t*) = {
    Grab_Dynamic_eqFunction_29,
    Grab_Dynamic_eqFunction_30,
    Grab_Dynamic_eqFunction_37,
    Grab_Dynamic_eqFunction_39,
    Grab_Dynamic_eqFunction_42,
    Grab_Dynamic_eqFunction_46,
    Grab_Dynamic_eqFunction_47
  };
  
  static const int eqIndices[7] = {
    29,
    30,
    37,
    39,
    42,
    46,
    47
  };
  
  for (id = 0; id < 7; id++) {
    eqFunctions[id](data, threadData);
    threadData->lastEquationSolved = eqIndices[id];
  }
}
/* for continuous time variables */
int Grab_Dynamic_functionAlgebraics(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_tick(SIM_TIMER_ALGEBRAICS);
#endif
  data->simulationInfo->callStatistics.functionAlgebraics++;

  Grab_Dynamic_function_savePreSynchronous(data, threadData);
  
  functionAlg_system0(data, threadData);

#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_accumulate(SIM_TIMER_ALGEBRAICS);
#endif

  TRACE_POP
  return 0;
}

#ifdef __cplusplus
}
#endif
