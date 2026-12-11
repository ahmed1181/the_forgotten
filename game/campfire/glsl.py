"""GLSL for THE LAST CAMPFIRE's outdoor renderer (OpenGL 3.3 core).

Forked from the Phase 0 benchmark (tools/bench/bench_glsl.py, frozen). Every scene program shares one
uniform block `Frame` (fragment shaders read it; vertex shaders get the same values as plain uniforms -
see VS_HEADER at the end and BUG-001 in docs/BUGS.md) and the same lighting code: PBR-lite (GGX
specular + Lambert), a hemisphere ambient, the moon (directional, shadow-mapped), the campfire (point,
flickering), four extra unshadowed point lights (lanterns, lit windows), the flashlight (spot with a
cookie), and analytic height fog with in-scattering. Post: SSAO, bloom, god rays, filmic tone mapping,
colour grading, FXAA, and the optional retro (low-res, snapped, dithered) look.
"""

HEADER = """
#version 330 core
layout(std140) uniform Frame {
    mat4 uView; mat4 uProj; mat4 uViewProj; mat4 uShadowMat; mat4 uInvViewProj;
    vec4 uCam;       // xyz eye, w time
    vec4 uMoonDir;   // xyz toward the moon, w shadows on
    vec4 uMoonCol;   // rgb, w shadow-map texel (uv)
    vec4 uSkyUp;     // rgb ambient from above, w frost
    vec4 uSkyDown;   // rgb ambient from below, w wetness
    vec4 uFogCol;    // rgb, w density
    vec4 uFogP;      // x height falloff, y fog base height, z moon in-scatter, w fire in-scatter
    vec4 uFirePos;   // xyz, w range
    vec4 uFireCol;   // rgb (HDR), w flicker 0..1
    vec4 uFlashPos;  // xyz, w intensity (0 = off)
    vec4 uFlashDir;  // xyz, w cos(outer)
    vec4 uFlashCol;  // rgb, w cos(inner)
    vec4 uWind;      // xy direction, z strength, w gust
    vec4 uMisc;      // x shadow taps, y retro vertex snap (0 = off), z dawn 0..1, w volumetric steps
    vec4 uClip;      // clip plane (reflection pass)
    vec4 uScreen;    // xy target size, zw 1/size
    vec4 uGlowDir;   // xyz toward the evening glow, w: > 0 dusk amount, < 0 daylight amount (as -day)
    vec4 uSil;       // a figure that casts a shadow on tent fabric: xyz feet, w strength
    vec4 uLightPos[4];   // extra point lights: xyz, w range (0 = off)
    vec4 uLightCol[4];   // rgb (HDR)
};
const float WATER_Y = 0.0;
"""

VERT_UTIL = """
invariant gl_Position;      // the depth pre-pass and the shading pass must land on the same depth
vec4 finishClip(vec3 world) {
    gl_ClipDistance[0] = dot(vec4(world, 1.0), uClip);
    vec4 p = uViewProj * vec4(world, 1.0);
    if (uMisc.y > 0.0) {                       // retro: snap vertices to a coarse pixel grid
        vec2 g = uScreen.xy * 0.5;
        p.xy = floor(p.xy / p.w * g + 0.5) / g * p.w;
    }
    return p;
}
vec3 windSway(vec3 world, float h01, float phase, float stiffness) {
    float t = uCam.w;
    float gust = 0.6 + 0.4 * sin(t * 0.37 + phase * 0.1) * sin(t * 0.21);
    float s = uWind.z * (1.0 + uWind.w * gust) * h01 * h01 / stiffness;
    vec2 off = uWind.xy * s * (0.6 + 0.4 * sin(t * 1.7 + phase));
    off += vec2(sin(t * 2.3 + phase * 3.1), cos(t * 1.9 + phase * 2.3)) * s * 0.25;
    return world + vec3(off.x, 0.0, off.y);
}
"""

LIGHTING = """
uniform sampler2DShadow uShadow;   // unit 7

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float moonShadow(vec3 P, vec3 N) {
    if (uMoonDir.w < 0.5) return 1.0;
    vec4 s = uShadowMat * vec4(P + N * 0.06 + uMoonDir.xyz * 0.04, 1.0);
    vec3 c = s.xyz / s.w * 0.5 + 0.5;
    vec2 edge = min(c.xy, 1.0 - c.xy);
    if (edge.x < 0.0 || edge.y < 0.0 || c.z > 1.0) return 1.0;
    float fade = smoothstep(0.0, 0.08, min(edge.x, edge.y));
    float t = uMoonCol.w;
    float z = c.z - 0.0008;
    float sum;
    int taps = int(uMisc.x);
    if (taps <= 1) {
        sum = texture(uShadow, vec3(c.xy, z));
    } else if (taps <= 4) {
        sum = 0.25 * (texture(uShadow, vec3(c.xy + vec2(-0.5, -0.5) * t, z))
                    + texture(uShadow, vec3(c.xy + vec2( 0.5, -0.5) * t, z))
                    + texture(uShadow, vec3(c.xy + vec2(-0.5,  0.5) * t, z))
                    + texture(uShadow, vec3(c.xy + vec2( 0.5,  0.5) * t, z)));
    } else {
        sum = 0.0;
        for (int i = -1; i <= 1; i++)
            for (int j = -1; j <= 1; j++)
                sum += texture(uShadow, vec3(c.xy + vec2(float(i), float(j)) * t * 1.2, z));
        sum /= 9.0;
    }
    return mix(1.0, sum, fade);
}

vec3 brdf(vec3 N, vec3 V, vec3 L, vec3 albedo, float rough, vec3 radiance, float wrap) {
    float nl = dot(N, L);
    float diff = max((nl + wrap) / (1.0 + wrap), 0.0);
    if (diff <= 0.0) return vec3(0.0);
    vec3 H = normalize(V + L);
    float NdL = max(nl, 0.0), NdV = max(dot(N, V), 1e-3), NdH = max(dot(N, H), 0.0);
    float VdH = max(dot(V, H), 0.0);
    float a = rough * rough, a2 = a * a;
    float d = NdH * NdH * (a2 - 1.0) + 1.0;
    float D = a2 / (3.14159 * d * d);
    float k = (rough + 1.0) * (rough + 1.0) / 8.0;
    float G = NdL / (NdL * (1.0 - k) + k) * NdV / (NdV * (1.0 - k) + k);
    float F = 0.04 + 0.96 * pow(1.0 - VdH, 5.0);
    float spec = D * G * F / (4.0 * NdV * NdL + 1e-3);
    return ((1.0 - F) * albedo / 3.14159 * diff + spec * NdL) * radiance;
}

float cookie(vec3 L, vec3 dir) {
    // a real flashlight is not a clean disc: a bright hot spot, a darker ring, a soft outer halo
    float c = dot(-L, dir);
    float r = sqrt(max(0.0, 1.0 - c * c)) / max(c, 0.05);
    float ring = 0.85 + 0.15 * sin(r * 70.0);
    float hot = 0.75 + 1.1 * exp(-r * r * 220.0);
    return ring * hot;
}

vec3 shade(vec3 P, vec3 N, vec3 albedo, float rough, float ao, float wrap) {
    vec3 V = normalize(uCam.xyz - P);
    float up = N.y * 0.5 + 0.5;
    vec3 col = albedo * mix(uSkyDown.rgb, uSkyUp.rgb, up) * ao;
    col += brdf(N, V, uMoonDir.xyz, albedo, rough, uMoonCol.rgb * moonShadow(P, N), wrap);
    vec3 Lf = uFirePos.xyz - P;
    float df = length(Lf);
    if (df < uFirePos.w) {
        float att = 1.0 / (1.0 + df * df * 0.55) * (1.0 - smoothstep(uFirePos.w * 0.35, uFirePos.w, df));
        col += brdf(N, V, Lf / df, albedo, rough, uFireCol.rgb * att, wrap);
        col += albedo * uFireCol.rgb * att * 0.06 * ao;          // a little bounce from the ground
    }
    if (uFlashPos.w > 0.0) {
        vec3 Ls = uFlashPos.xyz - P;
        float ds = length(Ls);
        vec3 L = Ls / ds;
        float cone = smoothstep(uFlashDir.w, uFlashCol.w, dot(-L, uFlashDir.xyz));
        if (cone > 0.0) {
            float att = uFlashPos.w / (1.0 + ds * ds * 0.045);
            col += brdf(N, V, L, albedo, rough, uFlashCol.rgb * att * cone * cookie(L, uFlashDir.xyz), wrap * 0.5);
        }
    }
    for (int i = 0; i < 4; i++) {              // lanterns and lit windows (no shadows)
        vec4 lp = uLightPos[i];
        if (lp.w <= 0.0) continue;
        vec3 Ll = lp.xyz - P;
        float dl = length(Ll);
        if (dl >= lp.w) continue;
        float att = 1.0 / (1.0 + dl * dl * 0.9) * (1.0 - smoothstep(lp.w * 0.4, lp.w, dl));
        col += brdf(N, V, Ll / dl, albedo, rough, uLightCol[i].rgb * att, wrap);
    }
    return col;
}

// light arriving at a point from every source regardless of the surface direction (for thin fabric
// lit from behind: the tent glows when the fire or a lantern is on the other side)
vec3 lightThrough(vec3 P) {
    vec3 sum = vec3(0.0);
    float df = length(uFirePos.xyz - P);
    if (df < uFirePos.w)
        sum += uFireCol.rgb / (1.0 + df * df * 0.55) * (1.0 - smoothstep(uFirePos.w * 0.35, uFirePos.w, df));
    for (int i = 0; i < 4; i++) {
        vec4 lp = uLightPos[i];
        if (lp.w <= 0.0) continue;
        float dl = length(lp.xyz - P);
        if (dl >= lp.w) continue;
        float att = 1.0 / (1.0 + dl * dl * 0.9) * (1.0 - smoothstep(lp.w * 0.4, lp.w, dl));
        // a figure standing between this light and the fabric casts its shadow on it
        float sh = 1.0;
        if (uSil.w > 0.0) {
            vec3 a = lp.xyz, b = P;
            vec3 f0 = uSil.xyz + vec3(0.0, 0.1, 0.0), f1 = uSil.xyz + vec3(0.0, 1.75, 0.0);
            // closest approach between the light ray and the body's axis (a capsule, 0.24 m)
            vec3 u = b - a, v = f1 - f0, w = a - f0;
            float A = dot(u, u), B = dot(u, v), C = dot(v, v), D = dot(u, w), E = dot(v, w);
            float den = max(A * C - B * B, 1e-5);
            float s = clamp((B * E - C * D) / den, 0.0, 1.0);
            float t = clamp((A * E - B * D) / den, 0.0, 1.0);
            float dist = length((a + u * s) - (f0 + v * t));
            float head = smoothstep(0.85, 1.0, t);               // a narrower head and a hat brim
            float r = mix(0.26, 0.16, head);
            sh = 1.0 - uSil.w * (1.0 - smoothstep(r - 0.05, r + 0.05, dist)) * step(0.05, s) * step(s, 0.98);
        }
        sum += uLightCol[i].rgb * att * sh;
    }
    return sum;
}

vec3 applyFog(vec3 col, vec3 P) {
    vec3 d = P - uCam.xyz;
    float dist = length(d);
    vec3 dir = d / max(dist, 1e-4);
    float fh = uFogP.x;
    float y0 = uCam.y - uFogP.y;
    float k = (abs(d.y) > 0.01) ? (1.0 - exp(-fh * d.y)) / (fh * d.y) : 1.0;
    float amount = uFogCol.w * exp(-fh * y0) * dist * k;
    float f = 1.0 - exp(-max(amount, 0.0));
    float m = pow(max(dot(dir, uMoonDir.xyz), 0.0), 8.0);
    vec3 fc = uFogCol.rgb + uMoonCol.rgb * m * uFogP.z;
    vec3 outc = mix(col, fc, f);
    // the fire's glow hanging in the fog: closest point of the view ray to the fire
    vec3 tf = uFirePos.xyz - uCam.xyz;
    float t = clamp(dot(tf, dir), 0.0, dist);
    float g = 1.0 / (1.0 + dot(tf - dir * t, tf - dir * t) * 0.12);
    outc += uFireCol.rgb * g * uFogP.w * (1.0 - exp(-dist * 0.08));
    for (int i = 0; i < 4; i++) {              // lantern halos hanging in the fog (a light bobbing in the dark)
        vec4 lp = uLightPos[i];
        if (lp.w <= 0.0) continue;
        vec3 tl = lp.xyz - uCam.xyz;
        float tt = clamp(dot(tl, dir), 0.0, dist);
        vec3 off = tl - dir * tt;
        outc += uLightCol[i].rgb * (0.02 / (1.0 + dot(off, off) * 6.0)) * (1.0 - exp(-tt * 0.3));
    }
    // the flashlight beam in the fog (a few steps along the ray, only inside the cone)
    int steps = int(uMisc.w);
    if (uFlashPos.w > 0.0 && steps > 0) {
        float acc = 0.0;
        float len = min(dist, 22.0);
        float jitter = hash12(gl_FragCoord.xy);
        for (int i = 0; i < 12; i++) {
            if (i >= steps) break;
            float s = (float(i) + jitter) / float(steps) * len;
            vec3 q = uCam.xyz + dir * s;
            vec3 Ls = q - uFlashPos.xyz;
            float ds = length(Ls);
            float cone = smoothstep(uFlashDir.w, uFlashCol.w, dot(Ls / max(ds, 1e-3), uFlashDir.xyz));
            acc += cone / (1.0 + ds * ds * 0.06);
        }
        outc += uFlashCol.rgb * uFlashPos.w * acc / float(steps) * len * uFogCol.w * 0.07;
    }
    return outc;
}

vec3 skyColor(vec3 d, float detail) {
    float h = d.y;
    vec3 zen = vec3(0.0025, 0.004, 0.011);
    vec3 hor = vec3(0.012, 0.016, 0.026);
    vec3 dawnDir = normalize(vec3(0.9, 0.05, -0.45));
    float dawn = uMisc.z;
    hor = mix(hor, vec3(0.32, 0.17, 0.10), dawn * pow(max(dot(d, dawnDir), 0.0), 2.0));
    zen = mix(zen, vec3(0.06, 0.09, 0.16), dawn);
    // dusk: the sun has just gone down behind the hills - an amber band low in the west that fades
    // through rose to a deep blue overhead, and a cool blue on the opposite side
    float dusk = max(uGlowDir.w, 0.0), day = max(-uGlowDir.w, 0.0);
    if (day > 0.0) {                    // daylight: the sky takes its colours from the ambient light and the haze
        hor = mix(hor, mix(uFogCol.rgb, uSkyUp.rgb, 0.25) * 1.15, day);
        zen = mix(zen, uSkyUp.rgb * vec3(0.95, 1.05, 1.3), day);
    }
    if (dusk > 0.0) {
        vec2 g2 = normalize(uGlowDir.xz);
        vec2 h2 = normalize(d.xz + 1e-5);
        float facing = max(dot(g2, h2), 0.0);
        float low = exp(-max(h, 0.0) * 9.0);
        vec3 band = mix(vec3(0.20, 0.10, 0.11), vec3(0.95, 0.42, 0.14), pow(facing, 3.0)) * low;
        vec3 duskZen = vec3(0.035, 0.05, 0.12);
        vec3 duskHor = vec3(0.10, 0.10, 0.16) + band;
        hor = mix(hor, duskHor, dusk);
        zen = mix(zen, duskZen, dusk);
    }
    vec3 c = mix(hor, zen, pow(clamp(h, 0.0, 1.0), 0.45));
    if (h < 0.0) c = hor * 0.55;
    float md = dot(d, uMoonDir.xyz);
    c += uMoonCol.rgb * (smoothstep(0.99955, 0.9997, md) * mix(60.0, 5.0, day)
                         + pow(max(md, 0.0), 90.0) * mix(1.2, 0.35, day) + pow(max(md, 0.0), 6.0) * mix(0.12, 0.05, day));
    if (detail > 0.5 && h > 0.0) {
        vec3 q = floor(d * 260.0);
        float r = hash12(q.xy + q.z * 17.13);
        float star = smoothstep(0.9965, 1.0, r) * (0.6 + 0.4 * sin(uCam.w * 3.0 + r * 400.0));
        c += vec3(0.8, 0.85, 1.0) * star * 1.6 * smoothstep(0.02, 0.25, h) * (1.0 - dawn) * (1.0 - dusk * 0.9) * (1.0 - day);
    }
    return c;
}
"""

