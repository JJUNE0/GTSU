/* Main Simulation File */

#if defined(__cplusplus)
extern "C" {
#endif

#include "Grab_Dynamic_model.h"
#include "simulation/solver/events.h"



/* dummy VARINFO and FILEINFO */
const VAR_INFO dummyVAR_INFO = omc_dummyVarInfo;

int Grab_Dynamic_input_function(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[12]] /* at variable */) = data->simulationInfo->inputVars[0];
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[13]] /* dL variable */) = data->simulationInfo->inputVars[1];
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[14]] /* fd variable */) = data->simulationInfo->inputVars[2];
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */) = data->simulationInfo->inputVars[3];
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_input_function_init(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  data->simulationInfo->inputVars[0] = data->modelData->realVarsData[12].attribute.start;
  data->simulationInfo->inputVars[1] = data->modelData->realVarsData[13].attribute.start;
  data->simulationInfo->inputVars[2] = data->modelData->realVarsData[14].attribute.start;
  data->simulationInfo->inputVars[3] = data->modelData->realVarsData[18].attribute.start;
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_input_function_updateStartValues(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  data->modelData->realVarsData[12].attribute.start = data->simulationInfo->inputVars[0];
  data->modelData->realVarsData[13].attribute.start = data->simulationInfo->inputVars[1];
  data->modelData->realVarsData[14].attribute.start = data->simulationInfo->inputVars[2];
  data->modelData->realVarsData[18].attribute.start = data->simulationInfo->inputVars[3];
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_inputNames(DATA *data, char ** names){
  TRACE_PUSH

  names[0] = (char *) data->modelData->realVarsData[12].info.name;
  names[1] = (char *) data->modelData->realVarsData[13].info.name;
  names[2] = (char *) data->modelData->realVarsData[14].info.name;
  names[3] = (char *) data->modelData->realVarsData[18].info.name;
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_data_function(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  TRACE_POP
  return 0;
}

int Grab_Dynamic_dataReconciliationInputNames(DATA *data, char ** names){
  TRACE_PUSH

  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_dataReconciliationUnmeasuredVariables(DATA *data, char ** names)
{
  TRACE_PUSH

  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_output_function(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  data->simulationInfo->outputVars[0] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[17]] /* theta variable */);
  data->simulationInfo->outputVars[1] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[19]] /* xg variable */);
  data->simulationInfo->outputVars[2] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[24]] /* xg_final DISCRETE */);
  data->simulationInfo->outputVars[3] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[20]] /* xt variable */);
  data->simulationInfo->outputVars[4] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[21]] /* yg variable */);
  data->simulationInfo->outputVars[5] = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[25]] /* yg_final DISCRETE */);
  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_setc_function(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  
  TRACE_POP
  return 0;
}

int Grab_Dynamic_setb_function(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  
  TRACE_POP
  return 0;
}


