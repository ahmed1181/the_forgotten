"""GLSL 3.30 shader sources."""
from .config import NUM_LIGHTS

# ---------------------------------------------------------------------------
# World: textured, bump-mapped Blinn-Phong with a flashlight, point lights,
# exponential fog and a soft filmic tone-map.
# ---------------------------------------------------------------------------
WORLD_VERT = """
#version 330 core
invariant gl_Position;          // same depth as the depth pre-pass, bit for bit
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec3 aTint;
layout (location = 3) in vec2 aUV;          // only textured models (mapMode 5) have it

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
uniform mat3 normalMatrix;

out vec3 FragPos;
out vec3 Normal;
out vec3 Local;
out vec3 LocalNormal;
out vec3 vTint;
out vec2 vUV;

void main()
{
    vTint = aTint;
    vUV = aUV;
    vec4 worldPos = model * vec4(aPos, 1.0);
    FragPos = worldPos.xyz;
    Normal = normalMatrix * aNormal;
    Local = aPos;
    LocalNormal = aNormal;
    gl_Position = projection * view * worldPos;
}
"""

# Skinned characters: the same outputs as WORLD_VERT, each vertex moved by up to 4 joints.
SKIN_VERT = """
#version 330 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec3 aTint;
layout (location = 3) in vec2 aUV;
layout (location = 4) in vec4 aJoints;
layout (location = 5) in vec4 aWeights;

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
uniform mat3 normalMatrix;
uniform mat4 joints[96];

out vec3 FragPos;
out vec3 Normal;
out vec3 Local;
out vec3 LocalNormal;
out vec3 vTint;
out vec2 vUV;

void main()
{
    mat4 skin = aWeights.x * joints[int(aJoints.x)] + aWeights.y * joints[int(aJoints.y)]
              + aWeights.z * joints[int(aJoints.z)] + aWeights.w * joints[int(aJoints.w)];
    vTint = aTint;
    vUV = aUV;
    vec4 worldPos = model * skin * vec4(aPos, 1.0);
    FragPos = worldPos.xyz;
    Normal = normalMatrix * mat3(skin) * aNormal;
    Local = aPos;
    LocalNormal = aNormal;
    gl_Position = projection * view * worldPos;
}
"""

