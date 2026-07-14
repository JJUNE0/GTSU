/* Initialization */
#include "Grab_Dynamic_model.h"
#include "Grab_Dynamic_11mix.h"
#include "Grab_Dynamic_12jac.h"
#if defined(__cplusplus)
extern "C" {
#endif

void Grab_Dynamic_functionInitialEquations_0(DATA *data, threadData_t *threadData);
extern void Grab_Dynamic_eqFunction_27(DATA *data, threadData_t *threadData);


/*
equation index: 2
type: SIMPLE_ASSIGN
omega = $START.omega
*/
void Grab_Dynamic_eqFunction_2(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,2};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */) = (data->modelData->realVarsData[3] /* omega STATE(1) */).attribute .start;
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_28(DATA *data, threadData_t *threadData);


/*
equation index: 4
type: SIMPLE_ASSIGN
$outputAlias_xt = $START.$outputAlias_xt
*/
void Grab_Dynamic_eqFunction_4(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,4};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[1]] /* $outputAlias_xt STATE(1) */) = (data->modelData->realVarsData[1] /* $outputAlias_xt STATE(1) */).attribute .start;
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_29(DATA *data, threadData_t *threadData);


/*
equation index: 6
type: SIMPLE_ASSIGN
theta = theta0
*/
void Grab_Dynamic_eqFunction_6(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,6};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[17]] /* theta variable */) = (data->simulationInfo->realParameter[10] /* theta0 PARAM */);
  TRACE_POP
}

/*
equation index: 7
type: SIMPLE_ASSIGN
$outputAlias_theta = theta
*/
void Grab_Dynamic_eqFunction_7(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,7};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[17]] /* theta variable */);
  TRACE_POP
}

/*
equation index: 8
type: SIMPLE_ASSIGN
L = L0
*/
void Grab_Dynamic_eqFunction_8(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,8};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */) = (data->simulationInfo->realParameter[0] /* L0 PARAM */);
  TRACE_POP
}

/*
equation index: 9
type: SIMPLE_ASSIGN
ft = at * (mt + mg * sin($outputAlias_theta) ^ 2.0) - (fd * sin($outputAlias_theta) ^ 2.0 + mg * sin($outputAlias_theta) * (L * omega ^ 2.0 + 9.80665 * cos($outputAlias_theta)) - dg * vt * sin($outputAlias_theta) ^ 2.0 - dt * vt)
*/
void Grab_Dynamic_eqFunction_9(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,9};
  modelica_real tmp0;
  modelica_real tmp1;
  modelica_real tmp2;
  modelica_real tmp3;
  tmp0 = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  tmp1 = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  tmp2 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */);
  tmp3 = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[15]] /* ft variable */) = ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[12]] /* at variable */)) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * ((tmp0 * tmp0))) - (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[14]] /* fd variable */)) * ((tmp1 * tmp1)) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * ((sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */))) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * ((tmp2 * tmp2)) + (9.80665) * (cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */))))) - (((data->simulationInfo->realParameter[2] /* dg PARAM */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) * ((tmp3 * tmp3)))) - (((data->simulationInfo->realParameter[3] /* dt PARAM */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */))));
  TRACE_POP
}

