import {
  AnimationMixer, Vector3, Quaternion, Scene, DirectionalLight, HemisphereLight,
  OrthographicCamera, WebGLRenderer, BufferGeometry, Float32BufferAttribute, Points,
  PointsMaterial, AdditiveBlending, MathUtils,
} from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'

const position = bone => bone.getWorldPosition(new Vector3())
const up = new Vector3(0, 1, 0)

// Rotate a bone in world space, keeping the original twist from the motion clip.
function aim(bone, child, direction, weight) {
  const from = position(child).sub(position(bone)).normalize()
  const change = new Quaternion().setFromUnitVectors(from, direction.normalize())
  const parent = bone.parent.getWorldQuaternion(new Quaternion())
  const local = parent.clone().invert().multiply(change).multiply(parent).multiply(bone.quaternion)
  bone.quaternion.slerp(local, weight)
}

// Solve the elbow on the intersection of the upper and lower arm spheres.
function grip({ upper, lower, wrist, finger }, target, weight) {
  const start = position(upper)
  const a = start.distanceTo(position(lower))
  const b = position(lower).distanceTo(position(wrist))
  const axis = target.clone().sub(start)
  const distance = MathUtils.clamp(axis.length(), Math.abs(a - b) + .001, a + b - .001)
  axis.normalize()
  const reach = (a*a - b*b + distance*distance) / (2 * distance)
  const bend = new Vector3(.22, -1, -.35)
  bend.addScaledVector(axis, -axis.dot(bend)).normalize()
  const elbow = start.clone().addScaledVector(axis, reach)
    .addScaledVector(bend, Math.sqrt(Math.max(0, a*a - reach*reach)))
  aim(upper, lower, elbow.clone().sub(start), weight)
  aim(lower, wrist, target.clone().sub(elbow), weight)
  aim(wrist, finger, new Vector3(1, .06, .26), weight)
}

function clean(root) {
  const assets = new Set()
  root.traverse(node => {
    if (node.geometry) assets.add(node.geometry)
    if (node.skeleton) assets.add(node.skeleton)
    if (node.material) {
      assets.add(node.material)
      Object.values(node.material).forEach(value => { if (value?.isTexture) assets.add(value) })
    }
  })
  assets.forEach(asset => asset.dispose())
}