/*
equation index: 27
type: SIMPLE_ASSIGN
$DER.$outputAlias_xt = vt
*/
void Grab_Dynamic_eqFunction_27(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,27};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[5]] /* der($outputAlias_xt) STATE_DER */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */);
  TRACE_POP
}
/*
equation index: 28
type: SIMPLE_ASSIGN
$DER.$outputAlias_theta = omega
*/
void Grab_Dynamic_eqFunction_28(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,28};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[4]] /* der($outputAlias_theta) STATE_DER */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */);
  TRACE_POP
}
/*
equation index: 29
type: SIMPLE_ASSIGN
xt = $outputAlias_xt
*/
void Grab_Dynamic_eqFunction_29(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,29};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[20]] /* xt variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[1]] /* $outputAlias_xt STATE(1) */);
  TRACE_POP
}
/*
equation index: 30
type: SIMPLE_ASSIGN
theta = $outputAlias_theta
*/
void Grab_Dynamic_eqFunction_30(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,30};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[17]] /* theta variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */);
  TRACE_POP
}
/*
equation index: 31
type: SIMPLE_ASSIGN
$cse2 = cos($outputAlias_theta)
*/
void Grab_Dynamic_eqFunction_31(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,31};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */) = cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  TRACE_POP
}
/*
equation index: 32
type: SIMPLE_ASSIGN
$outputAlias_yg = (-L) * $cse2
*/
void Grab_Dynamic_eqFunction_32(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,32};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[11]] /* $outputAlias_yg variable */) = ((-(data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */))) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */));
  TRACE_POP
}
/*
equation index: 33
type: SIMPLE_ASSIGN
h = if L0 < abs(target_y) then $outputAlias_yg - target_y else target_y - $outputAlias_yg
*/
void Grab_Dynamic_eqFunction_33(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,33};
  modelica_boolean tmp0;
  tmp0 = Less((data->simulationInfo->realParameter[0] /* L0 PARAM */),fabs((data->simulationInfo->realParameter[9] /* target_y PARAM */)));
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */) = (tmp0?(data->localData[0]->realVars[data->simulationInfo->realVarsIndex[11]] /* $outputAlias_yg variable */) - (data->simulationInfo->realParameter[9] /* target_y PARAM */):(data->simulationInfo->realParameter[9] /* target_y PARAM */) - (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[11]] /* $outputAlias_yg variable */));
  TRACE_POP
}
/*
equation index: 34
type: SIMPLE_ASSIGN
$whenCondition1 = h < 0.0
*/
void Grab_Dynamic_eqFunction_34(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,34};
  modelica_boolean tmp1;
  modelica_real tmp2;
  modelica_real tmp3;
  tmp2 = 1.0;
  tmp3 = 0.0;
  relationhysteresis(data, &tmp1, (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), 0.0, tmp2, tmp3, 0, Less, LessZC);
  (data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[0]] /* $whenCondition1 DISCRETE */) = tmp1;
  TRACE_POP
}
/*
equation index: 35
type: SIMPLE_ASSIGN
$whenCondition2 = h < (-eps)
*/
void Grab_Dynamic_eqFunction_35(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,35};
  modelica_boolean tmp4;
  modelica_real tmp5;
  modelica_real tmp6;
  tmp5 = 1.0;
  tmp6 = fabs((data->simulationInfo->realParameter[4] /* eps PARAM */));
  relationhysteresis(data, &tmp4, (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */), (-(data->simulationInfo->realParameter[4] /* eps PARAM */)), tmp5, tmp6, 1, Less, LessZC);
  (data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[1]] /* $whenCondition2 DISCRETE */) = tmp4;
  TRACE_POP
}
/*
equation index: 36
type: WHEN

when {$whenCondition2, $whenCondition1} then
  $outputAlias_xg_final = pre($outputAlias_xg);
end when;
*/
void Grab_Dynamic_eqFunction_36(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,36};
  if(((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[1]] /* $whenCondition2 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[1] /* $whenCondition2 DISCRETE */) /* edge */) || ((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[0]] /* $whenCondition1 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[0] /* $whenCondition1 DISCRETE */) /* edge */))
  {
    (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[22]] /* $outputAlias_xg_final DISCRETE */) = (data->simulationInfo->realVarsPre[10] /* $outputAlias_xg variable */);
  }
  TRACE_POP
}
/*
equation index: 37
type: SIMPLE_ASSIGN
xg_final = $outputAlias_xg_final
*/
void Grab_Dynamic_eqFunction_37(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,37};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[24]] /* xg_final DISCRETE */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[22]] /* $outputAlias_xg_final DISCRETE */);
  TRACE_POP
}
/*
equation index: 38
type: WHEN

when {$whenCondition2, $whenCondition1} then
  $outputAlias_yg_final = pre($outputAlias_yg);
end when;
*/
void Grab_Dynamic_eqFunction_38(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,38};
  if(((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[1]] /* $whenCondition2 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[1] /* $whenCondition2 DISCRETE */) /* edge */) || ((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[0]] /* $whenCondition1 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[0] /* $whenCondition1 DISCRETE */) /* edge */))
  {
    (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[23]] /* $outputAlias_yg_final DISCRETE */) = (data->simulationInfo->realVarsPre[11] /* $outputAlias_yg variable */);
  }
  TRACE_POP
}
/*
equation index: 39
type: SIMPLE_ASSIGN
yg_final = $outputAlias_yg_final
*/
void Grab_Dynamic_eqFunction_39(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,39};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[25]] /* yg_final DISCRETE */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[23]] /* $outputAlias_yg_final DISCRETE */);
  TRACE_POP
}
/*
equation index: 40
type: WHEN

when {$whenCondition2, $whenCondition1} then
  done = h < (-eps);
end when;
*/
void Grab_Dynamic_eqFunction_40(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,40};
  modelica_boolean tmp7;
  if(((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[1]] /* $whenCondition2 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[1] /* $whenCondition2 DISCRETE */) /* edge */) || ((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[0]] /* $whenCondition1 DISCRETE */) && !(data->simulationInfo->booleanVarsPre[0] /* $whenCondition1 DISCRETE */) /* edge */))
  {
    tmp7 = Less((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[16]] /* h variable */),(-(data->simulationInfo->realParameter[4] /* eps PARAM */)));
    (data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[2]] /* done DISCRETE */) = tmp7;
  }
  TRACE_POP
}
/*
equation index: 41
type: SIMPLE_ASSIGN
$DER.L = if done then 0.0 else dL
*/
void Grab_Dynamic_eqFunction_41(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,41};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[6]] /* der(L) STATE_DER */) = ((data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[2]] /* done DISCRETE */)?0.0:(data->localData[0]->realVars[data->simulationInfo->realVarsIndex[13]] /* dL variable */));
  TRACE_POP
}
/*
equation index: 42
type: SIMPLE_ASSIGN
yg = $outputAlias_yg
*/
void Grab_Dynamic_eqFunction_42(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,42};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[21]] /* yg variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[11]] /* $outputAlias_yg variable */);
  TRACE_POP
}
/*
equation index: 43
type: SIMPLE_ASSIGN
$cse1 = sin($outputAlias_theta)
*/
void Grab_Dynamic_eqFunction_43(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,43};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */) = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  TRACE_POP
}
/*
equation index: 44
type: SIMPLE_ASSIGN
ft = at * (mt + mg * $cse1 ^ 2.0) - (fd * $cse1 ^ 2.0 + mg * $cse1 * (L * omega ^ 2.0 + 9.80665 * $cse2) - dg * vt * $cse1 ^ 2.0 - dt * vt)
*/
void Grab_Dynamic_eqFunction_44(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,44};
  modelica_real tmp8;
  modelica_real tmp9;
  modelica_real tmp10;
  modelica_real tmp11;
  tmp8 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */);
  tmp9 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */);
  tmp10 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */);
  tmp11 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */);
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[15]] /* ft variable */) = ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[12]] /* at variable */)) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * ((tmp8 * tmp8))) - (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[14]] /* fd variable */)) * ((tmp9 * tmp9)) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * ((tmp10 * tmp10)) + (9.80665) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */)))) - (((data->simulationInfo->realParameter[2] /* dg PARAM */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) * ((tmp11 * tmp11)))) - (((data->simulationInfo->realParameter[3] /* dt PARAM */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */))));
  TRACE_POP
}
/*
equation index: 45
type: SIMPLE_ASSIGN
$DER.omega = (((fd * mt / mg + dt * vt - ft) * $cse2 + ((-9.80665) * (mt + mg) - mg * L * omega ^ 2.0 * $cse2) * $cse1) * L - dg * (mt * (vt * L * $cse2 + L ^ 2.0 * omega) / mg + L ^ 2.0 * omega * $cse1 ^ 2.0)) / (L ^ 2.0 * (mt + mg * $cse1 ^ 2.0))
*/
void Grab_Dynamic_eqFunction_45(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,45};
  modelica_real tmp12;
  modelica_real tmp13;
  modelica_real tmp14;
  modelica_real tmp15;
  modelica_real tmp16;
  modelica_real tmp17;
  tmp12 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */);
  tmp13 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp14 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp15 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */);
  tmp16 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp17 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */);
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[7]] /* der(omega) STATE_DER */) = DIVISION_SIM(((((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[14]] /* fd variable */)) * (DIVISION_SIM((data->simulationInfo->realParameter[7] /* mt PARAM */),(data->simulationInfo->realParameter[5] /* mg PARAM */),"mg",equationIndexes)) + ((data->simulationInfo->realParameter[3] /* dt PARAM */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) - (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[15]] /* ft variable */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */)) + ((-9.80665) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + (data->simulationInfo->realParameter[5] /* mg PARAM */)) - (((data->simulationInfo->realParameter[5] /* mg PARAM */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * (((tmp12 * tmp12)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */)))))) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */))) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) - (((data->simulationInfo->realParameter[2] /* dg PARAM */)) * (((data->simulationInfo->realParameter[7] /* mt PARAM */)) * (DIVISION_SIM(((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[9]] /* $cse2 variable */))) + ((tmp13 * tmp13)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */)),(data->simulationInfo->realParameter[5] /* mg PARAM */),"mg",equationIndexes)) + ((tmp14 * tmp14)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */)) * ((tmp15 * tmp15))))),((tmp16 * tmp16)) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * ((tmp17 * tmp17))),"L ^ 2.0 * (mt + mg * $cse1 ^ 2.0)",equationIndexes);
  TRACE_POP
}
/*
equation index: 46
type: SIMPLE_ASSIGN
$outputAlias_xg = $outputAlias_xt + L * $cse1
*/
void Grab_Dynamic_eqFunction_46(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,46};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[10]] /* $outputAlias_xg variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[1]] /* $outputAlias_xt STATE(1) */) + ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[8]] /* $cse1 variable */));
  TRACE_POP
}
/*
equation index: 47
type: SIMPLE_ASSIGN
xg = $outputAlias_xg
*/
void Grab_Dynamic_eqFunction_47(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,47};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[19]] /* xg variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[10]] /* $outputAlias_xg variable */);
  TRACE_POP
}

