// Joint positions are measured in the 424 x 560 welcome frame.
// Each foot has a fixed floor target during stance. Solve hip and knee
// angles separately so the toe clears the floor on the next step.
const torso = new Path2D('M167 282 L175 220 L172 194 L150 187 Q154 165 171 151 Q127 190 141 224 Q120 189 164 139 Q171 125 171 98 Q171 53 211 53 Q240 50 255 87 L251 108 Q248 115 267 134 L274 180 L263 196 L246 196 L246 230 L261 287 L260 318 L213 325 L161 319 Z')
const arm = new Path2D('M158 187 L172 194 L173 225 L170 257 L161 260 Q148 216 158 187')
const hand = new Path2D('M161 258 L170 256 L173 275 L181 287 L182 294 L177 291 L181 319 Q161 309 165 284 Z')
const reach = new Path2D('M245 158 L259 159 L276 200 Q287 190 302 187 L320 177 L324 172 L346 167 L341 174 L361 171 L364 174 L344 182 L322 186 L304 198 Q273 229 264 215 L245 194 Z')

function layer(ctx, image, outline) {
  ctx.save()
  ctx.clip(outline)
  ctx.drawImage(image, 0, 0)
  ctx.restore()
}

function swing(ctx, image, right, angle) {
  ctx.save()
  if (right) { ctx.translate(422, 0); ctx.scale(-1, 1) }
  ctx.translate(166, 187)
  ctx.rotate(angle)
  ctx.translate(-166, -187)
  layer(ctx, image, arm)
  ctx.translate(166, 258)
  ctx.rotate(-0.14)
  ctx.translate(-166, -258)
  layer(ctx, image, hand)
  ctx.restore()
}

function leg(ctx, image, x, hip, stride, lift) {
  const height = 503 - lift - hip
  const length = Math.hypot(stride, height)
  const bend = Math.acos(Math.min(1, length / 198))
  const tilt = Math.atan2(stride, height)
  const kneeX = x + Math.sin(tilt + bend) * Math.max(99, length/2)
  const kneeY = hip + Math.cos(tilt + bend) * Math.max(99, length/2)
  const ankleX = x + stride
  const ankleY = 503 - lift
  ctx.lineCap = 'round'
  function bone(x1, y1, x2, y2, width) {
    const shade = ctx.createLinearGradient(x2-width/2, y2, x2+width/2, y2)
    shade.addColorStop(0, '#312846')
    shade.addColorStop(0.5, '#211b33')
    shade.addColorStop(1, '#181526')
    ctx.strokeStyle = shade
    ctx.lineWidth = width
    ctx.beginPath()
    ctx.moveTo(x1,y1)
    ctx.lineTo(x2,y2)
    ctx.stroke()
  }
  bone(x, hip, kneeX, kneeY, 34)
  bone(kneeX, kneeY, ankleX, ankleY - 10, 28)
  ctx.save()
  ctx.translate(ankleX, ankleY)
  ctx.rotate(-lift * .009)
  ctx.beginPath()
  ctx.roundRect(-12, -6, 24, 37, 5)
  ctx.clip()
  ctx.drawImage(image, -x, -503)
  ctx.restore()
}

export function drawWalk(canvas, image, steps, reachAmount, pull) {
  const ctx = canvas.getContext('2d')
  ctx.setTransform(1,0,0,1,0,0)
  ctx.clearRect(0,0,canvas.width,canvas.height)
  ctx.translate(68,0)
  const walking = Math.min(1, (5 - steps) * 2)
  const phase = steps % 1
  const bounce = 7 * Math.sin(phase * Math.PI) ** 2 * walking
  const hip = 306 - bounce + 10 * walking
  const stride = 113
  for (const [index,x] of [187,234].entries()) {
    // Alternate the lead foot. The final two steps land side by side.
    const targets = [0, 1.5, 2.5, 3.5, 5, 5]
    const step = Math.floor(steps)
    const stepping = step < 5 && step % 2 === index
    const from = targets[Math.max(0, step - 1)]
    const to = targets[step + 1]
    const planted = stepping ? from + (to-from)*phase*phase*(3-2*phase) : targets[step]
    // During the pull Mira steps back, one foot at a time.
    const back = Math.max(0, Math.min(1, pull*2 - index))
    const offset = (planted - steps)*stride + (pull-back)*90
    const lift = (stepping ? Math.sin(phase*Math.PI)*31 : 0) + Math.sin(back*Math.PI)*16
    leg(ctx,image,x,hip,offset,lift)
  }
  ctx.save()
  ctx.translate(211,hip)
  ctx.rotate(-.055*walking + .07*Math.sin(pull*Math.PI))
  ctx.translate(-211,-306)
  const sweep = Math.cos(steps*Math.PI)*.45*walking
  if (reachAmount < .3) swing(ctx, image, true, sweep + reachAmount*1.8)
  else {
    ctx.save()
    ctx.translate(249,173)
    ctx.rotate((1-reachAmount)*1.32)
    ctx.translate(-249,-173)
    layer(ctx,image,reach)
    ctx.restore()
  }
  // Patch the original resting hand with the adjacent jacket fabric.
  ctx.save()
  ctx.clip(torso)
  ctx.drawImage(image, 0, 0)
  ctx.drawImage(image, 184, 259, 14, 62, 157, 259, 26, 62)
  ctx.restore()
  swing(ctx,image,false,sweep)
  ctx.restore()
}