export async function mountCompanion(canvas, { compact, pose, story }, active) {
  const gltf = await new GLTFLoader().loadAsync('/priya.glb')
  const actor = gltf.scene
  if (!active()) { clean(actor); return }
  const context = canvas.getContext('webgl2', { alpha: true, antialias: true })
  if (!context) { clean(actor); return }
  const renderer = new WebGLRenderer({ canvas, context, alpha: true, antialias: true })
  const scene = new Scene()
  scene.add(actor)
  const camera = new OrthographicCamera(-.65, .65, .65, -.65, .01, 10)
  camera.position.set(0, 1.27, 3)
  scene.add(new HemisphereLight(0xfff4ff, 0x8875f9, 1.2))
  function light(color, intensity, x, y, z) {
    const key = new DirectionalLight(color, intensity)
    key.position.set(x, y, z)
    scene.add(key)
    return key
  }
  light(0xffe2d5, 1.75, -3, 4, 4)
  light(0xb6ccff, .62, 3, 1, 3)
  light(0x7655ff, 4.8, -2, 1, -2)
  const rim = light(0x51dfff, 4, 2, 1.5, -2)
  const hair = actor.getObjectByName('Hair').material
  hair.alphaTest = .035
  hair.depthWrite = false
  hair.roughness = .88
  // Tint the neutral fabric while keeping the shirt and pinstripes light.
  const suit = actor.getObjectByName('Outfit_formal').material
  suit.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `
      #include <map_fragment>
      float highlight = smoothstep(0.45, 0.86, diffuseColor.g);
      diffuseColor.rgb *= mix(vec3(0.20, 0.31, 0.62), vec3(1.0), highlight);
    `)
  }
  const face = actor.getObjectByName('Body')
  const get = name => actor.getObjectByName('mixamorig' + name)
  const arm = { upper: get('LeftArm'), lower: get('LeftForeArm'), wrist: get('LeftHand'), finger: get('LeftHandMiddle1') }
  const head = get('Head')
  const mixer = new AnimationMixer(actor)
  const actions = ['Idle', 'Think', 'Confident', 'Walk', 'Wave'].map(name => {
    const clip = gltf.animations.find(item => item.name === name)
    return mixer.clipAction(clip).setEffectiveWeight(name === 'Idle' ? 1 : 0).play()
  })
  const dots = []
  for (let i=0; i<620; i++) {
    const angle = i * 2.39996
    const radius = .37 + .24 * Math.sin(i * 19.7) ** 2
    dots.push(Math.cos(angle)*radius, Math.sin(angle)*radius, -.36+.24*Math.sin(i*7.4))
  }
  const dust = new Points(new BufferGeometry().setAttribute('position', new Float32BufferAttribute(dots,3)),
    new PointsMaterial({ color: 0x93cfff, size: 1.65, transparent: true, opacity: .65, blending: AdditiveBlending, depthWrite: false }))
  dust.position.y = 1.29
  scene.add(dust)
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  let visible = false, frame, last = 0, elapsed = 0, cursor = 0
  const pointer = e => { cursor = e.clientX / window.innerWidth - .5 }
  function render(now) {
    const dt = reduced.matches ? 0 : Math.min(.06, Math.max(0, now-last)/1000)
    elapsed += dt
    last = now
    const progress = story?.current ?? 0
    const think = Math.max(0, 1 - Math.abs(progress-1))
    const confident = Math.max(0, progress-1)
    const hold = pose?.current.hold ?? 0
    const pull = pose?.current.pull ?? 0
    const walk = pose?.current.walk ?? 0
    const greeting = story && !reduced.matches
      ? (1 - MathUtils.smoothstep(elapsed, 3.7, 5.1)) * (1 - Math.min(progress * 2, 1))
      : 0
    actions[4].weight = greeting
    actions[0].weight = Math.max(0, 1-think-confident-walk-greeting)
    actions[1].weight = think
    actions[2].weight = confident
    actions[3].weight = walk
    // Use the intro clock for both footfalls and travel, even on slow GPUs.
    actions[3].paused = true
    actions[3].time = (pose?.current.time ?? 0) % actions[3].getClip().duration
    mixer.update(dt)
    actor.rotation.y = pose ? .18 + hold*.48 + walk*1.29 : -.28 + .49*think + .22*confident
    const hips = get('Hips')
    hips.position.x = 0
    hips.position.z = 0
    actor.updateMatrixWorld(true)
    const look = reduced.matches ? 0 : cursor*.18
    const turn = new Quaternion().setFromAxisAngle(up, look - actor.rotation.y*.48*(1-walk) + hold*.53)
    const parent = head.parent.getWorldQuaternion(new Quaternion())
    head.quaternion.premultiply(parent.clone().invert().multiply(turn).multiply(parent))
    if (hold > 0) grip(arm, new Vector3(.49-.25*pull,1.27,.12+.19*pull),hold)
    const blink = Math.max(0, 1-Math.abs(elapsed%4.18-2.7)*9)
    for (const side of ['Left','Right']) {
      const shapes = face.morphTargetDictionary
      if (shapes) {
        face.morphTargetInfluences[shapes['eyeBlink'+side]] = blink
        face.morphTargetInfluences[shapes['mouthSmile'+side]] = .22 + .28*confident
      }
    }
    const entry = reduced.matches ? 0 : Math.max(0,1-elapsed/1.65)**3
    const wide = pose?.current.wide ?? 0
    camera.zoom = pose ? 1.3 / (1.3 + .66 * wide) : compact ? 1.38 : 1.16 + .26*think - .12*confident - entry*.31
    camera.position.y = pose ? 1.27 - .38 * wide : compact ? 1.41 : 1.36+.095*think-.06*confident-entry*.12
    camera.updateProjectionMatrix()
    rim.intensity = 4 + 2*hold + .4*Math.sin(elapsed)
    dust.rotation.z = elapsed*.04 + progress*.54
    dust.rotation.y = Math.sin(elapsed*.4)*.18
    dust.material.opacity = (.42 + .25*think) * (1-wide)
    renderer.render(scene,camera)
  }
  function loop(now) {
    if (now-last >= 32) render(now)
    frame = requestAnimationFrame(loop)
  }
  function update() {
    cancelAnimationFrame(frame)
    if (!visible || document.hidden) return
    render(performance.now())
    if (!reduced.matches) frame = requestAnimationFrame(loop)
  }
  const resize = new ResizeObserver(() => {
    const size = Math.min(compact && !pose ? 460 : 1024, Math.round(canvas.clientWidth * Math.min(devicePixelRatio,2)))
    if (size > 0) { renderer.setSize(size,size,false); update() }
  })
  const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; update() })
  // On mobile the walking actor starts outside the viewport.
  observer.observe(pose ? canvas.closest('.docking') : canvas)
  resize.observe(canvas)
  window.addEventListener('pointermove',pointer)
  document.addEventListener('visibilitychange',update)
  reduced.addEventListener('change',update)
  render(performance.now())
  canvas.dataset.ready = 'true'
  return () => {
    cancelAnimationFrame(frame)
    observer.disconnect()
    resize.disconnect()
    window.removeEventListener('pointermove',pointer)
    document.removeEventListener('visibilitychange',update)
    reduced.removeEventListener('change',update)
    mixer.stopAllAction()
    clean(scene)
    renderer.dispose()
    delete canvas.dataset.ready
  }
}
