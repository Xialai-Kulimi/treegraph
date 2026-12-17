export function leafHabitSpecies(message: string) {
  return message.match(/^(.+?) · [^·]+ · More than 1 values on <[^>]+>->tg:hasLeafHabit$/)?.[1]
}

export function formatViolation(message: string, describe: (species: string) => string) {
  const species = leafHabitSpecies(message)
  return species ? describe(species) : message
}