FRAG_HEAD = HEADER + LIGHTING

# ---------------------------------------------------------------------------------------- terrain
TERRAIN_VERT = HEADER + VERT_UTIL + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
out vec3 vP; out vec3 vN;
void main() {
    vP = aPos; vN = aNrm;
    gl_Position = finishClip(aPos);
}
"""

TERRAIN_FRAG = FRAG_HEAD + """
in vec3 vP; in vec3 vN;
out vec4 frag;
uniform sampler2DArray uLayers;   // rgb albedo, a height: 0 grass 1 needles 2 mud 3 rock 4 gravel 5 dirt
uniform sampler2DArray uLayerN;
uniform sampler2D uSplatA;        // layer weights baked at load (terrain.Splat): grass needles mud rock
uniform sampler2D uSplatB;        // gravel dirt | canopy shade | trunk contact AO
uniform sampler2D uNoise;
uniform float uDetail;            // 0 = one sample per layer (Low), 1 = two scales + normals
const float HALF = %HALF%;
const float SPLAT_N = %SPLAT_N%;
struct LayerPick { float la, lb, wa, wb, sca, scb; vec4 sa, sb; };
// keep the first two layers whose weight reaches `cut` (the strongest two), sampled at two scales
void pickLayer(inout LayerPick P, float wt, float layer, float scale, float cut, vec2 w, float n2) {
    if (wt < cut || P.lb >= 0.0) return;
    vec2 uv = w * scale;
    vec4 s = texture(uLayers, vec3(uv, layer));
    if (uDetail > 0.5)                         // a second, rotated scale breaks up the tiling
        s = mix(s, texture(uLayers, vec3(mat2(0.80, -0.60, 0.60, 0.80) * uv * 0.37 + 0.31, layer)), 0.3 + 0.35 * n2);
    if (P.la < 0.0) { P.la = layer; P.wa = wt; P.sca = scale; P.sa = s; }
    else { P.lb = layer; P.wb = wt; P.scb = scale; P.sb = s; }
}
void main() {
    vec3 N = normalize(vN);
    vec2 w = vP.xz;
    float n1 = texture(uNoise, w * 0.004).r;
    float n2 = texture(uNoise, w * 0.031).r;
    float n3 = texture(uNoise, w * 0.0013 + 0.5).r;
    float wts[6];
    float canopy = 0.0, trunkAO = 0.0;
    if (max(abs(w.x), abs(w.y)) < HALF) {
        vec2 suv = (w + HALF + 0.5) / SPLAT_N;
        vec4 A = texture(uSplatA, suv), B = texture(uSplatB, suv);
        wts[0] = A.r; wts[1] = A.g; wts[2] = A.b; wts[3] = A.a; wts[4] = B.r; wts[5] = B.g;
        canopy = B.b; trunkAO = B.a;
        // the road's wheel ruts and the grass strip between them (same rule as terrain.road_detail)
        float sd = abs(w.y - (%ROAD_Z%));
        float strip = (1.0 - smoothstep(%STRIP0%, %STRIP1%, sd))
                    * smoothstep(%SN1%, %SN2%, texture(uNoise, w * %SN0%).r);
        float rut = 1.0 - smoothstep(%RUT1%, %RUT2%, abs(sd - %RUT0%));
        float g = wts[4];
        wts[0] += g * strip * 0.85;
        wts[2] += g * rut * 0.35;
        wts[4] = g * (1.0 - strip * 0.85 - rut * 0.35);
    } else {                                   // the hills outside the map: forest floor and meadow
        float f = smoothstep(0.4, 0.6, n1);
        float r = smoothstep(0.2, 0.35, 1.0 - N.y);
        wts[0] = (1.0 - f) * (1.0 - r); wts[1] = f * (1.0 - r); wts[2] = 0.0; wts[3] = r; wts[4] = 0.0; wts[5] = 0.0;
        canopy = f * 0.7;
    }
    // the two strongest layers only (a third is never more than a sliver): at most 6 texture reads.
    // No array is indexed with a run-time value (Intel spills those to slow scratch memory).
    float w0 = wts[0], w1 = wts[1], w2 = wts[2], w3 = wts[3], w4 = wts[4], w5 = wts[5];
    float top = max(max(max(w0, w1), max(w2, w3)), max(w4, w5));
    float second = 0.0;                        // the runner-up weight
    second = max(second, w0 < top ? w0 : 0.0); second = max(second, w1 < top ? w1 : 0.0);
    second = max(second, w2 < top ? w2 : 0.0); second = max(second, w3 < top ? w3 : 0.0);
    second = max(second, w4 < top ? w4 : 0.0); second = max(second, w5 < top ? w5 : 0.0);
    LayerPick P;
    P.la = -1.0; P.lb = -1.0; P.wa = 0.0; P.wb = 0.0; P.sca = 1.0; P.scb = 1.0;
    P.sa = vec4(0.0); P.sb = vec4(0.0);
    float cut = max(second, 0.012);
    pickLayer(P, w0, 0.0, 0.30, cut, w, n2);
    pickLayer(P, w1, 1.0, 0.34, cut, w, n2);
    pickLayer(P, w2, 2.0, 0.30, cut, w, n2);
    pickLayer(P, w3, 3.0, 0.17, cut, w, n2);
    pickLayer(P, w4, 4.0, 0.36, cut, w, n2);
    pickLayer(P, w5, 5.0, 0.31, cut, w, n2);
    // height blend: each layer's own relief (pebbles, needle clumps, grass blades) pokes through its
    // neighbour instead of a smooth cross-fade, so the borders look like real ground
    float ha = P.wa + P.sa.a * 0.5, hb = P.lb >= 0.0 ? P.wb + P.sb.a * 0.5 : -1.0;
    float hm = max(ha, hb);
    float ka = max(ha - hm + 0.2, 0.0), kb = max(hb - hm + 0.2, 0.0);
    float kt = max(ka + kb, 1e-4);
    ka /= kt; kb /= kt;
    vec3 alb = P.sa.rgb * ka + P.sb.rgb * kb;
    vec3 tn = vec3(0.0, 0.0, 1.0);
    if (uDetail > 0.5) {
        tn = (texture(uLayerN, vec3(w * P.sca, P.la)).rgb * 2.0 - 1.0) * ka;
        if (kb > 0.01) tn += (texture(uLayerN, vec3(w * P.scb, P.lb)).rgb * 2.0 - 1.0) * kb;
    }
    // large-scale variation: patches of darker, wetter, greener or drier ground
    alb *= 0.78 + 0.44 * n1;
    alb *= mix(vec3(1.06, 1.0, 0.88), vec3(0.9, 1.02, 1.05), n3);
    float shore = wts[2];
    float frost = uSkyUp.w * smoothstep(0.6, 1.0, N.y) * (0.5 + 0.5 * n2) * (1.0 - shore) * (1.0 - canopy * 0.85);
    float wet = clamp(uSkyDown.w + shore * 0.55, 0.0, 1.0);
    alb = mix(alb, alb * 0.55, wet * 0.6);
    alb = mix(alb, vec3(0.5, 0.53, 0.58), frost * 0.3);
    float rough = mix(0.92, 0.38, wet);
    rough = mix(rough, 0.65, frost);
    if (uDetail > 0.5) {                       // tangent frame of a height map: T = x, B = z
        vec3 T = normalize(vec3(N.y, -N.x, 0.0));
        vec3 B = normalize(cross(T, N));
        N = normalize(T * tn.x * 0.9 + B * tn.y * 0.9 + N * max(tn.z, 0.2));
    }
    // shade under the crowns and contact darkening at every trunk
    float ao = (1.0 - 0.4 * canopy) * (1.0 - 0.55 * trunkAO);
    vec3 col = shade(vP, N, alb, rough, ao, 0.0);
    frag = vec4(applyFog(col, vP), 1.0);
}
"""

# ------------------------------------------------------------------------------------------ trees
# Dithered LOD cross-fade: a tree inside a fade band is drawn by both neighbouring LODs; each keeps the
# pixels the other drops (the same per-pixel threshold), so there is no pop and no hole.
# uFade = (fade-in start, fade-in end, fade-out start, fade-out end) in metres from the eye.
FADE_VS = """
uniform vec4 uFade;
vec2 fadeAmounts(vec3 base) {
    float d = length(base.xz - uCam.xz);
    return vec2(smoothstep(uFade.x, uFade.y, d), smoothstep(uFade.z, uFade.w, d));
}
"""
FADE_FS = """
bool fadedOut(vec2 f) {
    float h = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    return h < 1.0 - f.x || h >= 1.0 - f.y;
}
"""

TREE_VERT = HEADER + VERT_UTIL + FADE_VS + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aKindAO;
layout(location = 3) in vec4 iPos;    // x y z height
layout(location = 4) in vec4 iVar;    // yaw width variant+colour dead
out vec3 vP; out vec3 vN; out vec2 vKindAO; out float vVar; out vec2 vBarkUV; out vec2 vFade;
void main() {
    float c = cos(iVar.x), s = sin(iVar.x);
    vec3 p = aPos * vec3(iPos.w * iVar.y, iPos.w, iPos.w * iVar.y);
    vec3 r = vec3(c * p.x - s * p.z, p.y, s * p.x + c * p.z);
    vec3 world = iPos.xyz + r;
    world = windSway(world, aPos.y, iPos.x * 0.37 + iPos.z * 0.21, 8.0);
    vec3 n = aNrm;
    vN = vec3(c * n.x - s * n.z, n.y, s * n.x + c * n.z);
    vP = world; vKindAO = aKindAO; vVar = fract(iVar.z);
    vBarkUV = vec2(atan(aPos.z, aPos.x) * 0.6, aPos.y * iPos.w * 0.5);
    vFade = fadeAmounts(iPos.xyz);
    gl_Position = finishClip(world);
}
"""

