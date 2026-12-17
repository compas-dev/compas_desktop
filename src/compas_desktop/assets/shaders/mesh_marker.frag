#version 330 core
out vec4 fragment_color;
uniform samplerBuffer markers;
uniform isamplerBuffer incidence;
uniform int primitive_start;
uniform mat4 transform;
uniform vec2 viewport_size;
uniform float pixel_ratio;
uniform bool selected;
uniform vec3 selection_color;
uniform float opacity;

void main() {
    ivec2 bounds = texelFetch(incidence, primitive_start + gl_PrimitiveID).xy;
    float nearest = 2.0;
    float coverage = 0.0;
    vec3 color;
    for (int index = bounds.x; index < bounds.y; ++index) {
        int marker = texelFetch(incidence, index).x;
        vec4 point = texelFetch(markers, 2 * marker);
        vec4 clip = transform * vec4(point.xyz, 1.0);
        if (clip.w <= 0.0 || any(greaterThan(abs(clip.xyz), vec3(clip.w)))) continue;
        vec3 ndc = clip.xyz / clip.w;
        float depth = ndc.z * 0.5 + 0.5;
        if (depth <= gl_FragCoord.z + 1e-7 || depth >= nearest) continue;
        vec2 center = (ndc.xy + 1.0) * viewport_size * 0.5;
        vec2 offset = center - gl_FragCoord.xy;
        float radius = point.w * pixel_ratio * 0.5;
        vec4 style = texelFetch(markers, 2 * marker + 1);
        float weight = style.w > 0.5 ? clamp(radius + 0.5 - length(offset), 0.0, 1.0)
                                     : float(all(lessThan(abs(offset), vec2(radius))));
        if (weight <= 0.0) continue;
        nearest = depth;
        coverage = weight;
        color = style.rgb;
    }
    if (nearest > 1.0) discard;
    fragment_color = vec4(selected ? mix(color, selection_color, 0.8) : color, opacity * coverage);
}