WORLD_FRAG = """
#version 330 core
#define NUM_LIGHTS __NUM_LIGHTS__

in vec3 FragPos;
in vec3 Normal;
in vec3 Local;
in vec3 LocalNormal;
in vec3 vTint;
in vec2 vUV;

uniform sampler2D albedoMap;
uniform sampler2D normalMap;
uniform vec3 objScale;
uniform int mapMode;            // 0 world box projection, 1 object space, 2 decal, 3 sky, 4 glow, 5 model UVs
uniform float texScale;         // metres covered by one texture repeat
uniform float specStrength;
uniform float shininess;
uniform int emissiveObject;
uniform float yOrigin;          // floor height of the level being drawn (wall textures start here)
uniform int lightMask;          // bit i set = point light i reaches this room
uniform float ambientBoost;

uniform vec3 viewPosition;
uniform vec3 flashlightPosition;
uniform vec3 flashlightDirection;
uniform float innerCutoff;
uniform float outerCutoff;
uniform float flashlightIntensity;

uniform vec3 lightPos[NUM_LIGHTS];
uniform vec3 lightColor[NUM_LIGHTS];

uniform float fogDensity;
uniform vec3 fogColor;
uniform vec3 moonDir;
uniform vec3 moonColor;
uniform float moonAmount;

out vec4 FragColor;

void main()
{
    if (mapMode >= 9 && mapMode <= 12) {
        // soft see-through effects, drawn blended (no lighting): 9 light shaft, 10 blob shadow,
        // 11 rain streaks / dust, 12 ground mist
        float fd = length(viewPosition - FragPos);
        float fog = clamp(1.0 - exp(-pow(fd * fogDensity, 2.0)), 0.0, 1.0);
        vec3 c = vTint;
        float a;
        if (mapMode == 9) {
            float e = (1.0 - smoothstep(0.18, 0.5, abs(Local.x))) * (1.0 - smoothstep(0.2, 0.5, abs(Local.z)));
            a = e * clamp(0.5 + Local.y, 0.0, 1.0) * 0.30;      // strongest at the window (+y end)
        } else if (mapMode == 10) {
            float r = length(Local.xz) * 2.0;
            a = (1.0 - smoothstep(0.25, 1.0, r)) * clamp(vTint.r, 0.0, 1.0) * 0.7;
            c = vec3(0.0);
        } else if (mapMode == 11) {
            a = 0.32;
        } else {
            float r = length(Local.xz) * 2.0;
            a = (1.0 - smoothstep(0.1, 1.0, r)) * 0.16 * (1.0 - smoothstep(-0.5, 0.5, Local.y) * 0.5);
        }
        FragColor = vec4(c, a * (1.0 - fog * 0.85));
        return;
    }
    if (emissiveObject == 1 || mapMode == 3 || mapMode == 4) {
        // unlit: flames, lamps, signs. Mode 3 (sky) ignores the fog; everything else fades into it.
        vec3 c = vTint * 2.0;
        if (mapMode != 3) {
            float fd = length(viewPosition - FragPos);
            c = mix(c, fogColor, clamp(1.0 - exp(-pow(fd * fogDensity, 2.0)), 0.0, 1.0));
        }
        FragColor = vec4(c, 1.0);
        return;
    }

    vec3 N = normalize(Normal);
    vec2 uv;
    vec3 T = vec3(1.0, 0.0, 0.0);
    vec3 B = vec3(0.0, 1.0, 0.0);

    if (mapMode == 0) {
        vec3 a = abs(N);
        if (a.x >= a.y && a.x >= a.z) {
            uv = vec2(FragPos.z, FragPos.y - yOrigin); T = vec3(0.0, 0.0, 1.0); B = vec3(0.0, 1.0, 0.0);
        } else if (a.y >= a.z) {
            uv = FragPos.xz; T = vec3(1.0, 0.0, 0.0); B = vec3(0.0, 0.0, 1.0);
        } else {
            uv = vec2(FragPos.x, FragPos.y - yOrigin); T = vec3(1.0, 0.0, 0.0); B = vec3(0.0, 1.0, 0.0);
        }
        uv /= texScale;
    } else if (mapMode == 1) {
        vec3 a = abs(LocalNormal);
        vec3 p = Local * objScale;
        if (a.x >= a.y && a.x >= a.z) uv = p.zy;
        else if (a.y >= a.z)          uv = p.xz;
        else                          uv = p.xy;
        uv /= texScale;
    } else if (mapMode == 5) {
        uv = vUV;
    } else if (mapMode == 7) {
        // foliage: world-projected like mode 0 but cut out where the texture is transparent
        vec3 a = abs(N);
        if (a.x >= a.y && a.x >= a.z) uv = vec2(FragPos.z, FragPos.y);
        else if (a.y >= a.z)          uv = FragPos.xz;
        else                          uv = vec2(FragPos.x, FragPos.y);
        uv /= texScale;
    } else {
        vec3 a = abs(LocalNormal);
        if (a.x >= a.y && a.x >= a.z) uv = Local.zy + 0.5;
        else if (a.y >= a.z)          uv = Local.xz + 0.5;
        else                          uv = Local.xy + 0.5;
    }

    vec4 tex = texture(albedoMap, uv);
    if ((mapMode == 7 || mapMode == 8) && tex.a < 0.5) discard;   // 8: cut-out on the box's own UVs
    vec3 albedo = tex.rgb * vTint;
    if (!gl_FrontFacing) N = -N;                  // thin leaves and glass are seen from both sides

    if (mapMode == 0) {
        vec3 nm = texture(normalMap, uv).xyz * 2.0 - 1.0;
        N = normalize(T * nm.x + B * nm.y + N * nm.z);
    }

    vec3 V = normalize(viewPosition - FragPos);
    vec3 result = albedo * vec3(0.060, 0.068, 0.095) * ambientBoost;   // faint cold ambient
    // moonlight: a soft blue directional light, outdoors only (moonAmount is 0 inside the house)
    float ml = max(dot(N, moonDir), 0.0) * 0.8 + 0.2;
    result += albedo * moonColor * ml * moonAmount;

    // Flashlight (spot light with soft edge)
    vec3 toFrag = FragPos - flashlightPosition;
    float d = max(length(toFrag), 0.001);
    vec3 L = -toFrag / d;
    float theta = dot(toFrag / d, normalize(flashlightDirection));
    float cone = clamp((theta - outerCutoff) / max(innerCutoff - outerCutoff, 0.0001), 0.0, 1.0);
    cone = cone * cone * (3.0 - 2.0 * cone);
    float att = 1.0 / (1.0 + 0.035 * d + 0.012 * d * d);
    float diff = max(dot(N, L), 0.0);
    vec3 Hf = normalize(L + V);
    float spec = pow(max(dot(N, Hf), 0.0), shininess) * specStrength * step(0.001, diff);
    result += (albedo * diff + vec3(spec)) * cone * att * flashlightIntensity
              * vec3(1.0, 0.95, 0.82) * 4.2;

    // Point lights: candles, keys, exit lamp
    for (int i = 0; i < NUM_LIGHTS; i++) {
        if (((lightMask >> i) & 1) == 0) continue;
        vec3 tl = lightPos[i] - FragPos;
        if (dot(tl, tl) > 121.0) continue;        // > 11 m away: too faint to matter
        float dl = max(length(tl), 0.001);
        vec3 Ld = tl / dl;
        float df = max(dot(N, Ld), 0.0);
        float at = 1.0 / (1.0 + 0.18 * dl + 0.12 * dl * dl);
        vec3 Hh = normalize(Ld + V);
        float sp = pow(max(dot(N, Hh), 0.0), shininess) * specStrength * step(0.001, df);
        result += (albedo * df + vec3(sp)) * lightColor[i] * at * 1.7;
    }

    float alpha = (mapMode == 2) ? tex.a : 1.0;
    if (mapMode == 6) {
        // window glass: mostly see-through, a little sheen, more reflective at grazing angles
        float fres = pow(1.0 - abs(dot(normalize(Normal), V)), 3.0);
        result = result * 0.22 + vec3(0.04, 0.05, 0.065) * (0.3 + fres);
        alpha = clamp(0.07 + 0.4 * fres + dot(result, vec3(0.12)), 0.0, 0.5);
    }

    // Filmic tone-map, then fog
    result = vec3(1.0) - exp(-result * 1.35);
    float dist = length(viewPosition - FragPos);
    float fogFactor = 1.0 - exp(-pow(dist * fogDensity, 2.0));
    result = mix(result, fogColor, clamp(fogFactor, 0.0, 1.0));

    FragColor = vec4(result, alpha);
}
""".replace("__NUM_LIGHTS__", str(NUM_LIGHTS))