OMC_DISABLE_OPT
int Grab_Dynamic_functionDAE(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  int equationIndexes[1] = {0};
#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_tick(SIM_TIMER_DAE);
#endif

  data->simulationInfo->needToIterate = 0;
  data->simulationInfo->discreteCall = 1;
  Grab_Dynamic_functionLocalKnownVars(data, threadData);
  Grab_Dynamic_eqFunction_27(data, threadData);

  Grab_Dynamic_eqFunction_28(data, threadData);

  Grab_Dynamic_eqFunction_29(data, threadData);

  Grab_Dynamic_eqFunction_30(data, threadData);

  Grab_Dynamic_eqFunction_31(data, threadData);

  Grab_Dynamic_eqFunction_32(data, threadData);

  Grab_Dynamic_eqFunction_33(data, threadData);

  Grab_Dynamic_eqFunction_34(data, threadData);

  Grab_Dynamic_eqFunction_35(data, threadData);

  Grab_Dynamic_eqFunction_36(data, threadData);

  Grab_Dynamic_eqFunction_37(data, threadData);

  Grab_Dynamic_eqFunction_38(data, threadData);

  Grab_Dynamic_eqFunction_39(data, threadData);

  Grab_Dynamic_eqFunction_40(data, threadData);

  Grab_Dynamic_eqFunction_41(data, threadData);

  Grab_Dynamic_eqFunction_42(data, threadData);

  Grab_Dynamic_eqFunction_43(data, threadData);

  Grab_Dynamic_eqFunction_44(data, threadData);

  Grab_Dynamic_eqFunction_45(data, threadData);

  Grab_Dynamic_eqFunction_46(data, threadData);

  Grab_Dynamic_eqFunction_47(data, threadData);
  data->simulationInfo->discreteCall = 0;
  
#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_accumulate(SIM_TIMER_DAE);
#endif
  TRACE_POP
  return 0;
}


