#version 330 core
in vec3 edge_color;
noperspective in vec2 edge_offset;
flat in float edge_half_length;
out vec4 fragment_color;
uniform bool selected;
uniform vec3 selection_color;
uniform float opacity;
uniform float line_width;
uniform bool round_caps;
void main() {
    float alpha;
    if (round_caps) {
        vec2 offset = vec2(max(abs(edge_offset.x) - edge_half_length, 0.0), edge_offset.y);
        alpha = clamp(line_width * 0.5 + 0.5 - length(offset), 0.0, 1.0);
    } else {
        vec2 coverage = clamp(vec2(edge_half_length, line_width * 0.5) + 0.5 - abs(edge_offset), 0.0, 1.0);
        alpha = coverage.x * coverage.y;
    }
    if (alpha <= 0.0) discard;
    vec3 color = selected ? mix(edge_color, selection_color, 0.8) : edge_color;
    fragment_color = vec4(color, opacity * alpha);
}
