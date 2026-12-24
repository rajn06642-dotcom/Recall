import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm'
import { damp } from 'maath/easing'

// Mira's authored gestures run against VRM 1.0 normalized bones in metres.
const v = (...args) => new THREE.Vector3(...args)
const quat = () => new THREE.Quaternion()
const clamp = THREE.MathUtils.clamp
const sin = Math.sin
const direction = (s, axis, palm) => {
  const x = v(...axis)
    .normalize()
    .multiplyScalar(s)
  const z = x
    .clone()
    .cross(v(...palm).negate())
    .normalize()
  const y = z.clone().cross(x)
  return quat().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z))
}
function choreography(elapsed) {
  const smooth = (a, b) => THREE.MathUtils.smoothstep(elapsed, a, b)
  const reach = smooth(1.83, 2.43)
  const pull = smooth(2.43, 3.31)
  const release = smooth(3.31, 4.15)
  return { elapsed, reach, pull, release, grip: reach * (1 - release) }
}

// Four alternating steps, a weight shift back while pulling, then face the learner.
function stride(bone, root, motion) {
  const { elapsed, reach, pull, release } = motion
  const phase = Math.PI * 4 * Math.min(1, elapsed / 1.95)
  const walk = 1 - THREE.MathUtils.smoothstep(elapsed, 1.55, 2.03)
  const back = sin(Math.PI * pull)
  root.rotation.y = (1.36 - .94 * reach - .25 * pull) * (1 - release)
  root.position.y = -.034 * walk * Math.cos(phase) ** 2 - .024 * back
  bone('hips').rotation.y = .105 * Math.cos(phase) * walk
  bone('spine').rotation.x += .055 * walk - .09 * back
  for (const [side, sign] of [['left', 1], ['right', -1]]) {
    const swing = sign * Math.cos(phase) * walk
    const lift = Math.max(0, -sign * sin(phase)) * walk
    const retreat = Math.max(0, -sign * sin(2 * Math.PI * pull))
    // Move the right foot first, then bring the left foot across as the panel opens.
    const footTravel = THREE.MathUtils.smoothstep(pull, sign < 0 ? 0 : .5, sign < 0 ? .5 : 1)
    const lateral = .4 * (pull - footTravel)
    const bend = .68 * lift + .44 * retreat + .08 * walk
    const hip = -.29 * swing - bend * .55 + sign * .17 * back
    bone(side + 'UpperLeg').rotation.set(hip, 0, lateral)
    bone(side + 'Foot').rotation.z = -lateral
    bone(side + 'LowerLeg').rotation.x = bend
    bone(side + 'Foot').rotation.x = -hip - bend + .23 * lift
    bone(side + 'UpperArm').rotateOnWorldAxis(v(1, 0, 0), .36 * swing)
  }
}