int Grab_Dynamic_functionLocalKnownVars(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  
  TRACE_POP
  return 0;
}

/* forwarded equations */
extern void Grab_Dynamic_eqFunction_27(DATA* data, threadData_t *threadData);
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

static void functionODE_system0(DATA *data, threadData_t *threadData)
{
  int id;

  static void (*const eqFunctions[11])(DATA*, threadData_t*) = {
    Grab_Dynamic_eqFunction_27,
    Grab_Dynamic_eqFunction_28,
    Grab_Dynamic_eqFunction_31,
    Grab_Dynamic_eqFunction_32,
    Grab_Dynamic_eqFunction_33,
    Grab_Dynamic_eqFunction_34,
    Grab_Dynamic_eqFunction_35,
    Grab_Dynamic_eqFunction_41,
    Grab_Dynamic_eqFunction_43,
    Grab_Dynamic_eqFunction_44,
    Grab_Dynamic_eqFunction_45
  };
  
  static const int eqIndices[11] = {
    27,
    28,
    31,
    32,
    33,
    34,
    35,
    41,
    43,
    44,
    45
  };
  
  for (id = 0; id < 11; id++) {
    eqFunctions[id](data, threadData);
    threadData->lastEquationSolved = eqIndices[id];
  }
}

int Grab_Dynamic_functionODE(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_tick(SIM_TIMER_FUNCTION_ODE);
#endif

  
  data->simulationInfo->callStatistics.functionODE++;
  
  Grab_Dynamic_functionLocalKnownVars(data, threadData);
  functionODE_system0(data, threadData);

#if !defined(OMC_MINIMAL_RUNTIME)
  if (measure_time_flag) rt_accumulate(SIM_TIMER_FUNCTION_ODE);
#endif

  TRACE_POP
  return 0;
}