TREE_FRAG = FRAG_HEAD + FADE_FS + """
in vec3 vP; in vec3 vN; in vec2 vKindAO; in float vVar; in vec2 vBarkUV; in vec2 vFade;
out vec4 frag;
uniform sampler2D uBark;
uniform sampler2D uNoise;
void main() {
#if defined(DEPTH_ONLY) || defined(ALPHA_TEST)
    if (fadedOut(vFade)) discard;
#endif
#ifdef DEPTH_ONLY
    frag = vec4(0.0);
#else
    vec3 N = normalize(vN);
    if (!gl_FrontFacing) N = -N;
    vec3 alb; float rough; float wrap;
    if (vKindAO.x < 0.5) {
        alb = texture(uBark, vBarkUV).rgb * 0.8;
        rough = 0.9; wrap = 0.0;
    } else {                                   // the dark inner crown behind the branch cards
        float n = texture(uNoise, vP.xz * 0.9 + vP.y * 0.7).r;
        vec3 a = mix(vec3(0.03, 0.05, 0.035), vec3(0.045, 0.06, 0.03), vVar);
        alb = a * (0.65 + 0.7 * n);
        rough = 0.8; wrap = 0.55;
    }
    vec3 col = shade(vP, N, alb, rough, vKindAO.y, wrap);
    frag = vec4(applyFog(col, vP), 1.0);
#endif
}
"""

# ------------------------------------------------------- impostors (far trees) and cards (ferns, reeds)
CARD_VERT = HEADER + VERT_UTIL + FADE_VS + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aUV;
layout(location = 3) in vec4 iPos;    // x y z size (height)
layout(location = 4) in vec4 iVar;    // yaw width/layer colour impostor-layer/rank
uniform int uMode;        // 0 upright ground cards, 1 tree impostors, 2 conifer branch cards, 3 flat debris
uniform float uLayer;     // the needle spray layer (mode 2)
uniform vec2 uShrink;     // ground cards shrink away between these distances (no pop at the draw limit)
out vec3 vP; out vec3 vN; out vec2 vUV; out float vLayer; out float vVar; out float vAO; out vec2 vFade;
void main() {
    float c = cos(iVar.x), s = sin(iVar.x);
    vec3 p;
    vec3 n = aNrm;
    float ao = 1.0;
    if (uMode == 1) {
        p = aPos * vec3(iPos.w * iVar.y * 0.64, iPos.w, iPos.w * iVar.y * 0.64);
    } else if (uMode == 2) {
        ao = length(aNrm);                    // branch cards carry their AO in the normal's length
        n = aNrm / max(ao, 1e-4);
        p = aPos * vec3(iPos.w * iVar.y, iPos.w, iPos.w * iVar.y);
    } else {
        float d = length(iPos.xz - uCam.xz);
        p = aPos * iPos.w * (1.0 - smoothstep(uShrink.x, uShrink.y, d));
    }
    vec3 r = vec3(c * p.x - s * p.z, p.y, s * p.x + c * p.z);
    vec3 world = iPos.xyz + r;
    if (uMode != 3)
        world = windSway(world, aPos.y, iPos.x * 0.37 + iPos.z * 0.21, uMode == 0 ? 1.5 : 8.0);
    vN = vec3(c * n.x - s * n.z, n.y, s * n.x + c * n.z);
    vP = world; vUV = aUV; vAO = ao;
    vLayer = uMode == 1 ? iVar.w : (uMode == 2 ? uLayer : iVar.y);
    vVar = fract(iVar.z);
    vFade = fadeAmounts(iPos.xyz);
    gl_Position = finishClip(world);
}
"""

CARD_FRAG = FRAG_HEAD + FADE_FS + """
in vec3 vP; in vec3 vN; in vec2 vUV; in float vLayer; in float vVar; in float vAO; in vec2 vFade;
out vec4 frag;
uniform sampler2DArray uCards;
uniform int uMode;
void main() {
    vec4 t = texture(uCards, vec3(vUV, vLayer));
#if defined(DEPTH_ONLY) || defined(ALPHA_TEST)
    if (fadedOut(vFade)) discard;
    // thin shapes melt away in the small mip levels: lift the alpha with the mip level to keep coverage
    vec2 g = vUV * 512.0;
    float lod = 0.5 * log2(max(max(dot(dFdx(g), dFdx(g)), dot(dFdy(g), dFdy(g))), 1e-6));
    if (t.a * (1.0 + max(lod, 0.0) * 0.3) < 0.5) discard;
#endif
#ifdef DEPTH_ONLY
    frag = vec4(0.0);
#else
    vec3 N = normalize(vN);
    vec3 alb = t.rgb;
    float ao = 1.0, wrap = 0.6;
    bool foliage = uMode == 1 || uMode == 2;
    if (foliage) {
        // conifer needles: dark, each tree its own hue (blue-green spruce .. yellow-green pine)
        alb *= 0.55 * mix(vec3(0.86, 1.0, 0.94), vec3(1.1, 1.02, 0.8), vVar) * (0.82 + 0.3 * vVar);
        if (uMode == 1) N = normalize((gl_FrontFacing ? N : -N) + vec3(0.0, 0.9, 0.0));
        ao = vAO;
        alb = mix(alb, vec3(0.5, 0.55, 0.6), uSkyUp.w * 0.12 * max(N.y, 0.0));
    } else if (uMode == 3) {
        N = vec3(0.0, 1.0, 0.0);
        ao = 0.8;
        alb *= 0.65 + 0.35 * vVar;
    } else {
        if (!gl_FrontFacing) N = -N;
        N = normalize(N + vec3(0.0, 0.6, 0.0));
        alb *= 0.8 + 0.4 * vVar;
        alb = mix(alb, vec3(0.55, 0.6, 0.66), uSkyUp.w * 0.2);
        ao = mix(0.45, 1.0, vUV.y);
    }
    vec3 col = shade(vP, N, alb, 0.8, ao, wrap);
    if (foliage) {                             // light through thin needles: the moon or the fire behind a branch
        vec3 V = normalize(uCam.xyz - vP);
        col += alb * uMoonCol.rgb * pow(max(dot(-V, uMoonDir.xyz), 0.0), 4.0) * 0.6 * ao;
        vec3 Lf = uFirePos.xyz - vP;
        float df = length(Lf);
        if (df < uFirePos.w)
            col += alb * uFireCol.rgb * pow(max(dot(-V, Lf / df), 0.0), 3.0) * 0.5 / (1.0 + df * df * 0.55);
    }
    frag = vec4(applyFog(col, vP), 1.0);
#endif
}
"""

# Depth pre-pass (see render._vegetation): the same vertex shaders, fragment shaders that only test
# alpha / the LOD dither and write depth; the shading pass then skips hidden pixels early.
def variant(frag_src, name):
    """A fragment shader written with #ifdef blocks, with `name` defined: DEPTH_ONLY (the pre-pass:
    alpha / dither test, no shading) or ALPHA_TEST (one pass: test, then shade - no pre-pass)."""
    return frag_src.replace("#version 330 core\n", f"#version 330 core\n#define {name}\n", 1)


def depth_only(frag_src):
    return variant(frag_src, "DEPTH_ONLY")

# --------------------------------------------------------------------- props (rocks, logs, the camp)
PROP_VERT = HEADER + VERT_UTIL + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aKindAO;
layout(location = 3) in vec4 iPos;    // x y z scale
layout(location = 4) in vec4 iVar;    // yaw xstretch colour yscale (0 = 1)
out vec3 vP; out vec3 vN; out vec2 vKindAO; out vec3 vObj; out float vInst;
void main() {
    float c = cos(iVar.x), s = sin(iVar.x);
    float ys = iVar.w > 0.0 ? iVar.w : 1.0;
    vec3 p = aPos * vec3(iPos.w * iVar.y, iPos.w * ys, iPos.w);
    vec3 r = vec3(c * p.x - s * p.z, p.y, s * p.x + c * p.z);
    vec3 world = iPos.xyz + r;
    vec3 n = aNrm / vec3(iVar.y, ys, 1.0);
    vN = vec3(c * n.x - s * n.z, n.y, s * n.x + c * n.z);
    // tent fabric: the sway weight rides in the kind's fraction (tents.py); it breathes and flutters
    float sway = fract(aKindAO.x) * 2.5;
    if (sway > 0.01 && sway < 1.01) {
        float t = uCam.w;
        float gust = 0.55 + 0.45 * sin(t * 0.41 + iPos.x) * sin(t * 0.23 + iPos.z);
        float k = sway * (0.35 + uWind.z) * (1.0 + uWind.w * gust);
        float flutter = sin(t * 5.3 + dot(world.xz, vec2(4.1, 3.3))) * 0.6 + sin(t * 8.9 + world.y * 7.0) * 0.4;
        world += normalize(vN) * flutter * 0.006 * k;
        world.xz += uWind.xy * 0.012 * k * gust;
    }
    vP = world; vKindAO = aKindAO; vObj = aPos * iPos.w; vInst = iVar.z;
    gl_Position = finishClip(world);
}
"""