function rig(vrm) {
  const bone = (name) => vrm.humanoid.getNormalizedBoneNode(name)
  const animateArm = (side, sign) => {
    const arm = bone(side + 'UpperArm'),
      elbow = bone(side + 'LowerArm'),
      wrist = bone(side + 'Hand')
    function pose(axis, forearm, palm, hand = forearm) {
      const upper = direction(sign, axis, [-sign, -0.25, 0.06])
      const lower = direction(sign, forearm, palm)
      const tip = direction(sign, hand, palm)
      return [upper, upper.clone().invert().multiply(lower), lower.clone().invert().multiply(tip)]
    }
    const rest = pose([sign * 0.26, -1, 0.01], [-sign * 0.09, -1, 0.32], [-sign, -0.02, -0.12])
    const greeting = pose(
      [sign * 0.63, -0.82, 0.38],
      [sign * 0.29, 0.86, 0.55],
      [0, -0.25, 1],
      [sign * 0.1, 1, 0.15],
    )
    const present = pose(
      [sign * 0.48, -0.93, 0.18],
      [sign * 0.76, 0.48, 0.52],
      [-sign * 0.18, 1, 0.12],
      [sign * 0.94, 0.18, 0.24],
    )
    const grasp = pose([.75, -.82, .04], [.96, .13, .1], [0, -.2, 1], [1, .1, 0])
    const fingers = ['Index', 'Middle', 'Ring', 'Little'].map((f) =>
      ['Proximal', 'Intermediate', 'Distal'].map((n) => bone(side + f + n)),
    )
    return (t, wave, show, grip = 0) => {
      const gesture = greeting.map((q, i) => q.clone().slerp(present[i], show / (wave + show || 1)))
      const weight = Math.min(1, wave + show)
      ;[arm, elbow, wrist].forEach((joint, i) =>
        joint.quaternion.copy(rest[i]).slerp(gesture[i], weight).slerp(grasp[i], grip),
      )
      wrist.rotateY(sign * wave * 0.32 * sin(t * 9.8))
      fingers.forEach((chain, i) =>
        chain.forEach((f, j) => {
          if (!f) return
          f.rotation.z = -sign * ((0.115 + 0.035 * i) * (1 - weight) + 0.036 + .68 * grip)
          f.rotation.y = j === 0 ? sign * (i - 1.4) * (0.018 + 0.084 * wave) : 0
        }),
      )
    }
  }
  const left = animateArm('left', 1),
    right = animateArm('right', -1)
  const head = bone('head'),
    neck = bone('neck'),
    chest = bone('chest'),
    spine = bone('spine')
  const state = { x: 0, y: 0, away: 0, think: 0, show: 0, wave: 0, answer: 0 }
  const expr = vrm.expressionManager
  return (time, dt, mood, elapsed, pointer, motion) => {
    const ease = (key, end, smooth = 0.28) =>
      damp(state, key, end, smooth, dt, Infinity, undefined, 0.0001)
    const waving = mood === 'wave' && elapsed < 1.95
    // Begin in the same raised-hand pose as the landing poster.
    if (waving && elapsed === 0) state.wave = 1
    ease('x', pointer.x, 0.19)
    ease('y', pointer.y, 0.21)
    ease('away', Number(mood === 'privacy'), 0.18)
    ease('think', Number(mood === 'thinking'))
    ease('show', motion ? motion.release : Number(mood === 'present'), 0.19)
    ease('wave', Number(waving), 0.24)
    ease('answer', Number(mood === 'answer' && elapsed < 2.7), 0.19)
    const { away, think, show, wave, answer } = state
    const attention = motion ? motion.reach * (1 - motion.release) : 0
    const yaw = THREE.MathUtils.lerp(
      state.x * 0.46 + 0.045 * sin(0.96 * time) + 0.31 * show - 0.25 * think + .52 * attention,
      -0.98,
      away,
    )
    const pitch =
      state.y * 0.19 +
      0.02 * sin(time * 1.31) -
      0.14 * think +
      0.06 * answer * sin(5 * time) -
      0.055 * away + .16 * attention
    spine.rotation.set(
      0.008 * sin(time * 1.86),
      0.11 * show + 0.036 * sin(time * 0.69),
      0.014 * sin(time * 0.82),
    )
    chest.rotation.set(0.015 * sin(time * 1.86), -0.025 - 0.1 * away, -0.018 * wave)
    neck.rotation.set(pitch * 0.29, yaw * 0.27, 0.015 * sin(time * 1.57))
    head.rotation.set(pitch * 0.71, yaw * 0.73, 0.065 * wave - 0.118 * think + 0.022 * sin(time * 0.95))
    left(time, 0, show, motion?.grip)
    right(time, wave, 0)
    stride(bone, vrm.scene, motion || { elapsed: 5, reach: 1, pull: 1, release: 1 })
    const cycle = time % 9.3
    const blink = Math.max(
      0,
      1 - Math.min(Math.abs(cycle - 3.21), Math.abs(cycle - 6.88), Math.abs(cycle - 7.23)) / 0.108,
    )
    expr.setValue('blink', Math.max(blink, away))
    expr.setValue('relaxed', (0.32 + 0.32 * wave) * (1 - away) * (1 - blink))
    expr.setValue('happy', 0.13 * wave * (1 - blink))
    expr.setValue('aa', answer * (0.17 + 0.13 * sin(17 * time)))
    expr.setValue('oh', Math.max(0, sin(10 * time)) * 0.13 * answer)
    vrm.update(dt)
  }
}
export async function mountMira(canvas, bytes, options, signal) {
  const loader = new GLTFLoader().register((parser) => new VRMLoaderPlugin(parser))
  const {
    userData: { vrm },
  } = await loader.parseAsync(bytes, '')
  if (signal.aborted) {
    VRMUtils.deepDispose(vrm.scene)
    return
  }
  let renderer
  try {
    VRMUtils.removeUnnecessaryVertices(vrm.scene)
    VRMUtils.combineSkeletons(vrm.scene)
    vrm.scene.traverse((obj) => {
      obj.frustumCulled = false
    })
    const pose = rig(vrm)
    const scene = new THREE.Scene()
    scene.add(vrm.scene, new THREE.HemisphereLight(0xfff6ff, 0xe5d9ff, 1.25))
    const key = new THREE.DirectionalLight(0xfff7eb, 1.45)
    key.position.set(-1.5, 2, 3)
    const rim = new THREE.DirectionalLight(0xb0beff, 1.12)
    rim.position.set(2, 1, -1)
    scene.add(key, rim)
    const camera = new THREE.OrthographicCamera(-0.5, 0.5, 0.5, -0.5, 0.01, 12)
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'low-power',
    })
    renderer.setClearColor(0, 0)
    const hand = vrm.humanoid.getRawBoneNode('leftMiddleProximal')
    const point = v()
    function frameCamera(full) {
      const height = .92 + .85 * full
      camera.top = height / 2
      camera.bottom = -camera.top
      camera.right = camera.top
      camera.left = -camera.top
      const presenting = options.onStep || options.mood === 'present' || options.mood === 'privacy'
      camera.position.set(presenting ? .094 * (1 - full) : 0, 1.685 - camera.top, 3.1)
      camera.updateProjectionMatrix()
      camera.updateMatrixWorld()
    }
    const size = () => {
      const w = canvas.clientWidth,
        h = canvas.clientHeight
      if (!w || !h) return
      const scale = Math.min(2, Math.max(options.compact ? 1.35 : 1.65, devicePixelRatio || 1), 1200 / Math.max(w, h))
      const width = Math.round(w * scale), height = Math.round(h * scale)
      if (canvas.width !== width || canvas.height !== height) renderer.setSize(width, height, false)
    }
    size()
    let t = 0,
      elapsed = 0,
      previous = 0,
      frame,
      warmed = false,
      visible = true,
      disposed = false,
      gesture
    const pointer = { x: 0, y: 0 }
    function track(e) {
      if (!visible || e.pointerType === 'touch') return
      const b = canvas.getBoundingClientRect()
      pointer.x = clamp((e.clientX - b.left - b.width / 2) / Math.max(b.width * 0.65, 220), -1, 1)
      pointer.y = clamp((e.clientY - b.top - b.height * 0.32) / Math.max(b.height * 0.65, 210), -1, 1)
    }
    const reset = () => {
      pointer.x = pointer.y = 0
    }
    const tick = (now) => {
      if (disposed || !canvas.isConnected || document.hidden || (!visible && !options.onStep)) return
      frame = requestAnimationFrame(tick)
      if (now - previous + 1 < 1000 / (options.compact ? 24 : 36)) return
      const dt = clamp((now - previous) / 1000, 0.001, 0.08)
      previous = now
      t += dt
      if (gesture !== options.key) {
        gesture = options.key
        elapsed = 0
      }
      elapsed += dt
      const motion = options.onStep ? choreography(elapsed) : null
      frameCamera(motion ? 1 - motion.release : 0)
      pose(t, dt, options.mood, elapsed, pointer, motion)
      if (motion) {
        hand.getWorldPosition(point).project(camera)
        options.onStep({ ...motion, hand: point })
      }
      renderer.render(scene, camera)
    }
    const restart = () => {
      previous = performance.now()
      cancelAnimationFrame(frame)
      if (warmed && (visible || options.onStep) && !document.hidden && !disposed) frame = requestAnimationFrame(tick)
    }
    options.restart = () => {
      gesture = undefined
      visible = true
      reset()
      size()
      restart()
    }
    const resize = new ResizeObserver(size)
    resize.observe(canvas)
    const visibility = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      restart()
    })
    visibility.observe(canvas)
    window.addEventListener('pointermove', track, { passive: true })
    document.documentElement.addEventListener('pointerleave', reset)
    document.addEventListener('visibilitychange', restart)
    const destroy = () => {
      if (disposed) return
      disposed = true
      cancelAnimationFrame(frame)
      visibility.disconnect()
      resize.disconnect()
      document.removeEventListener('visibilitychange', restart)
      window.removeEventListener('pointermove', track)
      document.documentElement.removeEventListener('pointerleave', reset)
      VRMUtils.deepDispose(vrm.scene)
      renderer.dispose()
    }
    signal.addEventListener('abort', destroy, { once: true })
    frameCamera(options.onStep ? 1 : 0)
    pose(0, 0.016, options.mood, 0, pointer, options.onStep ? choreography(0) : null)
    await renderer.compileAsync(scene, camera)
    if (disposed) return
    renderer.render(scene, camera)
    warmed = true
    restart()
  } catch (error) {
    if (!signal.aborted) {
      VRMUtils.deepDispose(vrm.scene)
      renderer?.dispose()
    }
    throw error
  }
}