# ---------------------------------------------------------------------------
# Depth pre-pass: lays down depth for the static rooms first, so the expensive
# lighting shader then runs only once per visible pixel (no overdraw).
# ---------------------------------------------------------------------------
DEPTH_VERT = """
#version 330 core
invariant gl_Position;
layout (location = 0) in vec3 aPos;

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;

void main()
{
    vec4 worldPos = model * vec4(aPos, 1.0);
    gl_Position = projection * view * worldPos;
}
"""

DEPTH_FRAG = """
#version 330 core
out vec4 FragColor;

void main()
{
    FragColor = vec4(0.0);
}
"""

# ---------------------------------------------------------------------------
# UI: one batched draw call for every HUD rectangle and character.
# ---------------------------------------------------------------------------
UI_VERT = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aUV;
layout (location = 2) in vec4 aColor;

uniform vec2 screen;

out vec2 uv;
out vec4 col;

void main()
{
    vec2 ndc = vec2(aPos.x / screen.x * 2.0 - 1.0, 1.0 - aPos.y / screen.y * 2.0);
    gl_Position = vec4(ndc, 0.0, 1.0);
    uv = aUV;
    col = aColor;
}
"""

UI_FRAG = """
#version 330 core
in vec2 uv;
in vec4 col;

uniform sampler2D atlas;

out vec4 FragColor;

void main()
{
    float a = texture(atlas, uv).r;
    FragColor = vec4(col.rgb, col.a * a);
}
"""

# ---------------------------------------------------------------------------
# Post-process: the scene is rendered into a small off-screen image, then blown up to the window
# with a PSX / camcorder look: chunky pixels, colour banding with ordered dither, a touch of
# chromatic aberration, VHS line wobble, vignette, grain, the red damage tint and a fade to black.
# ---------------------------------------------------------------------------
COPY_FRAG = """
#version 330 core
in vec2 uv;
uniform sampler2D sceneTex;
out vec4 FragColor;
void main() { FragColor = vec4(texture(sceneTex, uv).rgb, 1.0); }
"""

POST_FRAG = """
#version 330 core
in vec2 uv;

uniform sampler2D sceneTex;
uniform vec2 sceneSize;         // pixels of the off-screen image
uniform float fxTime;
uniform float vignette;
uniform float damage;
uniform float grain;
uniform float glitch;           // 0 calm .. 1 heavy VHS tracking noise
uniform float levels;           // colour levels per channel (0 = no banding)
uniform float aberration;       // in scene pixels
uniform float fade;             // 0 .. 1 black
uniform float saturation;
uniform float crt;              // 0 off .. 1 arcade monitor: curved glass, scanlines, glow, phosphor mask
uniform vec3 tint;              // colour grade of the night (1, 1, 1 = none)
uniform float contrast;         // 1 = none
uniform float bloom;            // 0 off .. 1: bright lights bleed softly into their neighbours
uniform float gain;             // brightness setting (1 = default)

