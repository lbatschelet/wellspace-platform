import { type Floor, floorAt, type Survey } from '@wellspace/api'

/** The floor that is open when somebody arrives: that of the station, otherwise the first one of the survey. */
export function startFloor(survey: Survey, station: string | null): Floor | null {
  const spot = survey.stations.find((entry) => entry.key === station)?.position
  return floorAt(survey.floors, spot) ?? survey.floors[0] ?? null
}

/** Whether an answer is seen while this floor is open. One from a floor that is gone is seen on all. */
export function isOn(survey: Survey, open: Floor | null, floor: string | undefined): boolean {
  return floor === open?.key || !survey.floors.some(({ key }) => key === floor)
}
