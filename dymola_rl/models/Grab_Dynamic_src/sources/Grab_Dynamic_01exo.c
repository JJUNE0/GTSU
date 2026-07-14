/* External objects file */
#include "Grab_Dynamic_model.h"
#if defined(__cplusplus)
extern "C" {
#endif

void Grab_Dynamic_callExternalObjectDestructors(DATA *data, threadData_t *threadData)
{
  if(data->simulationInfo->extObjs)
  {
    free(data->simulationInfo->extObjs);
    data->simulationInfo->extObjs = 0;
  }
}
#if defined(__cplusplus)
}
#endif