PROP_FRAG = FRAG_HEAD + """
in vec3 vP; in vec3 vN; in vec2 vKindAO; in vec3 vObj; in float vInst;
out vec4 frag;
uniform sampler2D uBark;
uniform sampler2D uRock;
uniform sampler2D uPlanks;
uniform sampler2D uSiding;
uniform sampler2D uShingle;
uniform sampler2D uNoise;
uniform sampler2D uAsh;      // ground decals (asset pass): ash round the fire pit
uniform sampler2D uSand;     // and damp sand on the lake shore
uniform vec4 uGlow;          // rgb lit-window colour, w lantern glass brightness
vec3 tri3(sampler2D t, vec3 p, vec3 w, float k) {
    return texture(t, p.xy * k).rgb * w.z + texture(t, p.zy * k).rgb * w.x + texture(t, p.xz * k).rgb * w.y;
}
void main() {
    vec3 N = normalize(vN);
    if (!gl_FrontFacing) N = -N;
    vec3 an = abs(N);
    vec3 w = an / (an.x + an.y + an.z);
    int kind = int(vKindAO.x + 0.5);
    vec3 alb; float rough = 0.85; float wrap = 0.0; vec3 emit = vec3(0.0);
    float ao = vKindAO.y;
    float grime = texture(uNoise, vP.xz * 0.11 + vP.y * 0.05).r;
    if (kind == 0) {
        alb = tri3(uBark, vObj, w, 0.8) * 0.8;
    } else if (kind == 2) {
        alb = tri3(uRock, vP, w, 0.35) * 0.55;
        alb = mix(alb, vec3(0.06, 0.08, 0.04), smoothstep(0.6, 0.95, N.y) * 0.6);   // moss on top
        alb = mix(alb, vec3(0.6, 0.64, 0.7), uSkyUp.w * smoothstep(0.5, 1.0, N.y) * 0.6);
        rough = mix(0.8, 0.4, uSkyDown.w);
    } else if (kind == 3 || kind == 4 || kind == 6 || kind == 18) {
        // tent fabric (tents.py): 3 orange / 6 blue nylon flies, 4 green cotton canvas, 18 the pale inner
        // tent. Thin cloth glows when a light is on the other side (the fire, a lantern inside).
        float seam;
        if (kind == 4) {                     // canvas: panel seams along the tent and a felled ridge seam
            seam = smoothstep(0.012, 0.0, abs(fract(vObj.z * 1.2 + 0.5) - 0.5) / 1.2)
                 + smoothstep(0.02, 0.0, abs(vObj.y - 0.32)) * 0.7;
            alb = vec3(0.058, 0.09, 0.058);
            alb *= mix(0.9, 1.06, texture(uNoise, vObj.xz * 3.1 + vObj.y * 2.3).r);   // the weave's blotches
        } else {                             // ripstop nylon: seams on the pole lines and the panel middles
            float a = atan(vObj.x, vObj.z) / 0.7853982;
            float r = length(vObj.xz);
            seam = smoothstep(0.012, 0.0, abs(fract(a + 0.5) - 0.5) * 0.785 * r);
            alb = kind == 3 ? vec3(0.25, 0.105, 0.05) : (kind == 6 ? vec3(0.05, 0.08, 0.14) : vec3(0.36, 0.36, 0.33));
            float grid = max(step(0.93, fract(vObj.x * 55.0 + vObj.y * 9.0)), step(0.93, fract(vObj.z * 55.0 + vObj.y * 9.0)));
            alb *= 1.0 - 0.06 * grid;
        }
        alb *= (1.0 - 0.3 * clamp(seam, 0.0, 1.0)) * mix(0.82, 1.05, grime);
        alb = mix(vec3(0.045, 0.04, 0.03), alb, smoothstep(0.0, 0.22, vObj.y));      // mud splashed at the hem
        // micro wrinkles: the normal tilts with a little noise (more where the stakes pull)
        vec2 nz = texture(uNoise, vObj.xz * 1.7 + vObj.y * 1.3).rg - 0.5;
        N = normalize(N + vec3(nz.x, 0.0, nz.y) * (0.22 + 0.3 * smoothstep(0.6, 0.0, vObj.y)));
        rough = kind == 4 ? 0.92 : 0.6; wrap = 0.35;
        // weather: wet fabric goes dark and glossy; dew / frost greys the top at dawn
        float wet = uSkyDown.w;
        alb *= mix(1.0, 0.6, wet); rough = mix(rough, 0.28, wet);
        float dew = max(uSkyUp.w, uMisc.z * 0.6) * smoothstep(0.2, 0.9, N.y);
        alb = mix(alb, vec3(0.42, 0.45, 0.5), dew * 0.45); rough = mix(rough, 0.35, dew * 0.6);
        // light through the cloth: nylon passes its own colour, the inner tent a warm white
        vec3 trans = (kind == 18 ? vec3(0.9, 0.86, 0.78) : alb * 3.2) + vec3(0.035, 0.03, 0.025);
        if (kind == 4) trans *= 0.55;                                      // cotton is denser
        emit = trans * lightThrough(vP) * 0.8 * smoothstep(0.03, 0.12, vObj.y) * (1.0 - 0.5 * seam);
    } else if (kind == 19) {
        alb = vec3(0.045, 0.047, 0.05) * mix(0.8, 1.1, grime); rough = 0.5;         // PU groundsheet
    } else if (kind == 20) {
        alb = vec3(0.32, 0.33, 0.34); rough = 0.3;                                  // anodised aluminium
    } else if (kind == 21) {
        alb = vec3(0.5, 0.48, 0.42); rough = 0.6; wrap = 0.5;                       // pale guy line
    } else if (kind == 22 || kind == 26) {
        // a quilted sleeping bag: dark stitch lines across it, sheen on the ripstop shell
        alb = kind == 22 ? vec3(0.22, 0.05, 0.035) : vec3(0.03, 0.06, 0.13);
        float stitch = smoothstep(0.03, 0.0, abs(fract(vObj.z * 4.1) - 0.5) - 0.44);
        alb *= 1.0 - 0.45 * stitch; rough = 0.45; wrap = 0.3;
    } else if (kind == 23) {
        alb = vec3(0.09, 0.12, 0.08) * (0.85 + 0.15 * sin(vObj.z * 60.0)); rough = 0.8;   // ridged foam mat
    } else if (kind == 24) {
        alb = vec3(0.07, 0.08, 0.05) * mix(0.8, 1.1, grime); rough = 0.75;        // a pack, a rolled jacket
    } else if (kind == 25) {
        alb = vec3(0.12, 0.11, 0.09); rough = 0.2;                                  // lantern glass
        emit = vec3(1.0, 0.62, 0.28) * vInst * 3.0;
    } else if (kind == 27 || kind == 28) {
        // a ground decal lying on the terrain: its ao channel is the mask (1 inside .. 0 at the rim);
        // the rim is torn up by noise so it melts into the ground around it
        float n = texture(uNoise, vP.xz * 0.37).r * 0.7 + texture(uNoise, vP.xz * 1.9).r * 0.3;
        if (ao < n * 0.85 + 0.08) discard;
        if (kind == 27) {
            alb = texture(uAsh, vP.xz * 0.42).rgb * 0.42;
            alb = mix(alb, vec3(0.03, 0.026, 0.024), smoothstep(0.45, 1.0, ao) * 0.7);  // charcoal near the pit
            rough = 0.95;
        } else {
            alb = texture(uSand, vP.xz * 0.3).rgb * 0.6;
            float wetSand = 1.0 - smoothstep(0.02, 0.35, vP.y - WATER_Y);         // darker at the waterline
            alb *= mix(1.0, 0.55, wetSand); rough = mix(0.9, 0.35, wetSand);
        }
        ao = 1.0;
    } else if (kind == 7) {
        alb = tri3(uSiding, vP, w, 0.38) * vec3(0.62, 0.56, 0.5);       // weathered board siding
        alb *= mix(0.75, 1.0, grime) * mix(0.6, 1.0, smoothstep(0.0, 0.7, vP.y - uFogP.y));
    } else if (kind == 8) {
        alb = tri3(uShingle, vP, w, 0.5) * 0.42;                          // tarred shingles
        alb = mix(alb, vec3(0.07, 0.09, 0.05), smoothstep(0.55, 0.85, grime) * 0.5);   // moss
        rough = 0.9;
    } else if (kind == 9) {
        // a lit window: warm light through thin curtains, a bit brighter in the middle
        float folds = 0.75 + 0.25 * sin(vObj.x * 38.0 + vObj.z * 38.0);
        alb = vec3(0.02);
        emit = uGlow.rgb * folds * (0.7 + 0.3 * grime);
    } else if (kind == 10) {
        alb = vec3(0.045, 0.045, 0.05) * mix(0.7, 1.4, grime); rough = 0.45;
    } else if (kind == 11) {
        // a painted sign board: brown paint, cream lettering suggested by noise bands
        alb = vec3(0.13, 0.07, 0.035);
        float letters = step(0.62, texture(uNoise, vec2(vObj.x * 3.0, vObj.y * 1.2)).r) * step(abs(vObj.y - 0.0), 0.25);
        alb = mix(alb, vec3(0.55, 0.5, 0.38), letters * 0.8);
        rough = 0.7;
    } else if (kind == 29) {
        // the creek: dark water with the sky on its ripples, sliding downstream
        vec2 q = vP.xz * vec2(0.5, 0.22) + vec2(0.0, -uCam.w * 0.12);
        float r1 = texture(uNoise, q).r, r2 = texture(uNoise, q * 2.7 + 0.3).r;
        N = normalize(vec3((r1 - 0.5) * 0.7, 1.0, (r2 - 0.5) * 0.7));
        vec3 V = normalize(uCam.xyz - vP);
        float F = 0.04 + 0.96 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
        alb = vec3(0.035, 0.04, 0.03); rough = 0.15;
        emit = skyColor(reflect(-V, N), 0.0) * F + vec3(0.5) * smoothstep(0.66, 0.8, r2) * uSkyUp.rgb;
    } else if (kind == 30) {
        alb = tri3(uRock, vP, w, 0.3); alb = vec3(dot(alb, vec3(0.33))) * mix(0.55, 0.95, grime);      // concrete
        alb = mix(alb, vec3(0.06, 0.08, 0.05), smoothstep(0.6, 0.9, grime) * 0.5); rough = 0.95;
    } else if (kind == 31) {
        float rib = 0.8 + 0.2 * sin((vObj.x + vObj.z) * 42.0);                                         // rusty iron
        alb = mix(vec3(0.16, 0.16, 0.16), vec3(0.22, 0.095, 0.045), smoothstep(0.3, 0.62, grime)) * rib; rough = 0.7;
    } else if (kind == 32) {
        alb = vec3(0.33, 0.27, 0.17) * (0.75 + 0.25 * sin((vObj.x + vObj.y + vObj.z) * 160.0)); rough = 0.95;
    } else if (kind == 33) {
        alb = mix(vec3(0.13, 0.035, 0.03), vec3(0.05, 0.07, 0.05), step(0.5, fract(vP.x * 3.1))) * mix(0.7, 1.2, grime);
    } else if (kind == 12) {
        alb = vec3(0.62, 0.58, 0.48) * mix(0.85, 1.0, grime); rough = 0.95;      // paper (the register)
    } else if (kind == 13) {
        alb = vec3(0.005);
    } else if (kind == 14) {
        alb = vec3(0.1); emit = vec3(1.0, 0.62, 0.25) * uGlow.w;
    } else if (kind == 15) {
        alb = tri3(uPlanks, vP, w, 0.6) * vec3(0.2, 0.16, 0.12);
    } else if (kind == 16) {
        alb = vec3(0.24, 0.2, 0.15) * mix(0.7, 1.1, grime);                       // dry kindling
    } else {
        alb = texture(uPlanks, vP.xz * 0.6 + vP.y * 0.3).rgb * 0.45;
        alb *= mix(0.75, 1.05, grime);
    }
    vec3 col = shade(vP, N, alb, rough, ao, wrap) + emit;
    frag = vec4(applyFog(col, vP), 1.0);
}
"""