void Grab_Dynamic_computeVarIndices(size_t* realIndex, size_t* integerIndex, size_t* booleanIndex, size_t* stringIndex)
{
  TRACE_PUSH

  size_t i_real = 0;
  size_t i_integer = 0;
  size_t i_boolean = 0;
  size_t i_string = 0;

  realIndex[0] = 0;
  integerIndex[0] = 0;
  booleanIndex[0] = 0;
  stringIndex[0] = 0;

  /* stateVars */
  realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_theta STATE(1,omega) */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_xt STATE(1) */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* L STATE(1) */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* omega STATE(1) */
  
  /* derivativeVars */
  realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* der($outputAlias_theta) STATE_DER */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* der($outputAlias_xt) STATE_DER */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* der(L) STATE_DER */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* der(omega) STATE_DER */
  
  /* algVars */
  realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $cse1 variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $cse2 variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_xg variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_yg variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* at variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* dL variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* fd variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* ft variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* h variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* theta variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* vt variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* xg variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* xt variable */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* yg variable */
  
  /* discreteAlgVars */
  realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_xg_final DISCRETE */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* $outputAlias_yg_final DISCRETE */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* xg_final DISCRETE */realIndex[i_real+1] = realIndex[i_real] + ((modelica_integer) 1); i_real++;  /* yg_final DISCRETE */
  
  /* realOptimizeConstraintsVars */
  
  /* realOptimizeFinalConstraintsVars */
  
  
  /* intAlgVars */
  
  /* boolAlgVars */
  booleanIndex[i_boolean+1] = booleanIndex[i_boolean] + ((modelica_integer) 1); i_boolean++;  /* $whenCondition1 DISCRETE */booleanIndex[i_boolean+1] = booleanIndex[i_boolean] + ((modelica_integer) 1); i_boolean++;  /* $whenCondition2 DISCRETE */booleanIndex[i_boolean+1] = booleanIndex[i_boolean] + ((modelica_integer) 1); i_boolean++;  /* done DISCRETE */
  
  /* stringAlgVars */
  
  TRACE_POP
}

/* forward the main in the simulation runtime */
extern int _main_SimulationRuntime(int argc, char**argv, DATA *data, threadData_t *threadData);

#include "Grab_Dynamic_12jac.h"
#include "Grab_Dynamic_13opt.h"

