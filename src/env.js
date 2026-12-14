import * as THREE from 'three';

// Shared sky state for every shader that reflects or scatters the sky (sky dome, water, window glass).
// The sky fills these once per frame in sky.update(); materials hold the same uniform objects, so nothing is copied.
export const ENV = {
  uSkyTop: { value: new THREE.Color('#5c8fcf') },
  uSkyHor: { value: new THREE.Color('#dde3e2') },
  uSunCol: { value: new THREE.Color('#fff1df') },
  uSunDir: { value: new THREE.Vector3(0, 1, 0) },
  uSunI: { value: 2.6 },
  uNight: { value: 0 },
  uTime: { value: 0 },
};

/** GLSL: the sky seen along a world direction (no clouds). Ground below the horizon is a dim earth tone. */
export const SKY_GLSL = /* glsl */ `
uniform vec3 uSkyTop, uSkyHor, uSunCol, uSunDir; uniform float uSunI, uNight, uTime;
vec3 envSky(vec3 d) {
  float e = d.y;
  vec3 col = mix(uSkyHor, uSkyTop, pow(clamp(e, 0.0, 1.0), 0.42));
  float s = max(dot(d, uSunDir), 0.0);
  col += uSunCol * (pow(s, 6.0) * 0.18 + pow(s, 64.0) * 0.25) * (1.0 - uNight);
  vec3 earth = uSkyHor * vec3(0.42, 0.40, 0.34);
  return mix(col, earth, smoothstep(0.0, -0.12, e));
}
// Sun specular for a mirror-like surface along reflected direction r.
vec3 envGlint(vec3 r, float sharp) {
  float s = max(dot(r, uSunDir), 0.0);
  return uSunCol * (pow(s, sharp) * 6.0 + pow(s, sharp * 0.08) * 0.25) * uSunI * 0.4 * (1.0 - uNight) * step(0.0, uSunDir.y);
}`;
