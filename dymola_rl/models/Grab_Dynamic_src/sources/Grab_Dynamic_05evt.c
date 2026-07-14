/* Events: Sample, Zero Crossings, Relations, Discrete Changes */
#include "Grab_Dynamic_model.h"
#if defined(__cplusplus)
extern "C" {
#endif

/* Initializes the raw time events of the simulation using the now
   calcualted parameters. */
void Grab_Dynamic_function_initSample(DATA *data, threadData_t *threadData)
{
  long i=0;
}

const char *Grab_Dynamic_zeroCrossingDescription(int i, int **out_EquationIndexes)
{
  static const char *res[] = {"h < 0.0",
  "h < (-eps)"};
  static const int occurEqs0[] = {1,34};
  static const int occurEqs1[] = {1,35};
  static const int *occurEqs[] = {occurEqs0,occurEqs1};
  *out_EquationIndexes = (int*) occurEqs[i];
  return res[i];
}

/* forwarded equations */
extern void Grab_Dynamic_eqFunction_28(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_31(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_32(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_33(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_34(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_35(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_41(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_43(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_44(DATA* data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_45(DATA* data, threadData_t *threadData);

int Grab_Dynamic_function_ZeroCrossingsEquations(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  data->simulationInfo->callStatistics.functionZeroCrossingsEquations++;

  Grab_Dynamic_eqFunction_28(data, threadData);

  Grab_Dynamic_eqFunction_31(data, threadData);

  Grab_Dynamic_eqFunction_32(data, threadData);

  Grab_Dynamic_eqFunction_33(data, threadData);

  Grab_Dynamic_eqFunction_34(data, threadData);

  Grab_Dynamic_eqFunction_35(data, threadData);

  Grab_Dynamic_eqFunction_41(data, threadData);

  Grab_Dynamic_eqFunction_43(data, threadData);

  Grab_Dynamic_eqFunction_44(data, threadData);

  Grab_Dynamic_eqFunction_45(data, threadData);
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_function_ZeroCrossings(DATA *data, threadData_t *threadData, double *gout)
{
  TRACE_PUSH
  const int *equationIndexes = NULL;

  modelica_boolean tmp0;
  modelica_real tmp1;
  modelica_real tmp2;
  modelica_boolean tmp3;
  modelica_real tmp4;
  modelica_real tmp5;
  modelica_integer current_index = 0;
  modelica_integer start_index;
  
#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_tick(SIM_TIMER_ZC);
#endif
  data->simulationInfo->callStatistics.functionZeroCrossings++;

  start_index = current_index;
  tmp1 = 1.0;
  tmp2 = 0.0;
  tmp0 = LessZC((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), 0.0, tmp1, tmp2, data->simulationInfo->storedRelations[0]);
  gout[start_index] = (tmp0) ? 1 : -1;
  current_index++;

  start_index = current_index;
  tmp4 = 1.0;
  tmp5 = fabs((data->simulationInfo->realParameter[4] /* eps PARAM */));
  tmp3 = LessZC((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), (-(data->simulationInfo->realParameter[4] /* eps PARAM */)), tmp4, tmp5, data->simulationInfo->storedRelations[1]);
  gout[start_index] = (tmp3) ? 1 : -1;
  current_index++;

#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_accumulate(SIM_TIMER_ZC);
#endif

  TRACE_POP
  return 0;
}

const char *Grab_Dynamic_relationDescription(int i)
{
  const char *res[] = {"h < 0.0",
  "h < (-eps)"};
  return res[i];
}

int Grab_Dynamic_function_updateRelations(DATA *data, threadData_t *threadData, int evalforZeroCross)
{
  TRACE_PUSH
  const int *equationIndexes = NULL;

  modelica_boolean tmp6;
  modelica_real tmp7;
  modelica_real tmp8;
  modelica_boolean tmp9;
  modelica_real tmp10;
  modelica_real tmp11;
  modelica_integer current_index = 0;
  modelica_integer start_index;
  
  if(evalforZeroCross) {
    start_index = current_index;
    tmp7 = 1.0;
    tmp8 = 0.0;
    tmp6 = LessZC((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), 0.0, tmp7, tmp8, data->simulationInfo->storedRelations[0]);
    data->simulationInfo->relations[start_index] = tmp6;
    current_index++;

    start_index = current_index;
    tmp10 = 1.0;
    tmp11 = fabs((data->simulationInfo->realParameter[4] /* eps PARAM */));
    tmp9 = LessZC((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), (-(data->simulationInfo->realParameter[4] /* eps PARAM */)), tmp10, tmp11, data->simulationInfo->storedRelations[1]);
    data->simulationInfo->relations[start_index] = tmp9;
    current_index++;
  } else {
    start_index = current_index;
    data->simulationInfo->relations[start_index] = ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */) < 0.0);
    current_index++;

    start_index = current_index;
    data->simulationInfo->relations[start_index] = ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */) < (-(data->simulationInfo->realParameter[4] /* eps PARAM */)));
    current_index++;
  }
  
  TRACE_POP
  return 0;
}

#if defined(__cplusplus)
}
#endif