/*
equation index: 10
type: SIMPLE_ASSIGN
$DER.omega = (((fd * mt / mg + dt * vt - ft) * cos($outputAlias_theta) + ((-9.80665) * (mt + mg) - mg * L * omega ^ 2.0 * cos($outputAlias_theta)) * sin($outputAlias_theta)) * L - dg * (mt * (vt * L * cos($outputAlias_theta) + L ^ 2.0 * omega) / mg + L ^ 2.0 * omega * sin($outputAlias_theta) ^ 2.0)) / (L ^ 2.0 * (mt + mg * sin($outputAlias_theta) ^ 2.0))
*/
void Grab_Dynamic_eqFunction_10(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,10};
  modelica_real tmp4;
  modelica_real tmp5;
  modelica_real tmp6;
  modelica_real tmp7;
  modelica_real tmp8;
  modelica_real tmp9;
  tmp4 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */);
  tmp5 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp6 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp7 = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  tmp8 = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */);
  tmp9 = sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */));
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[7]] /* der(omega) STATE_DER */) = DIVISION_SIM(((((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[14]] /* fd variable */)) * (DIVISION_SIM((data->simulationInfo->realParameter[7] /* mt PARAM */),(data->simulationInfo->realParameter[5] /* mg PARAM */),"mg",equationIndexes)) + ((data->simulationInfo->realParameter[3] /* dt PARAM */)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) - (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[15]] /* ft variable */)) * (cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */))) + ((-9.80665) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + (data->simulationInfo->realParameter[5] /* mg PARAM */)) - (((data->simulationInfo->realParameter[5] /* mg PARAM */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * (((tmp4 * tmp4)) * (cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */))))))) * (sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */)))) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) - (((data->simulationInfo->realParameter[2] /* dg PARAM */)) * (((data->simulationInfo->realParameter[7] /* mt PARAM */)) * (DIVISION_SIM(((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[18]] /* vt variable */)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * (cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */)))) + ((tmp5 * tmp5)) * ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */)),(data->simulationInfo->realParameter[5] /* mg PARAM */),"mg",equationIndexes)) + ((tmp6 * tmp6)) * (((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[3]] /* omega STATE(1) */)) * ((tmp7 * tmp7))))),((tmp8 * tmp8)) * ((data->simulationInfo->realParameter[7] /* mt PARAM */) + ((data->simulationInfo->realParameter[5] /* mg PARAM */)) * ((tmp9 * tmp9))),"L ^ 2.0 * (mt + mg * sin($outputAlias_theta) ^ 2.0)",equationIndexes);
  TRACE_POP
}

/*
equation index: 11
type: SIMPLE_ASSIGN
$outputAlias_yg = (-L) * cos($outputAlias_theta)
*/
void Grab_Dynamic_eqFunction_11(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,11};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[11]] /* $outputAlias_yg variable */) = ((-(data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */))) * (cos((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */)));
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_42(DATA *data, threadData_t *threadData);

extern void Grab_Dynamic_eqFunction_33(DATA *data, threadData_t *threadData);

extern void Grab_Dynamic_eqFunction_35(DATA *data, threadData_t *threadData);

extern void Grab_Dynamic_eqFunction_34(DATA *data, threadData_t *threadData);


/*
equation index: 16
type: SIMPLE_ASSIGN
$outputAlias_xg = $outputAlias_xt + L * sin($outputAlias_theta)
*/
void Grab_Dynamic_eqFunction_16(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,16};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[10]] /* $outputAlias_xg variable */) = (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[1]] /* $outputAlias_xt STATE(1) */) + ((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[2]] /* L STATE(1) */)) * (sin((data->localData[0]->realVars[data->simulationInfo->realVarsIndex[0]] /* $outputAlias_theta STATE(1,omega) */)));
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_47(DATA *data, threadData_t *threadData);


/*
equation index: 18
type: SIMPLE_ASSIGN
done = false
*/
void Grab_Dynamic_eqFunction_18(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,18};
  (data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[2]] /* done DISCRETE */) = 0 /* false */;
  TRACE_POP
}

/*
equation index: 19
type: SIMPLE_ASSIGN
$PRE.done = done
*/
void Grab_Dynamic_eqFunction_19(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,19};
  (data->simulationInfo->booleanVarsPre[2] /* done DISCRETE */) = (data->localData[0]->booleanVars[data->simulationInfo->booleanVarsIndex[2]] /* done DISCRETE */);
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_41(DATA *data, threadData_t *threadData);


/*
equation index: 21
type: SIMPLE_ASSIGN
$PRE.$outputAlias_yg_final = $START.$outputAlias_yg_final
*/
void Grab_Dynamic_eqFunction_21(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,21};
  (data->simulationInfo->realVarsPre[23] /* $outputAlias_yg_final DISCRETE */) = (data->modelData->realVarsData[23] /* $outputAlias_yg_final DISCRETE */).attribute .start;
  TRACE_POP
}