struct OpenModelicaGeneratedFunctionCallbacks Grab_Dynamic_callback = {
   NULL,    /* performSimulation */
   NULL,    /* performQSSSimulation */
   NULL,    /* updateContinuousSystem */
   Grab_Dynamic_callExternalObjectDestructors,    /* callExternalObjectDestructors */
   NULL,    /* initialNonLinearSystem */
   NULL,    /* initialLinearSystem */
   NULL,    /* initialMixedSystem */
   #if !defined(OMC_NO_STATESELECTION)
   Grab_Dynamic_initializeStateSets,
   #else
   NULL,
   #endif    /* initializeStateSets */
   Grab_Dynamic_initializeDAEmodeData,
   Grab_Dynamic_computeVarIndices,
   Grab_Dynamic_functionODE,
   Grab_Dynamic_functionAlgebraics,
   Grab_Dynamic_functionDAE,
   Grab_Dynamic_functionLocalKnownVars,
   Grab_Dynamic_input_function,
   Grab_Dynamic_input_function_init,
   Grab_Dynamic_input_function_updateStartValues,
   Grab_Dynamic_data_function,
   Grab_Dynamic_output_function,
   Grab_Dynamic_setc_function,
   Grab_Dynamic_setb_function,
   Grab_Dynamic_function_storeDelayed,
   Grab_Dynamic_function_storeSpatialDistribution,
   Grab_Dynamic_function_initSpatialDistribution,
   Grab_Dynamic_updateBoundVariableAttributes,
   Grab_Dynamic_functionInitialEquations,
   1, /* useHomotopy - 0: local homotopy (equidistant lambda), 1: global homotopy (equidistant lambda), 2: new global homotopy approach (adaptive lambda), 3: new local homotopy approach (adaptive lambda)*/
   NULL,
   Grab_Dynamic_functionRemovedInitialEquations,
   Grab_Dynamic_updateBoundParameters,
   Grab_Dynamic_checkForAsserts,
   Grab_Dynamic_function_ZeroCrossingsEquations,
   Grab_Dynamic_function_ZeroCrossings,
   Grab_Dynamic_function_updateRelations,
   Grab_Dynamic_zeroCrossingDescription,
   Grab_Dynamic_relationDescription,
   Grab_Dynamic_function_initSample,
   Grab_Dynamic_INDEX_JAC_A,
   Grab_Dynamic_INDEX_JAC_B,
   Grab_Dynamic_INDEX_JAC_C,
   Grab_Dynamic_INDEX_JAC_D,
   Grab_Dynamic_INDEX_JAC_F,
   Grab_Dynamic_INDEX_JAC_H,
   Grab_Dynamic_initialAnalyticJacobianA,
   Grab_Dynamic_initialAnalyticJacobianB,
   Grab_Dynamic_initialAnalyticJacobianC,
   Grab_Dynamic_initialAnalyticJacobianD,
   Grab_Dynamic_initialAnalyticJacobianF,
   Grab_Dynamic_initialAnalyticJacobianH,
   Grab_Dynamic_functionJacA_column,
   Grab_Dynamic_functionJacB_column,
   Grab_Dynamic_functionJacC_column,
   Grab_Dynamic_functionJacD_column,
   Grab_Dynamic_functionJacF_column,
   Grab_Dynamic_functionJacH_column,
   Grab_Dynamic_linear_model_frame,
   Grab_Dynamic_linear_model_datarecovery_frame,
   Grab_Dynamic_mayer,
   Grab_Dynamic_lagrange,
   Grab_Dynamic_pickUpBoundsForInputsInOptimization,
   Grab_Dynamic_setInputData,
   Grab_Dynamic_getTimeGrid,
   Grab_Dynamic_symbolicInlineSystem,
   Grab_Dynamic_function_initSynchronous,
   Grab_Dynamic_function_updateSynchronous,
   Grab_Dynamic_function_equationsSynchronous,
   Grab_Dynamic_inputNames,
   Grab_Dynamic_dataReconciliationInputNames,
   Grab_Dynamic_dataReconciliationUnmeasuredVariables,
   Grab_Dynamic_read_simulation_info,
   Grab_Dynamic_read_input_fmu,
   NULL,
   NULL,
   -1,
   NULL,
   NULL,
   -1

};

#define _OMC_LIT_RESOURCE_0_name_data "BasePlant"
#define _OMC_LIT_RESOURCE_0_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_0_name,9,_OMC_LIT_RESOURCE_0_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_0_dir,48,_OMC_LIT_RESOURCE_0_dir_data);

#define _OMC_LIT_RESOURCE_1_name_data "Complex"
#define _OMC_LIT_RESOURCE_1_dir_data "C:/Users/RIST/AppData/Roaming/.openmodelica/libraries/Complex 4.0.0+maint.om"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_1_name,7,_OMC_LIT_RESOURCE_1_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_1_dir,76,_OMC_LIT_RESOURCE_1_dir_data);