out vec4 FragColor;

float hash(vec2 p)
{
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec4 crtColor(vec2 uv0)
{
    // the arcade cabinet's tube (LAST ROUND)
    vec2 c = uv0 * 2.0 - 1.0;
    c *= 1.0 + crt * 0.045 * dot(c, c);
    vec2 st = c * 0.5 + 0.5;
    vec2 edge = smoothstep(vec2(0.0), vec2(0.006), st) * smoothstep(vec2(0.0), vec2(0.006), 1.0 - st);
    float inside = edge.x * edge.y;
    vec2 px = 1.0 / sceneSize;
    vec3 col = texture(sceneTex, st).rgb;
    col.r = texture(sceneTex, st + vec2(px.x * 0.7, 0.0)).r;
    col.b = texture(sceneTex, st - vec2(px.x * 0.7, 0.0)).b;
    // glow: bright things bleed into their neighbours
    vec3 glow = vec3(0.0);
    for (int i = 0; i < 8; i++) {
        float a = float(i) * 0.785398;
        vec3 s = texture(sceneTex, st + vec2(cos(a), sin(a)) * px * 2.5).rgb;
        glow += max(s - 0.45, 0.0);
    }
    col += glow * 0.16 * crt;
    float line = 0.5 + 0.5 * cos(st.y * sceneSize.y * 6.28318);
    col *= mix(1.0, 0.72 + 0.28 * line, crt);
    int m = int(mod(gl_FragCoord.x, 3.0));
    vec3 mask = m == 0 ? vec3(1.0, 0.86, 0.86) : (m == 1 ? vec3(0.86, 1.0, 0.86) : vec3(0.86, 0.86, 1.0));
    col *= mix(vec3(1.0), mask, crt * 0.8);
    col *= 1.0 + 0.04 * sin(fxTime * 120.0) * crt;            // a faint 60 Hz flicker
    return vec4(col * inside * 1.12, inside);
}

float bayer4(vec2 p)
{
    int x = int(mod(p.x, 4.0)), y = int(mod(p.y, 4.0));
    int i = x + y * 4;
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[i]) + 0.5) / 16.0 - 0.5;
}

void main()
{
    if (crt > 0.0) {
        vec4 tube = crtColor(uv);
        vec2 c = uv * 2.0 - 1.0;
        float r = length(c * vec2(0.85, 1.0));
        vec3 col = tube.rgb * (1.0 - clamp(smoothstep(0.55, 1.35, r) * vignette, 0.0, 0.9));
        col += (hash(gl_FragCoord.xy * 0.5 + fract(fxTime) * vec2(913.0, 417.0)) - 0.5) * grain * 0.5;
        col = mix(col, vec3(0.0), fade);
        FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
        return;
    }
    vec2 st = uv;
    // VHS: whole lines slide sideways now and then, more when glitch is high
    float line = floor(st.y * sceneSize.y);
    float wob = (hash(vec2(line, floor(fxTime * 24.0))) - 0.5) * glitch * 0.035;
    float band = step(0.985 - glitch * 0.25, hash(vec2(floor(st.y * 18.0), floor(fxTime * 9.0))));
    st.x += wob + band * glitch * 0.02 * sin(fxTime * 40.0 + line);

    vec2 px = 1.0 / sceneSize;
    float ab = aberration * (0.6 + glitch * 2.0);
    vec3 col;
    col.r = texture(sceneTex, st + vec2(ab * px.x, 0.0)).r;
    col.g = texture(sceneTex, st).g;
    col.b = texture(sceneTex, st - vec2(ab * px.x, 0.0)).b;

    if (bloom > 0.0) {                           // a gentle glow around lamps and windows
        vec3 glow = vec3(0.0);
        for (int i = 0; i < 8; i++) {
            float a = float(i) * 0.785398;
            vec3 s = texture(sceneTex, st + vec2(cos(a), sin(a)) * px * 3.0).rgb;
            glow += max(s - 0.55, 0.0);
        }
        col += glow * 0.11 * bloom;
    }
    col *= gain;
    float lum = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(lum), col, saturation);
    col = (col - 0.5) * contrast + 0.5;
    col *= tint;

    if (levels > 0.0) {                          // colour banding, dithered in scene pixels
        vec2 sp = floor(st * sceneSize);
        col = floor(col * levels + 0.5 + bayer4(sp)) / levels;
    }

    vec2 c = uv * 2.0 - 1.0;
    c.x *= 0.85;
    float r = length(c);
    col *= 1.0 - clamp(smoothstep(0.35, 1.25, r) * vignette, 0.0, 0.97);
    float dmg = clamp(damage * (0.12 + 0.70 * smoothstep(0.2, 1.2, r)), 0.0, 0.9);
    col = mix(col, vec3(0.55, 0.0, 0.0), dmg);
    float n = hash(gl_FragCoord.xy * 0.5 + fract(fxTime) * vec2(913.0, 417.0));
    col += (n - 0.5) * grain * 0.9;
    col += band * glitch * 0.08;
    col *= 0.94 + 0.06 * sin(gl_FragCoord.y * 3.14159);          // faint scanlines
    col = mix(col, vec3(0.0), fade);
    FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""