/*
equation index: 22
type: SIMPLE_ASSIGN
$outputAlias_yg_final = $PRE.$outputAlias_yg_final
*/
void Grab_Dynamic_eqFunction_22(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,22};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[23]] /* $outputAlias_yg_final DISCRETE */) = (data->simulationInfo->realVarsPre[23] /* $outputAlias_yg_final DISCRETE */);
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_39(DATA *data, threadData_t *threadData);


/*
equation index: 24
type: SIMPLE_ASSIGN
$PRE.$outputAlias_xg_final = $START.$outputAlias_xg_final
*/
void Grab_Dynamic_eqFunction_24(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,24};
  (data->simulationInfo->realVarsPre[22] /* $outputAlias_xg_final DISCRETE */) = (data->modelData->realVarsData[22] /* $outputAlias_xg_final DISCRETE */).attribute .start;
  TRACE_POP
}

/*
equation index: 25
type: SIMPLE_ASSIGN
$outputAlias_xg_final = $PRE.$outputAlias_xg_final
*/
void Grab_Dynamic_eqFunction_25(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int equationIndexes[2] = {1,25};
  (data->localData[0]->realVars[data->simulationInfo->realVarsIndex[22]] /* $outputAlias_xg_final DISCRETE */) = (data->simulationInfo->realVarsPre[22] /* $outputAlias_xg_final DISCRETE */);
  TRACE_POP
}
extern void Grab_Dynamic_eqFunction_37(DATA *data, threadData_t *threadData);

OMC_DISABLE_OPT
void Grab_Dynamic_functionInitialEquations_0(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  Grab_Dynamic_eqFunction_27(data, threadData);
  Grab_Dynamic_eqFunction_2(data, threadData);
  Grab_Dynamic_eqFunction_28(data, threadData);
  Grab_Dynamic_eqFunction_4(data, threadData);
  Grab_Dynamic_eqFunction_29(data, threadData);
  Grab_Dynamic_eqFunction_6(data, threadData);
  Grab_Dynamic_eqFunction_7(data, threadData);
  Grab_Dynamic_eqFunction_8(data, threadData);
  Grab_Dynamic_eqFunction_9(data, threadData);
  Grab_Dynamic_eqFunction_10(data, threadData);
  Grab_Dynamic_eqFunction_11(data, threadData);
  Grab_Dynamic_eqFunction_42(data, threadData);
  Grab_Dynamic_eqFunction_33(data, threadData);
  Grab_Dynamic_eqFunction_35(data, threadData);
  Grab_Dynamic_eqFunction_34(data, threadData);
  Grab_Dynamic_eqFunction_16(data, threadData);
  Grab_Dynamic_eqFunction_47(data, threadData);
  Grab_Dynamic_eqFunction_18(data, threadData);
  Grab_Dynamic_eqFunction_19(data, threadData);
  Grab_Dynamic_eqFunction_41(data, threadData);
  Grab_Dynamic_eqFunction_21(data, threadData);
  Grab_Dynamic_eqFunction_22(data, threadData);
  Grab_Dynamic_eqFunction_39(data, threadData);
  Grab_Dynamic_eqFunction_24(data, threadData);
  Grab_Dynamic_eqFunction_25(data, threadData);
  Grab_Dynamic_eqFunction_37(data, threadData);
  TRACE_POP
}

int Grab_Dynamic_functionInitialEquations(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH

  data->simulationInfo->discreteCall = 1;
  Grab_Dynamic_functionInitialEquations_0(data, threadData);
  data->simulationInfo->discreteCall = 0;
  
  TRACE_POP
  return 0;
}

/* No Grab_Dynamic_functionInitialEquations_lambda0 function */

int Grab_Dynamic_functionRemovedInitialEquations(DATA *data, threadData_t *threadData)
{
  TRACE_PUSH
  const int *equationIndexes = NULL;
  double res = 0.0;

  
  TRACE_POP
  return 0;
}


#if defined(__cplusplus)
}
#endif

