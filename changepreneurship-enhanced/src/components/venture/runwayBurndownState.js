function round1(value) {
  return Math.round(value * 10) / 10
}

export function computeRunwayBurndown({
  effectiveMonths,
  reemploymentMonths = 3,
  incomeStable = false,
  burnOffsetMonths = 0,
} = {}) {
  const numericEff = effectiveMonths === '' || typeof effectiveMonths === 'boolean' ? NaN : Number(effectiveMonths)
  if (effectiveMonths === null || effectiveMonths === undefined || !Number.isFinite(numericEff)) {
    return {
      available: false,
      effectiveMonths: null,
      reemploymentMonths: 3,
      incomeStable: Boolean(incomeStable),
      burnOffsetMonths: 0,
      points: [],
      projectedEffective: null,
      projectedSafeWindow: null,
      projectedStatus: 'Unknown',
      monthsUntilSoftBlock: null,
      monthsUntilHardBlock: null,
    }
  }

  const clampedEff = Math.max(0, numericEff)
  const rawPara = reemploymentMonths === null || reemploymentMonths === undefined || reemploymentMonths === '' || typeof reemploymentMonths === 'boolean'
    ? NaN
    : Number(reemploymentMonths)
  const parachute = incomeStable
    ? 0
    : (Number.isFinite(rawPara) && rawPara >= 0 ? rawPara : 3)
  const rawOffset = Number(burnOffsetMonths)
  const offset = Number.isFinite(rawOffset) ? Math.min(12, Math.max(0, Math.round(rawOffset))) : 0

  const points = Array.from({ length: 13 }, (_, month) => ({
    month,
    remaining: Math.max(0, round1(clampedEff - month)),
  }))

  const projectedEffective = Math.max(0, round1(clampedEff - offset))
  const projectedSafeWindow = incomeStable
    ? projectedEffective
    : Math.max(0, round1(projectedEffective - parachute))

  let projectedStatus = 'Adequate'
  if (incomeStable) {
    projectedStatus = projectedEffective >= 6 ? 'Strong' : projectedEffective >= 3 ? 'Adequate' : 'Watch'
  } else if (projectedEffective < 1) {
    projectedStatus = 'Hard Block'
  } else if (projectedSafeWindow < 1) {
    projectedStatus = 'Soft Block'
  } else if (projectedSafeWindow < 3) {
    projectedStatus = 'Watch'
  } else if (projectedSafeWindow >= 9) {
    projectedStatus = 'Strong'
  }

  return {
    available: true,
    effectiveMonths: round1(clampedEff),
    reemploymentMonths: round1(parachute),
    incomeStable: Boolean(incomeStable),
    burnOffsetMonths: offset,
    points,
    projectedEffective,
    projectedSafeWindow,
    projectedStatus,
    monthsUntilSoftBlock: incomeStable ? null : Math.max(0, round1(clampedEff - (parachute + 1))),
    monthsUntilHardBlock: incomeStable ? null : Math.max(0, round1(clampedEff - 1)),
  }
}