#define _OMC_LIT_RESOURCE_2_name_data "Controller_Schedule"
#define _OMC_LIT_RESOURCE_2_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_2_name,19,_OMC_LIT_RESOURCE_2_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_2_dir,48,_OMC_LIT_RESOURCE_2_dir_data);

#define _OMC_LIT_RESOURCE_3_name_data "Disturb_Constant"
#define _OMC_LIT_RESOURCE_3_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_3_name,16,_OMC_LIT_RESOURCE_3_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_3_dir,48,_OMC_LIT_RESOURCE_3_dir_data);

#define _OMC_LIT_RESOURCE_4_name_data "Ex"
#define _OMC_LIT_RESOURCE_4_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_4_name,2,_OMC_LIT_RESOURCE_4_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_4_dir,48,_OMC_LIT_RESOURCE_4_dir_data);

#define _OMC_LIT_RESOURCE_5_name_data "GTSU_Dynamic_Schedule"
#define _OMC_LIT_RESOURCE_5_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_5_name,21,_OMC_LIT_RESOURCE_5_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_5_dir,48,_OMC_LIT_RESOURCE_5_dir_data);

#define _OMC_LIT_RESOURCE_6_name_data "GTSU_MultiBody_Schedule"
#define _OMC_LIT_RESOURCE_6_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_6_name,23,_OMC_LIT_RESOURCE_6_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_6_dir,48,_OMC_LIT_RESOURCE_6_dir_data);

#define _OMC_LIT_RESOURCE_7_name_data "Grab_Dynamic"
#define _OMC_LIT_RESOURCE_7_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_7_name,12,_OMC_LIT_RESOURCE_7_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_7_dir,48,_OMC_LIT_RESOURCE_7_dir_data);

#define _OMC_LIT_RESOURCE_8_name_data "Grab_MultyBody"
#define _OMC_LIT_RESOURCE_8_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_8_name,14,_OMC_LIT_RESOURCE_8_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_8_dir,48,_OMC_LIT_RESOURCE_8_dir_data);

#define _OMC_LIT_RESOURCE_9_name_data "Modelica"
#define _OMC_LIT_RESOURCE_9_dir_data "C:/Users/RIST/AppData/Roaming/.openmodelica/libraries/Modelica 4.0.0+maint.om"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_9_name,8,_OMC_LIT_RESOURCE_9_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_9_dir,77,_OMC_LIT_RESOURCE_9_dir_data);

#define _OMC_LIT_RESOURCE_10_name_data "ModelicaServices"
#define _OMC_LIT_RESOURCE_10_dir_data "C:/Users/RIST/AppData/Roaming/.openmodelica/libraries/ModelicaServices 4.0.0+maint.om"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_10_name,16,_OMC_LIT_RESOURCE_10_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_10_dir,85,_OMC_LIT_RESOURCE_10_dir_data);

#define _OMC_LIT_RESOURCE_11_name_data "Parameters"
#define _OMC_LIT_RESOURCE_11_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_11_name,10,_OMC_LIT_RESOURCE_11_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_11_dir,48,_OMC_LIT_RESOURCE_11_dir_data);

#define _OMC_LIT_RESOURCE_12_name_data "Settings"
#define _OMC_LIT_RESOURCE_12_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_12_name,8,_OMC_LIT_RESOURCE_12_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_12_dir,48,_OMC_LIT_RESOURCE_12_dir_data);

#define _OMC_LIT_RESOURCE_13_name_data "Settings_Hoist_01"
#define _OMC_LIT_RESOURCE_13_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_13_name,17,_OMC_LIT_RESOURCE_13_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_13_dir,48,_OMC_LIT_RESOURCE_13_dir_data);

#define _OMC_LIT_RESOURCE_14_name_data "Settings_Hoist_02"
#define _OMC_LIT_RESOURCE_14_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_14_name,17,_OMC_LIT_RESOURCE_14_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_14_dir,48,_OMC_LIT_RESOURCE_14_dir_data);

#define _OMC_LIT_RESOURCE_15_name_data "Settings_Throw_01"
#define _OMC_LIT_RESOURCE_15_dir_data "C:/Users/RIST/Documents/Modelica/GTSU_Simulation"
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_15_name,17,_OMC_LIT_RESOURCE_15_name_data);
static const MMC_DEFSTRINGLIT(_OMC_LIT_RESOURCE_15_dir,48,_OMC_LIT_RESOURCE_15_dir_data);

