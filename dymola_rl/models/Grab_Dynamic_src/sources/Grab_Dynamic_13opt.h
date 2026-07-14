#if defined(__cplusplus)
  extern "C" {
#endif
  int Grab_Dynamic_mayer(DATA* data, modelica_real** res, short*);
  int Grab_Dynamic_lagrange(DATA* data, modelica_real** res, short *, short *);
  int Grab_Dynamic_pickUpBoundsForInputsInOptimization(DATA* data, modelica_real* min, modelica_real* max, modelica_real*nominal, modelica_boolean *useNominal, char ** name, modelica_real * start, modelica_real * startTimeOpt);
  int Grab_Dynamic_setInputData(DATA *data, const modelica_boolean file);
  int Grab_Dynamic_getTimeGrid(DATA *data, modelica_integer * nsi, modelica_real**t);
#if defined(__cplusplus)
}
#endif