# ------------------------------------------------------------- textured models (Poly Haven, the car)
MODEL_VERT = HEADER + VERT_UTIL + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aUV;
uniform mat4 uModel;
out vec3 vP; out vec3 vN; out vec2 vUV;
void main() {
    vec4 w = uModel * vec4(aPos, 1.0);
    vP = w.xyz; vN = mat3(uModel) * aNrm; vUV = aUV;
    gl_Position = finishClip(w.xyz);
}
"""

MODEL_FRAG = FRAG_HEAD + """
in vec3 vP; in vec3 vN; in vec2 vUV;
out vec4 frag;
uniform sampler2D uAlbedo;
uniform vec4 uTint;          // rgb multiplier, w roughness
uniform vec4 uEmit;          // rgb emission (a lantern's glass), w unused
void main() {
    vec3 N = normalize(vN);
    if (!gl_FrontFacing) N = -N;
    vec3 alb = texture(uAlbedo, vUV).rgb;
    alb = pow(alb, vec3(2.2)) * uTint.rgb;          // the photos are sRGB; light in linear
    vec3 col = shade(vP, N, alb, uTint.w, 1.0, 0.1) + uEmit.rgb * alb * 4.0;
    frag = vec4(applyFog(col, vP), 1.0);
}
"""

# ------------------------------------------------------------------------------ skinned character
SKIN_VERT = HEADER + VERT_UTIL + """
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec3 aTint;
layout(location = 3) in vec2 aUV;      // real character models only (the mannequin leaves it unset)
layout(location = 4) in vec4 aJoints;
layout(location = 5) in vec4 aWeights;
uniform mat4 uModel;
uniform sampler2D uJointTex;     // bone matrices: row i = joint i, 4 RGBA32F texels = its 4 columns
mat4 joint(int i) {
    return mat4(texelFetch(uJointTex, ivec2(0, i), 0), texelFetch(uJointTex, ivec2(1, i), 0),
                texelFetch(uJointTex, ivec2(2, i), 0), texelFetch(uJointTex, ivec2(3, i), 0));
}
out vec3 vP; out vec3 vN; out vec3 vTint; out vec2 vUV;
void main() {
    vUV = aUV;
    mat4 sk = aWeights.x * joint(int(aJoints.x)) + aWeights.y * joint(int(aJoints.y))
            + aWeights.z * joint(int(aJoints.z)) + aWeights.w * joint(int(aJoints.w));
    vec4 w = uModel * sk * vec4(aPos, 1.0);
    vP = w.xyz;
    vN = mat3(uModel) * mat3(sk) * aNrm;
    vTint = aTint;
    gl_Position = finishClip(w.xyz);
}
"""

SKIN_FRAG = FRAG_HEAD + """
in vec3 vP; in vec3 vN; in vec3 vTint; in vec2 vUV;
out vec4 frag;
uniform float uSkin;     // 1 = skin (soft wrap lighting, a little sheen), 0 = cloth, 2 = textured model
uniform sampler2D uAlbedo;
uniform sampler2D uNoise;
uniform vec4 uFx;        // x wet, y running like wet paint (the Guest by the fire), z pallor
void main() {
    vec3 N = normalize(vN);
    if (!gl_FrontFacing) N = -N;
    vec3 col;
    if (uSkin > 1.5) {
        // a photo-scanned person: the texture already holds skin, cloth and baked shading; light it
        // softly (some wrap) so faces do not go black on the shadow side
        vec2 uv = vUV;
        if (uFx.y > 0.0) {
            float n = texture(uNoise, vec2((vP.x + vP.z) * 2.2, vP.y * 0.7 + uCam.w * 0.06)).r;
            float drip = smoothstep(0.35, 0.75, n) * uFx.y;
            uv += vec2((n - 0.5) * 0.010, drip * 0.022);
        }
        vec3 alb = pow(texture(uAlbedo, uv).rgb, vec3(2.2)) * 0.85;
        alb = mix(alb, vec3(dot(alb, vec3(0.33))) * vec3(0.8, 0.95, 0.95), uFx.z);
        alb *= mix(1.0, 0.5, uFx.x);
        col = shade(vP, N, alb, mix(0.75, 0.28, max(uFx.x, uFx.y)), 1.0, 0.3);
    } else {
        vec3 alb = vTint * (uSkin > 0.5 ? 0.34 : 0.5);
        col = shade(vP, N, alb, uSkin > 0.5 ? 0.5 : 0.85, 1.0, uSkin > 0.5 ? 0.45 : 0.15);
    }
    frag = vec4(applyFog(col, vP), 1.0);
}
"""

# ------------------------------------------------------------------------- interaction highlight
# Drawn over the object's own geometry with additive blending (render._highlight): a soft rim of cool
# white light, tinted by the light that reaches the spot (sky, moon, fire, flashlight), faded by fog like
# everything else. It only ADDS light, so the object's texture always shows through. Works with the
# model, prop and skin vertex shaders (they all output vP and vN). Tuning: game/campfire/highlight.py.
GLOW_FRAG = FRAG_HEAD + """
in vec3 vP; in vec3 vN;
out vec4 frag;
uniform vec4 uGlowK;     // x strength (0..~2.5), y rim power, z face lift, w brightness scale
void main() {
    vec3 N = normalize(vN);
    vec3 V = normalize(uCam.xyz - vP);
    if (dot(N, V) < 0.0) N = -N;                       // thin props are two-sided
    float ndv = clamp(dot(N, V), 0.0, 1.0);
    float k = pow(1.0 - ndv, uGlowK.y) + uGlowK.z;     // mostly at the silhouette, a faint lift on the face
    // the light around it, as a hue: sky + moon, the fire nearby, the flashlight's cone
    vec3 l = uSkyUp.rgb * 3.0 + uMoonCol.rgb * 0.3;
    float df = length(uFirePos.xyz - vP);
    vec3 strong = uFireCol.rgb * 0.4 * clamp(1.0 - df / max(uFirePos.w, 0.1), 0.0, 1.0);
    if (uFlashPos.w > 0.0) {
        vec3 tl = vP - uFlashPos.xyz;
        float dl = max(length(tl), 1e-3);
        float cone = smoothstep(uFlashDir.w, uFlashCol.w, dot(tl / dl, uFlashDir.xyz));
        strong += uFlashCol.rgb * uFlashPos.w * cone / (1.0 + dl * dl * 0.08);
    }
    l += strong;
    // already well lit (fire, flashlight): it needs less help, and must keep its own colour
    float lit = dot(strong, vec3(0.3, 0.55, 0.15));
    float ease = 1.0 / (1.0 + lit * 2.5);
    vec3 hue = l / max(max(l.r, max(l.g, l.b)), 1e-4);
    vec3 col = mix(vec3(0.80, 0.88, 1.0), hue, 0.35);
    vec3 through = applyFog(vec3(1.0), vP) - applyFog(vec3(0.0), vP);     // = 1 - fog amount
    frag = vec4(col * k * ease * uGlowK.x * uGlowK.w * through, 1.0);
}
"""


# ---------------------------------------------------------------------------------- shadow depth
SHADOW_VERT = HEADER + """
layout(location = 0) in vec3 aPos;
layout(location = 3) in vec4 iPos;
layout(location = 4) in vec4 iVar;
uniform int uMode;        // 0 static world, 1 tree instance (scaled by height), 2 prop instance, 3 model
uniform mat4 uLightVP;
uniform mat4 uModelS;
void main() {
    vec3 world = aPos;
    if (uMode == 1) {
        float c = cos(iVar.x), s = sin(iVar.x);
        vec3 p = aPos * vec3(iPos.w * iVar.y, iPos.w, iPos.w * iVar.y);
        world = iPos.xyz + vec3(c * p.x - s * p.z, p.y, s * p.x + c * p.z);
    } else if (uMode == 2) {
        float c = cos(iVar.x), s = sin(iVar.x);
        vec3 p = aPos * vec3(iPos.w * iVar.y, iPos.w * (iVar.w > 0.0 ? iVar.w : 1.0), iPos.w);
        world = iPos.xyz + vec3(c * p.x - s * p.z, p.y, s * p.x + c * p.z);
    } else if (uMode == 3) {
        world = (uModelS * vec4(aPos, 1.0)).xyz;
    }
    gl_Position = uLightVP * vec4(world, 1.0);
}
"""

SHADOW_SKIN_VERT = HEADER + """
layout(location = 0) in vec3 aPos;
layout(location = 4) in vec4 aJoints;
layout(location = 5) in vec4 aWeights;
uniform mat4 uModel;
uniform sampler2D uJointTex;     // bone matrices: row i = joint i, 4 RGBA32F texels = its 4 columns
mat4 joint(int i) {
    return mat4(texelFetch(uJointTex, ivec2(0, i), 0), texelFetch(uJointTex, ivec2(1, i), 0),
                texelFetch(uJointTex, ivec2(2, i), 0), texelFetch(uJointTex, ivec2(3, i), 0));
}
uniform mat4 uLightVP;
void main() {
    mat4 sk = aWeights.x * joint(int(aJoints.x)) + aWeights.y * joint(int(aJoints.y))
            + aWeights.z * joint(int(aJoints.z)) + aWeights.w * joint(int(aJoints.w));
    gl_Position = uLightVP * uModel * sk * vec4(aPos, 1.0);
}
"""

SHADOW_FRAG = """
#version 330 core
void main() {}
"""

# --------------------------------------------------------------------------------- sky and water
FULLSCREEN_VERT = """
#version 330 core
out vec2 vUV;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    vUV = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

