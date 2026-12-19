// Critically damped springs (half-life parametrisation) used for inertialization decay
// and for predicting the player's future trajectory from stick input.
const LN2 = Math.log(2)
export const halflifeToDamping = (h) => (4 * LN2) / (h + 1e-5)
// decay an offset x with velocity v towards 0; returns [x, v]
export function decaySpring(x, v, halflife, dt) {
  const y = halflifeToDamping(halflife) / 2
  const j1 = v + x * y, e = Math.exp(-y * dt)
  return [e * (x + j1 * dt), e * (v - j1 * y * dt)]
}
// spring a value x (velocity v, acceleration a) towards goal velocity vGoal: Holden's simple character model
export function velocitySpring(pos, vel, acc, vGoal, halflife, dt) {
  const y = halflifeToDamping(halflife) / 2
  const j0 = vel - vGoal, j1 = acc + j0 * y, e = Math.exp(-y * dt)
  const p = pos + e * (((-j1) / (y * y)) + ((-j0 - j1 * dt) / y)) + (j1 / (y * y)) + j0 / y + vGoal * dt
  const v = e * (j0 + j1 * dt) + vGoal
  const a = e * (acc - j1 * y * dt)
  return [p, v, a]
}
// predict future 2D positions (ground plane) at the given times for a goal velocity
export function predictTrajectory(pos, vel, acc, vGoal, halflife, times) {
  return times.map((t) => [0, 1].map((k) => velocitySpring(pos[k], vel[k], acc[k], vGoal[k], halflife, t)[0]))
}