# ---------------------------------------------------------------------------
# Full-screen effects: vignette, damage tint, film grain (no framebuffer needed)
# ---------------------------------------------------------------------------
FX_VERT = """
#version 330 core
out vec2 uv;

void main()
{
    vec2 p = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1));
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

FX_FRAG = """
#version 330 core
in vec2 uv;

uniform int fxPass;             // kept for compatibility (one combined pass now)
uniform float fxTime;
uniform float vignette;
uniform float damage;
uniform float grain;

out vec4 FragColor;

float hash(vec2 p)
{
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main()
{
    vec2 c = uv * 2.0 - 1.0;
    c.x *= 0.85;
    float r = length(c);

    // three layers composited in one pass (premultiplied alpha): vignette, then damage, then grain
    float a1 = clamp(smoothstep(0.35, 1.25, r) * vignette, 0.0, 0.97);
    vec3  c1 = vec3(0.0);
    float a2 = clamp(damage * (0.12 + 0.70 * smoothstep(0.2, 1.2, r)), 0.0, 0.9);
    vec3  c2 = vec3(0.55, 0.0, 0.0);
    float n = hash(gl_FragCoord.xy + fract(fxTime) * vec2(913.0, 417.0));
    float a3 = n > 0.5 ? (n - 0.5) * grain : (0.5 - n) * grain * 1.5;
    vec3  c3 = n > 0.5 ? vec3(1.0) : vec3(0.0);

    vec3 rgb = c3 * a3 + (1.0 - a3) * (c2 * a2 + (1.0 - a2) * c1 * a1);
    float keep = (1.0 - a1) * (1.0 - a2) * (1.0 - a3);
    FragColor = vec4(rgb, 1.0 - keep);
}
"""

# ---------------------------------------------------------------------------
# The phone's camera feed (Episode 1): a small off-screen image of what a cheap home camera sees,
# drawn into a rectangle of the phone - washed-out night vision, grain, rolling bars.
# ---------------------------------------------------------------------------
FEED_FRAG = """
#version 330 core
in vec2 uv;
uniform sampler2D feedTex;
uniform float fxTime;
uniform float noise;            // 0 clean .. 1 heavy interference (the camera is losing signal)
uniform float online;           // 0 = NO SIGNAL (static only)
uniform float nightVision;      // 1 = the room is dark: infrared look (green, grainier, shadows lifted)
out vec4 FragColor;

float hash(vec2 p)
{
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main()
{
    vec2 st = uv;
    float line = floor(st.y * 120.0);
    st.x += (hash(vec2(line, floor(fxTime * 15.0))) - 0.5) * 0.01 * (0.3 + noise);
    vec3 c = texture(feedTex, st).rgb;
    float l = dot(c, vec3(0.299, 0.587, 0.114));
    float nv = nightVision;
    l = pow(clamp(l * (2.2 + 0.9 * nv) + 0.03 + 0.035 * nv, 0.0, 1.0), 0.8 - 0.12 * nv);   // auto-gain
    vec3 col = mix(vec3(l * 0.82, l, l * 0.86), vec3(l * 0.62, l * 1.02, l * 0.68), nv);
    float n = hash(floor(uv * vec2(160.0, 120.0)) + fract(fxTime) * vec2(37.0, 91.0));
    col += (n - 0.5) * (0.14 + 0.5 * noise + 0.07 * nv);
    float roll = smoothstep(0.0, 0.04, abs(fract(uv.y + fxTime * 0.11) - 0.5));
    col *= 0.85 + 0.15 * roll;
    col *= 0.9 + 0.1 * sin(uv.y * 120.0 * 3.14159);
    if (online < 0.5) col = vec3(n * 0.55);
    FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""