SKY_VERT = HEADER + """
out vec3 vRay;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2.0 - 1.0;
    vec4 far = uInvViewProj * vec4(p, 1.0, 1.0);
    vRay = far.xyz / far.w - uCam.xyz;
    gl_Position = vec4(p, 1.0, 1.0);         // on the far plane: drawn last, only where nothing is
}
"""

SKY_FRAG = FRAG_HEAD + """
in vec3 vRay;
out vec4 frag;
uniform sampler2D uNoise;
uniform sampler2D uStars;    // a real night sky (upper hemisphere, zenith on row 0), when uStarsOn = 1
uniform float uStarsOn;
void main() {
    vec3 d = normalize(vRay);
    vec3 c = skyColor(d, 1.0 - uStarsOn);
    if (uStarsOn > 0.5 && d.y > 0.0) {
        vec2 uv = vec2(atan(d.z, d.x) * 0.1591549 + 0.5, 1.0 - asin(clamp(d.y, 0.0, 1.0)) * 0.6366198);
        vec3 s = textureLod(uStars, uv, 0.0).rgb;
        s = pow(s, vec3(2.2));
        s = max(s - 0.012, 0.0);                   // the photo's sky glow out, keep stars and the Milky Way
        float dusk = max(uGlowDir.w, 0.0), dawn = uMisc.z, day = max(-uGlowDir.w, 0.0);
        c += s * 0.55 * smoothstep(0.06, 0.35, d.y) * (1.0 - dawn) * (1.0 - dusk * 0.92) * (1.0 - day);
    }
    if (d.y > 0.0) {                            // thin high cloud catching the moonlight
        vec2 uv = d.xz / (d.y + 0.15) * 0.25 + uCam.w * vec2(0.002, 0.001);
        float cl = smoothstep(0.45, 0.85, texture(uNoise, uv).r * 0.7 + texture(uNoise, uv * 3.1).r * 0.3);
        float md = max(dot(d, uMoonDir.xyz), 0.0);
        float dk = max(-uGlowDir.w, 0.0);
        vec3 lit = uMoonCol.rgb * (0.25 + 2.5 * pow(md, 12.0)) + uFogCol.rgb;
        lit = mix(lit, uFogCol.rgb * 1.1 + uMoonCol.rgb * (0.1 + 0.35 * pow(md, 6.0)), dk);
        c = mix(c, lit, cl * mix(0.55, 0.75, dk) * smoothstep(0.0, 0.3, d.y));
    }
    // the horizon melts into the fog colour
    vec3 fogc = uFogCol.rgb + uMoonCol.rgb * pow(max(dot(d, uMoonDir.xyz), 0.0), 8.0) * uFogP.z;
    c = mix(c, fogc, (1.0 - smoothstep(-0.02, 0.18, d.y)) * 0.9);   // same colour distant land fogs to
    frag = vec4(c, 1.0);
}
"""

WATER_VERT = HEADER + VERT_UTIL + """
layout(location = 0) in vec3 aPos;
out vec3 vP;
void main() {
    vP = aPos;
    gl_Position = finishClip(aPos);
}
"""

WATER_FRAG = FRAG_HEAD + """
in vec3 vP;
out vec4 frag;
uniform sampler2D uWaterN;
uniform sampler2D uHeight;
uniform sampler2D uRefl;
uniform sampler2D uNoise;
uniform int uReflOn;
uniform vec4 uTerrain;     // half size, 1 / (2 * half)
void main() {
    float t = uCam.w;
    vec2 w = vP.xz;
    vec3 n1 = texture(uWaterN, w * 0.045 + t * vec2(0.011, 0.007)).xyz * 2.0 - 1.0;
    vec3 n2 = texture(uWaterN, w * 0.16 - t * vec2(0.017, -0.012)).xyz * 2.0 - 1.0;
    vec3 n3 = texture(uWaterN, w * 0.6 + t * vec2(-0.03, 0.04)).xyz * 2.0 - 1.0;
    vec2 slope = n1.xy * 0.5 + n2.xy * 0.35 + n3.xy * 0.15 * (1.0 + uSkyDown.w * 3.0);
    vec3 N = normalize(vec3(slope.x, 5.0, slope.y));
    float ground = texture(uHeight, (w + uTerrain.x) * uTerrain.y).r;
    float depth = WATER_Y - ground;
    if (depth < -0.05) discard;
    vec3 V = normalize(uCam.xyz - vP);
    float F = 0.02 + 0.98 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
    vec3 R = reflect(-V, N);
    vec3 refl;
    if (uReflOn == 1) {
        vec2 suv = gl_FragCoord.xy * uScreen.zw + N.xz * 0.035;
        refl = texture(uRefl, vec2(suv.x, suv.y)).rgb;
    } else {
        refl = skyColor(R, 0.0);
    }
    // glints of the moon and the fire on the ripples
    float mg = pow(max(dot(R, uMoonDir.xyz), 0.0), 300.0);
    refl += uMoonCol.rgb * mg * 60.0;
    vec3 Lf = normalize(uFirePos.xyz - vP);
    float fd = length(uFirePos.xyz - vP);
    refl += uFireCol.rgb * pow(max(dot(R, Lf), 0.0), 120.0) * 6.0 / (1.0 + fd * 0.08);
    if (uFlashPos.w > 0.0) {
        vec3 Ls = normalize(uFlashPos.xyz - vP);
        float cone = smoothstep(uFlashDir.w, uFlashCol.w, dot(-Ls, uFlashDir.xyz));
        refl += uFlashCol.rgb * uFlashPos.w * cone * pow(max(dot(R, Ls), 0.0), 60.0) * 3.0;
    }
    // the water body: murky, lit faintly by whatever light falls into it
    vec3 body = shade(vP, vec3(0.0, 1.0, 0.0), vec3(0.03, 0.04, 0.03), 1.0, 1.0, 0.0) * 0.6;
    vec3 col = mix(body, refl, F);
    float alpha = clamp(1.0 - exp(-depth * 1.6), 0.0, 1.0);
    alpha = max(alpha, F);
    float foamN = texture(uNoise, w * 0.35 + t * 0.02).r;
    float foam = (1.0 - smoothstep(0.0, 0.22, depth)) * smoothstep(0.35, 0.75, foamN + 0.25 * sin(t * 1.3 + w.x * 0.4));
    col = mix(col, shade(vP, vec3(0.0, 1.0, 0.0), vec3(0.5), 1.0, 1.0, 0.0), foam * 0.5);
    alpha = max(alpha, foam * 0.6);
    frag = vec4(applyFog(col, vP), alpha);
}
"""

