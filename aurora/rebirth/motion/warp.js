// Stride warping and orientation warping.
// Stride: play the clip at a rate that brings its root speed close to the real capsule speed
// (within +-25 %), then scale the remaining difference into the leg reach so the feet do not slide.
// Orientation: when moving at an angle to the facing direction (strafe, backpedal), rotate the
// lower body towards the velocity and counter-rotate the spine so the chest keeps facing forward.
export function strideWarp(animSpeed, realSpeed, { minRate = 0.75, maxRate = 1.25 } = {}) {
  if (animSpeed < 0.05) return { rate: 1, stride: 1 }
  const ideal = realSpeed / animSpeed
  const rate = Math.min(maxRate, Math.max(minRate, ideal))
  return { rate, stride: ideal / rate }  // stride multiplies the foot's forward offset from the hip
}
export function orientationWarp(velocityAngle, facingAngle, { maxHip = 0.75, spineShare = [0.3, 0.3, 0.25, 0.15] } = {}) {
  let d = velocityAngle - facingAngle
  d = Math.atan2(Math.sin(d), Math.cos(d))
  // backpedal: run the backward clip, do not twist the hips 180 degrees
  if (Math.abs(d) > Math.PI * 0.6) d = d > 0 ? d - Math.PI : d + Math.PI
  const hip = Math.max(-maxHip, Math.min(maxHip, d))
  return { hip, spine: spineShare.map((s) => -hip * s) }
}