static const MMC_DEFSTRUCTLIT(_OMC_LIT_RESOURCES,32,MMC_ARRAY_TAG) {MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_0_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_0_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_1_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_1_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_2_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_2_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_3_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_3_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_4_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_4_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_5_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_5_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_6_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_6_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_7_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_7_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_8_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_8_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_9_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_9_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_10_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_10_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_11_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_11_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_12_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_12_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_13_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_13_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_14_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_14_dir), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_15_name), MMC_REFSTRINGLIT(_OMC_LIT_RESOURCE_15_dir)}};
void Grab_Dynamic_setupDataStruc(DATA *data, threadData_t *threadData)
{
  assertStreamPrint(threadData,0!=data, "Error while initialize Data");
  threadData->localRoots[LOCAL_ROOT_SIMULATION_DATA] = data;
  data->callback = &Grab_Dynamic_callback;
  OpenModelica_updateUriMapping(threadData, MMC_REFSTRUCTLIT(_OMC_LIT_RESOURCES));
  data->modelData->modelName = "Grab_Dynamic";
  data->modelData->modelFilePrefix = "Grab_Dynamic";
  data->modelData->modelFileName = "Grab_Dynamic.mo";
  data->modelData->resultFileName = NULL;
  data->modelData->modelDir = "C:/Users/RIST/Documents/Modelica/GTSU_Simulation";
  data->modelData->modelGUID = "{3c977fae-9c83-4f40-9709-3eacd7351f14}";
  data->modelData->initXMLData = NULL;
  data->modelData->modelDataXml.infoXMLData = NULL;
  GC_asprintf(&data->modelData->modelDataXml.fileName, "%s/Grab_Dynamic_info.json", data->modelData->resourcesDir);
  data->modelData->runTestsuite = 0;
  data->modelData->nStates = 4;
  data->modelData->nVariablesRealArray = 26;
  data->modelData->nDiscreteReal = 4;
  data->modelData->nVariablesIntegerArray = 0;
  data->modelData->nVariablesBooleanArray = 3;
  data->modelData->nVariablesStringArray = 0;
  data->modelData->nParametersReal = 11;
  data->modelData->nParametersInteger = 0;
  data->modelData->nParametersBoolean = 0;
  data->modelData->nParametersString = 0;
  data->modelData->nInputVars = 4;
  data->modelData->nOutputVars = 6;
  data->modelData->nAliasReal = 0;
  data->modelData->nAliasInteger = 0;
  data->modelData->nAliasBoolean = 0;
  data->modelData->nAliasString = 0;
  data->modelData->nZeroCrossings = 2;
  data->modelData->nSamples = 0;
  data->modelData->nRelations = 2;
  data->modelData->nMathEvents = 0;
  data->modelData->nExtObjs = 0;
  data->modelData->modelDataXml.modelInfoXmlLength = 0;
  data->modelData->modelDataXml.nFunctions = 0;
  data->modelData->modelDataXml.nProfileBlocks = 0;
  data->modelData->modelDataXml.nEquations = 51;
  data->modelData->nMixedSystems = 0;
  data->modelData->nLinearSystems = 0;
  data->modelData->nNonLinearSystems = 0;
  data->modelData->nStateSets = 0;
  data->modelData->nJacobians = 6;
  data->modelData->nOptimizeConstraints = 0;
  data->modelData->nOptimizeFinalConstraints = 0;
  data->modelData->nDelayExpressions = 0;
  data->modelData->nBaseClocks = 0;
  data->modelData->nSpatialDistributions = 0;
  data->modelData->nSensitivityVars = 0;
  data->modelData->nSensitivityParamVars = 0;
  data->modelData->nSetcVars = 0;
  data->modelData->ndataReconVars = 0;
  data->modelData->nSetbVars = 0;
  data->modelData->nRelatedBoundaryConditions = 0;
  data->modelData->linearizationDumpLanguage = OMC_LINEARIZE_DUMP_LANGUAGE_MODELICA;
}

static int rml_execution_failed()
{
  fflush(NULL);
  fprintf(stderr, "Execution failed!\n");
  fflush(NULL);
  return 1;
}