# ---------------------------------------------------------------------------------------- particles
PARTICLE_VERT = HEADER + """
layout(location = 0) in vec2 aCorner;
layout(location = 1) in float aSeed;
uniform int uKind;          // 0 flames, 1 embers, 2 smoke, 3 rain, 4 lake mist
uniform vec4 uArea;         // kind-specific (e.g. mist centre + radius)
uniform float uFireSize;    // 0.3 kindling just caught .. 1 a good fire .. 1.6 roaring
out vec2 vUV; out vec4 vCol; out float vViewZ; out float vSoft;
float h1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
void main() {
    vec2 q = aCorner;
    float t = uCam.w;
    float s = aSeed;
    vec3 center; float size; vec4 col = vec4(1.0); float soft = 0.3;
    vec3 right = vec3(uView[0][0], uView[1][0], uView[2][0]);
    vec3 up = vec3(uView[0][1], uView[1][1], uView[2][1]);
    vec3 fire = uFirePos.xyz;
    if (uKind == 0) {                                   // flame tongues
        float life = 0.7 + 0.4 * h1(s);
        float a = fract(t / life + h1(s + 1.0));
        float ang = h1(s + 2.0) * 6.283;
        float r = 0.22 * h1(s + 3.0) * (1.0 - a) * sqrt(uFireSize);
        center = fire + vec3(cos(ang) * r, (0.1 + a * 0.75) * uFireSize - 0.1 * (1.0 - uFireSize), sin(ang) * r);
        size = (0.22 + 0.12 * h1(s + 4.0)) * (1.0 - a * 0.6) * mix(0.45, 1.0, min(uFireSize, 1.0));
        float heat = 1.0 - a;
        col = vec4(mix(vec3(1.0, 0.2, 0.02), vec3(1.0, 0.58, 0.2), heat * heat) * 1.05 * uFireCol.w, heat * 0.7);
        soft = 0.15;
        // a tongue, not a ball: taller than wide, leaning with the wind
        vec3 pos = center + right * q.x * size * 0.62 + up * q.y * size * 1.55;
        pos.xz += uWind.xy * uWind.z * 0.12 * (q.y * 0.5 + 0.5) * a;
        vUV = q * 0.5 + 0.5;
        vCol = col;
        vec4 vp = uView * vec4(pos, 1.0);
        vViewZ = -vp.z; vSoft = soft;
        gl_Position = uProj * vp;
        return;
    } else if (uKind == 1) {                            // embers rising and drifting
        float life = 2.0 + 2.0 * h1(s);
        float a = fract(t / life + h1(s + 1.0));
        float ang = h1(s + 2.0) * 6.283;
        center = fire + vec3(cos(ang) * 0.3, 0.2, sin(ang) * 0.3) * h1(s + 5.0);
        center += vec3(sin(t * 2.0 + s) * 0.25 * a, a * (1.6 + 1.8 * h1(s + 3.0)) * uFireSize, cos(t * 1.7 + s) * 0.25 * a);
        center.xz += uWind.xy * uWind.z * a * 1.5;
        size = 0.012 + 0.009 * h1(s + 4.0);
        float flick = 0.6 + 0.4 * sin(t * 15.0 + s * 7.0);
        col = vec4(vec3(1.0, 0.42, 0.1) * 7.0 * flick, (1.0 - a) * (1.0 - a));
        soft = 0.0;
    } else if (uKind == 2) {                            // smoke
        float life = 6.0 + 3.0 * h1(s);
        float a = fract(t / life + h1(s + 1.0));
        center = fire + vec3(0.0, 0.7 + a * 7.0, 0.0);
        center.xz += uWind.xy * (uWind.z * 3.0 + 0.4) * a * a * 4.0 + vec2(sin(s * 3.0 + t * 0.4), cos(s * 2.0)) * a * 0.8;
        size = 0.4 + a * 2.6;
        float light = 1.0 / (1.0 + a * a * 30.0);
        col = vec4(vec3(0.012, 0.012, 0.014) + uFireCol.rgb * light * 0.03, 0.18 * sin(a * 3.14159));
        soft = 1.0;
    } else if (uKind == 3) {                            // rain streaks in a box around the camera
        vec3 box = vec3(18.0, 12.0, 18.0);
        vec3 p0 = vec3(h1(s), h1(s + 1.0), h1(s + 2.0)) * box;
        p0.y -= t * 9.0 * (0.9 + 0.2 * h1(s + 3.0));
        vec3 rel = mod(p0 - uCam.xyz, box) - box * 0.5;
        center = uCam.xyz + rel;
        size = 0.012;
        vec3 vel = normalize(vec3(uWind.x * 0.25, -1.0, uWind.y * 0.25));
        // a streak: stretched along the fall direction, facing the camera
        vec3 toCam = normalize(uCam.xyz - center);
        vec3 side = normalize(cross(vel, toCam));
        vec3 pos = center + side * q.x * size + vel * q.y * 0.35;
        vUV = q * 0.5 + 0.5;
        vCol = vec4(vec3(0.35, 0.4, 0.5) * (0.4 + min(uMoonCol.r * 6.0, 1.2)), 0.35);
        vec4 vp = uView * vec4(pos, 1.0);
        vViewZ = -vp.z; vSoft = 0.0;
        gl_Position = uProj * vp;
        return;
    } else {                                            // mist sheets drifting over the lake
        float ang = h1(s) * 6.283;
        float r = sqrt(h1(s + 1.0));
        center = vec3(uArea.x + cos(ang) * r * uArea.z, 0.6 + h1(s + 2.0) * 1.2, uArea.y + sin(ang) * r * uArea.w);
        center.xz += uWind.xy * mod(t * 0.4 + h1(s + 3.0) * 60.0, 60.0) - uWind.xy * 30.0;
        size = 7.0 + 6.0 * h1(s + 4.0);
        float lit = 0.5 + 0.5 * dot(normalize(vec3(0.0, 1.0, 0.0)), uMoonDir.xyz);
        col = vec4(uFogCol.rgb * 1.2 + uMoonCol.rgb * 0.12 * lit, 0.09);
        soft = 3.0;
    }
    vec3 pos = center + (right * q.x + up * q.y) * size;
    vUV = q * 0.5 + 0.5;
    vCol = col;
    vec4 vp = uView * vec4(pos, 1.0);
    vViewZ = -vp.z; vSoft = soft;
    gl_Position = uProj * vp;
}
"""

PARTICLE_FRAG = HEADER + """
in vec2 vUV; in vec4 vCol; in float vViewZ; in float vSoft;
out vec4 frag;
uniform int uKind;
uniform sampler2D uDepth;     // a copy of the opaque depth
uniform sampler2D uNoise;
uniform vec2 uNearFar;
uniform int uSoftOn;
float linearZ(float d) {
    float z = d * 2.0 - 1.0;
    return 2.0 * uNearFar.x * uNearFar.y / (uNearFar.y + uNearFar.x - z * (uNearFar.y - uNearFar.x));
}
void main() {
    vec2 c = vUV * 2.0 - 1.0;
    float r = dot(c, c);
    float shape;
    if (uKind == 0) {
        float n = texture(uNoise, vUV * vec2(0.6, 0.3) + vec2(0.0, -uCam.w * 0.9)).r;
        shape = 1.0 - smoothstep(0.2, 1.0, r + (n - 0.5) * 0.9 + max(c.y, 0.0) * 0.6);
    } else if (uKind == 3) {
        shape = 1.0 - abs(c.x);
    } else {
        float n = (uKind == 1) ? 1.0 : texture(uNoise, vUV * 0.5 + vCol.a * 0.3 + uCam.w * 0.01).r;
        shape = (1.0 - smoothstep(0.0, 1.0, r)) * (uKind == 1 ? 1.0 : (0.55 + 0.9 * n));
    }
    float a = vCol.a * shape;
    if (uSoftOn == 1 && vSoft > 0.0) {
        float scene = linearZ(texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r);
        a *= clamp((scene - vViewZ) / vSoft, 0.0, 1.0);
    }
    if (a < 0.003) discard;
    frag = vec4(vCol.rgb * a, a);      // premultiplied; flames and embers use additive blending
}
"""

# --------------------------------------------------------------------------------------- post
SSAO_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uDepth;
uniform mat4 uInvProj;
uniform mat4 uProjM;
uniform vec2 uTexel;
uniform int uSamples;
uniform float uRadius;
vec3 viewPos(vec2 uv) {
    float d = texture(uDepth, uv).r;
    vec4 p = uInvProj * vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0);
    return p.xyz / p.w;
}
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
    float d = texture(uDepth, vUV).r;
    if (d >= 0.9999) { frag = vec4(1.0); return; }
    vec3 P = viewPos(vUV);
    vec3 N = normalize(cross(dFdx(P), dFdy(P)));
    float ang = h(gl_FragCoord.xy) * 6.283;
    float occ = 0.0;
    vec3 T = normalize(abs(N.y) < 0.9 ? cross(N, vec3(0.0, 1.0, 0.0)) : cross(N, vec3(1.0, 0.0, 0.0)));
    vec3 B = cross(N, T);
    for (int i = 0; i < 16; i++) {
        if (i >= uSamples) break;
        float fi = float(i) + 0.5;
        float a = ang + fi * 2.39996;
        float rr = sqrt(fi / float(uSamples));
        vec3 dir = vec3(cos(a) * rr, sin(a) * rr, sqrt(max(0.0, 1.0 - rr * rr)));
        vec3 S = P + (T * dir.x + B * dir.y + N * dir.z) * uRadius * (0.3 + 0.7 * fract(fi * 0.618));
        vec4 pr = uProjM * vec4(S, 1.0);
        vec2 uv = pr.xy / pr.w * 0.5 + 0.5;
        float sd = viewPos(uv).z;
        float range = smoothstep(0.0, 1.0, uRadius / max(abs(P.z - sd), 1e-3));
        occ += (sd >= S.z + 0.03 ? 1.0 : 0.0) * range;
    }
    float ao = 1.0 - occ / float(uSamples);
    frag = vec4(vec3(ao), 1.0);
}
"""

BLUR_AO_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uTexel;
void main() {
    float s = 0.0;
    for (int x = -2; x <= 1; x++)
        for (int y = -2; y <= 1; y++)
            s += texture(uSrc, vUV + (vec2(float(x), float(y)) + 0.5) * uTexel).r;
    frag = vec4(vec3(s / 16.0), 1.0);
}
"""

BRIGHT_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uTexel;
uniform float uThreshold;
void main() {
    vec3 c = vec3(0.0);
    c += texture(uSrc, vUV + vec2(-1.0, -1.0) * uTexel).rgb;
    c += texture(uSrc, vUV + vec2( 1.0, -1.0) * uTexel).rgb;
    c += texture(uSrc, vUV + vec2(-1.0,  1.0) * uTexel).rgb;
    c += texture(uSrc, vUV + vec2( 1.0,  1.0) * uTexel).rgb;
    c *= 0.25;
    float l = max(c.r, max(c.g, c.b));
    float k = max(l - uThreshold, 0.0);
    k = k * k / (k + 0.5 + 1e-4);
    frag = vec4(c * k / max(l, 1e-4), 1.0);
}
"""

BLUR_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uDir;          // texel step along one axis
void main() {
    vec3 c = texture(uSrc, vUV).rgb * 0.227;
    c += (texture(uSrc, vUV + uDir * 1.385).rgb + texture(uSrc, vUV - uDir * 1.385).rgb) * 0.316;
    c += (texture(uSrc, vUV + uDir * 3.231).rgb + texture(uSrc, vUV - uDir * 3.231).rgb) * 0.070;
    frag = vec4(c, 1.0);
}
"""

