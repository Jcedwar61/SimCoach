// Places the cars and the camera for one moment of the drive and draws it. Car space: +z ahead, +x to the left.
const { at, makeCar, camera, scene, sun, SUN, renderer, THREE } = window.api;
const me = makeCar(0x1553c4, true), rivals = [0xf2a516, 0xd8dde2, 0xc22a22].map((c) => makeCar(c, false)), all = [me, ...rivals];
all.forEach((c) => scene.add(c.car));
const up = new THREE.Vector3(0, 1, 0), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0);
function put(car, D, lat, latAhead) {
  const a = at(D, lat, 0.12), b = at(D + 3, latAhead, 0.12), f = b.clone().sub(a).normalize(), r = f.clone().cross(up).normalize(), u = r.clone().cross(f);
  car.position.copy(a); car.quaternion.setFromRotationMatrix(M.makeBasis(r.clone().negate(), u, f)); return { a, f, r, u };
}
// the dash: revs, speed, gear and lap of the moment
const cv = document.createElement('canvas'); cv.width = 512; cv.height = 192;
const cx = cv.getContext('2d'), dash = new THREE.CanvasTexture(cv); dash.colorSpace = THREE.SRGBColorSpace;
const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.235, 0.088), new THREE.MeshBasicMaterial({ map: dash, toneMapped: false }));
screen.position.set(0, 0.752, 1.185); screen.rotation.set(0.33, Math.PI, 0); me.car.add(screen);
function drawDash(o) {
  cx.fillStyle = '#05080b'; cx.fillRect(0, 0, 512, 192); const n = 15, lit = Math.round((o.rpm - 5200) / 3600 * n);
  for (let i = 0; i < n; i++) { cx.fillStyle = i < lit ? (i < 7 ? '#34d399' : i < 12 ? '#fbbf24' : '#f87171') : '#1a222b'; cx.fillRect(12 + i * 32.8, 12, 27, 20); }
  cx.fillStyle = '#eef3f7'; cx.textAlign = 'center'; cx.font = '700 128px Inter, sans-serif'; cx.fillText(o.gear, 256, 160);
  cx.font = '700 62px Inter, sans-serif'; cx.fillText(Math.round(o.kmh), 96, 128); cx.fillText('L' + o.lap, 416, 128);
  cx.fillStyle = '#7f8c99'; cx.font = '600 22px Inter, sans-serif'; cx.fillText('km/h', 96, 162); cx.fillText('lap', 416, 162); dash.needsUpdate = true;
}
const wheel = me.parts.InteriorSteeringCylinder, wheel0 = wheel.quaternion.clone();
const rolling = all.map((c) => ['WheelFrontL', 'WheelFrontR', 'WheelRearL', 'WheelRearR'].map((n) => c.parts[n]).filter(Boolean).map((o) => [o, o.quaternion.clone()]));
const X = new THREE.Vector3(1, 0, 0);
// where the camera is, and what it looks at, in car space
const CAMS = {
  cockpit: (o) => ({ eye: [o.g * 0.012, 1.03 + o.bump, 0.42], look: [-o.steer * 0.012, 0.78 + o.bump * 2 + o.long * 0.03, 10], fov: 66 }),
  chase: (o) => ({ eye: [o.steer * 0.006, 1.95, -5.6 - o.kmh * 0.003], look: [-o.steer * 0.02, 0.75, 10], fov: 60 }),
  nose: () => ({ eye: [2.3, 1.05, 6.2], look: [0.2, 0.62, 0], fov: 44 }),
  side: () => ({ eye: [-4.6, 1.2, 2.2], look: [1.2, 0.6, 0.6], fov: 52 }),
};
let shown;
window.frame = (o) => {
  drawDash(o);
  wheel.quaternion.copy(wheel0).multiply(Q.setFromAxisAngle(Y, (17 - o.steer) * Math.PI / 180));
  if (o.cam !== shown) { me.car.traverse((n) => { if (n.isMesh && n.material.name !== 'Glass') n.castShadow = o.cam !== 'cockpit'; }); shown = o.cam; }   // its own shadow would black out the cockpit
  const g = put(me.car, o.D, o.lat, o.lat2);
  me.car.rotateZ(-o.g * 0.014); me.car.rotateX(-o.long * 0.012);
  rivals.forEach((r, i) => { const v = o.rivals[i]; r.car.visible = !!v && Math.abs(v[0]) < 420; if (r.car.visible) put(r.car, o.D + v[0], v[1], v[2]); });
  rolling.forEach((w) => w.forEach(([n, q]) => n.quaternion.copy(q).multiply(Q.setFromAxisAngle(X, (o.D / 0.36) % (2 * Math.PI)))));
  all.forEach((c) => (c.parts.brake || []).forEach((m) => { m.emissiveIntensity = o.brk > 0.08 ? 7 : 0.8; }));
  me.car.updateMatrixWorld(true);
  const c = CAMS[o.cam](o), p = new THREE.Vector3(...c.eye).applyMatrix4(me.car.matrixWorld), q = new THREE.Vector3(...c.look).applyMatrix4(me.car.matrixWorld);
  camera.fov = c.fov; camera.updateProjectionMatrix(); camera.up.copy(o.cam === 'cockpit' ? new THREE.Vector3(0, 1, 0).transformDirection(me.car.matrixWorld) : g.u);
  camera.position.copy(p); camera.lookAt(q); scene.getObjectByName('dome').position.copy(p);
  sun.target.position.copy(g.a).addScaledVector(g.f, 40); sun.position.copy(sun.target.position).addScaledVector(SUN, 200);
  renderer.render(scene, camera);
};