RAYSRC_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uScene;
uniform sampler2D uDepth;
uniform vec2 uTexel;     // full-resolution texel
void main() {
    // quarter resolution: only the open sky (where nothing was drawn) lets moonlight through
    vec3 acc = vec3(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 o = (vec2(float(i & 1), float(i >> 1)) * 2.0 - 1.0) * uTexel;
        float sky = step(0.99995, texture(uDepth, vUV + o).r);
        acc += min(texture(uScene, vUV + o).rgb, vec3(4.0)) * sky;
    }
    frag = vec4(acc * 0.25, 1.0);
}
"""

GODRAY_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uLightUV;
uniform int uSamples;
uniform float uStrength;
void main() {
    vec2 delta = (vUV - uLightUV) / float(uSamples) * 0.85;
    float jitter = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
    vec2 uv = vUV - delta * jitter;
    float decay = 1.0;
    vec3 acc = vec3(0.0);
    for (int i = 0; i < 48; i++) {
        if (i >= uSamples) break;
        uv -= delta;
        acc += texture(uSrc, uv).rgb * decay;
        decay *= 0.96;
    }
    frag = vec4(acc / float(uSamples) * uStrength, 1.0);
}
"""

COMPOSITE_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uScene;
uniform sampler2D uBloom1;
uniform sampler2D uBloom2;
uniform sampler2D uRays;
uniform sampler2D uAO;
uniform float uBloomOn, uRaysOn, uAOOn;
uniform float uExposure, uTime, uGrain, uVignette, uAberration, uRetro, uLetterbox;
uniform vec2 uSize;
vec3 aces(vec3 x) {
    const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}
float bayer4(vec2 p) {
    ivec2 i = ivec2(mod(p, 4.0));
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[i.y * 4 + i.x]) + 0.5) / 16.0;
}
void main() {
    vec2 uv = vUV;
    vec3 col;
    if (uAberration > 0.0) {
        vec2 off = (uv - 0.5) * uAberration * 0.012;
        col = vec3(texture(uScene, uv + off).r, texture(uScene, uv).g, texture(uScene, uv - off).b);
    } else {
        col = texture(uScene, uv).rgb;
    }
    if (uAOOn > 0.5) col *= mix(1.0, texture(uAO, uv).r, 0.85);
    if (uBloomOn > 0.5) col += texture(uBloom1, uv).rgb * 0.55 + texture(uBloom2, uv).rgb * 0.75;
    if (uRaysOn > 0.5) col += texture(uRays, uv).rgb;
    col *= uExposure;
    col = aces(col);
    // grade: cold, blue-green shadows and warm highlights (the fire), slight desaturation
    float l = dot(col, vec3(0.2126, 0.7152, 0.0722));
    col = mix(vec3(l), col, 0.88);
    col += vec3(-0.006, 0.002, 0.012) * (1.0 - l) + vec3(0.02, 0.008, -0.01) * l;
    col = pow(max(col, 0.0), vec3(1.0 / 2.2));
    float v = 1.0 - smoothstep(0.25, 0.95, length((uv - 0.5) * vec2(1.25, 1.0)));
    col *= mix(1.0, v, uVignette);
    float g = fract(sin(dot(uv * uSize + uTime * 61.0, vec2(12.9898, 78.233))) * 43758.5453);
    col += (g - 0.5) * uGrain;
    if (uRetro > 0.5) {                          // 5-bit colour with ordered dither
        float levels = 24.0;
        col = floor(col * levels + bayer4(gl_FragCoord.xy)) / levels;
    }
    if (uLetterbox > 0.0 && (uv.y < uLetterbox || uv.y > 1.0 - uLetterbox)) col = vec3(0.0);
    frag = vec4(col, dot(col, vec3(0.299, 0.587, 0.114)));   // luma in alpha for FXAA
}
"""

FXAA_FRAG = """
#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uTexel;
uniform int uOn;
void main() {
    if (uOn == 0) { frag = vec4(texture(uSrc, vUV).rgb, 1.0); return; }
    vec3 rgbM = texture(uSrc, vUV).rgb;
    float lM = texture(uSrc, vUV).a;
    float lNW = texture(uSrc, vUV + vec2(-1.0, -1.0) * uTexel).a;
    float lNE = texture(uSrc, vUV + vec2( 1.0, -1.0) * uTexel).a;
    float lSW = texture(uSrc, vUV + vec2(-1.0,  1.0) * uTexel).a;
    float lSE = texture(uSrc, vUV + vec2( 1.0,  1.0) * uTexel).a;
    float lMin = min(lM, min(min(lNW, lNE), min(lSW, lSE)));
    float lMax = max(lM, max(max(lNW, lNE), max(lSW, lSE)));
    if (lMax - lMin < max(0.0312, lMax * 0.125)) { frag = vec4(rgbM, 1.0); return; }
    vec2 dir = vec2(-((lNW + lNE) - (lSW + lSE)), ((lNW + lSW) - (lNE + lSE)));
    float red = max((lNW + lNE + lSW + lSE) * 0.03125, 1.0 / 128.0);
    float rcp = 1.0 / (min(abs(dir.x), abs(dir.y)) + red);
    dir = clamp(dir * rcp, -8.0, 8.0) * uTexel;
    vec3 a = 0.5 * (texture(uSrc, vUV + dir * (1.0 / 3.0 - 0.5)).rgb + texture(uSrc, vUV + dir * (2.0 / 3.0 - 0.5)).rgb);
    vec3 b = a * 0.5 + 0.25 * (texture(uSrc, vUV - dir * 0.5).rgb + texture(uSrc, vUV + dir * 0.5).rgb);
    float lB = dot(b, vec3(0.299, 0.587, 0.114));
    frag = vec4((lB < lMin || lB > lMax) ? a : b, 1.0);
}
"""

BAKE_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aKindAO;
uniform mat4 uVP;
out vec2 vKindAO; out vec3 vN; out vec3 vP;
void main() { vKindAO = aKindAO; vN = aNrm; vP = aPos; gl_Position = uVP * vec4(aPos, 1.0); }
"""

BAKE_FRAG = """
#version 330 core
in vec2 vKindAO; in vec3 vN; in vec3 vP;
out vec4 frag;
uniform sampler2D uNoise;
void main() {
    vec3 a = vKindAO.x < 0.5 ? vec3(0.13, 0.09, 0.07) : vec3(0.055, 0.085, 0.045) * (0.65 + 0.7 * texture(uNoise, vP.xz * 9.0 + vP.y * 7.0).r);
    frag = vec4(a * (0.35 + 0.65 * vKindAO.y), 1.0);
}
"""

# the branch cards into the impostor bake (same rows as CARD_VERT mode 2: the normal's length is the AO)
BAKE_CARD_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNrm;
layout(location = 2) in vec2 aUV;
uniform mat4 uVP;
out vec2 vUV; out float vAO;
void main() { vUV = aUV; vAO = length(aNrm); gl_Position = uVP * vec4(aPos, 1.0); }
"""

BAKE_CARD_FRAG = """
#version 330 core
in vec2 vUV; in float vAO;
out vec4 frag;
uniform sampler2DArray uCards;
uniform float uLayer;
void main() {
    vec4 t = texture(uCards, vec3(vUV, uLayer));
    if (t.a < 0.5) discard;
    frag = vec4(t.rgb * (0.35 + 0.65 * vAO), 1.0);
}
"""

# A 1-pixel self-test: can a vertex stage read the Frame block? (an Intel driver bug once made
# some programs read zeros there with no GL error - see bench.Bench._reflection_pass)
CANARY_VERT = HEADER + """
layout(location = 0) in vec2 aCorner;
out vec4 vCol;
void main() {
    vCol = vec4(abs(uInvViewProj[3][3]) > 0.0 ? 1.0 : 0.0, uCam.w > 0.0 ? 1.0 : 0.0,
                uScreen.x > 1.0 ? 1.0 : 0.0, 1.0);
    gl_Position = vec4(aCorner, 0.0, 1.0);
}
"""
CANARY_FRAG = HEADER + """
in vec4 vCol;
out vec4 frag;
void main() { frag = vCol; }
"""


def _fill_terrain_constants():
    """The terrain shader's map size and road-detail numbers come from terrain.py (one source)."""
    from . import terrain as T
    # = layout.road_z: -20 + 25 sin(x / 90) (tests/test_forest.py checks the two agree)
    subs = {"%HALF%": f"{T.HALF:.1f}", "%SPLAT_N%": f"{int(round(2 * T.HALF / T.SPLAT_CELL)) + 1:.1f}",
            "%ROAD_Z%": "-20.0 + 25.0 * sin(w.x / 90.0)",
            "%STRIP0%": f"{T.ROAD_STRIP[0]}", "%STRIP1%": f"{T.ROAD_STRIP[1]}",
            "%SN0%": f"{T.ROAD_STRIP_NOISE[0]}", "%SN1%": f"{T.ROAD_STRIP_NOISE[1]}",
            "%SN2%": f"{T.ROAD_STRIP_NOISE[2]}",
            "%RUT0%": f"{T.ROAD_RUT[0]}", "%RUT1%": f"{T.ROAD_RUT[1]}", "%RUT2%": f"{T.ROAD_RUT[2]}"}
    src = TERRAIN_FRAG
    for k, v in subs.items():
        src = src.replace(k, v)
    return src


TERRAIN_FRAG = _fill_terrain_constants()


# ------------------------------------------------------------------------------------------------
# Vertex shaders do NOT read the Frame block: on the UHD 630 driver (27.20.100.8729) vertex stages
# of some programs read zeros from it after certain draw sequences in the reflection target, with
# no GL error (fragment stages always read it correctly). Vertex shaders get the same values as
# plain uniforms named vs_<member>; #defines keep the shader code unchanged.
FRAME_MATS = ("View", "Proj", "ViewProj", "ShadowMat", "InvViewProj")
FRAME_VECS = ("Cam", "MoonDir", "MoonCol", "SkyUp", "SkyDown", "FogCol", "FogP", "FirePos", "FireCol",
              "FlashPos", "FlashDir", "FlashCol", "Wind", "Misc", "Clip", "Screen", "GlowDir", "Sil")
# (uLightPos/uLightCol arrays follow in the block; no vertex shader needs them)
FRAME_FLOATS = 5 * 16 + (len(FRAME_VECS) + 8) * 4       # 184 floats = 736 bytes (std140)
VS_HEADER = ("\n#version 330 core\n"
             + "".join(f"uniform mat4 vs_{n};\n#define u{n} vs_{n}\n" for n in FRAME_MATS)
             + "".join(f"uniform vec4 vs_{n};\n#define u{n} vs_{n}\n" for n in FRAME_VECS)
             + "const float WATER_Y = 0.0;\n")
for _name in [n for n in list(globals()) if n.endswith("_VERT")]:
    _src = globals()[_name]
    if isinstance(_src, str) and _src.startswith(HEADER):
        globals()[_name] = VS_HEADER + _src[len(HEADER):]
