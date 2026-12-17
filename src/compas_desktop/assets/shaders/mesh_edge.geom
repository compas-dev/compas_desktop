#version 330 core
layout(lines) in;
layout(triangle_strip, max_vertices = 4) out;
invariant gl_Position;
in vec3 object_color[];
out vec3 edge_color;
noperspective out vec2 edge_offset;
flat out float edge_half_length;
uniform vec2 viewport_size;
uniform float line_width;
uniform bool round_caps;
uniform vec2 arrow_trim;

void main() {
    vec4 a = gl_in[0].gl_Position;
    vec4 b = gl_in[1].gl_Position;
    bool arrow_tip_visible = b.w > 0.0 && abs(b.z) <= b.w;
    float a_near = a.z + a.w;
    float b_near = b.z + b.w;
    if (a_near < 0.0 && b_near < 0.0) return;
    if (a_near < 0.0) a = mix(a, b, a_near / (a_near - b_near));
    if (b_near < 0.0) b = mix(b, a, b_near / (b_near - max(a_near, 0.0)));
    if (arrow_trim.x > 0.0 && arrow_tip_visible) {
        // Let the viewport overlay cover the tip in logical pixels.
        vec4 far_start = a;
        float far_a = a.w - a.z;
        float far_b = b.w - b.z;
        if (far_a < 0.0) far_start = mix(a, b, far_a / (far_a - far_b));
        float projected = length((b.xy / b.w - far_start.xy / far_start.w) * viewport_size * 0.5);
        if (projected <= arrow_trim.x || projected < arrow_trim.y) return;
        float fraction = 1.0 - arrow_trim.x / projected;
        // Convert a fraction along the projected line to one in clip space.
        float t = fraction * far_start.w / ((1.0 - fraction) * b.w + fraction * far_start.w);
        b = mix(far_start, b, t);
        a = far_start;
    }
    vec2 delta = (b.xy / b.w - a.xy / a.w) * viewport_size * 0.5;
    float length_pixels = length(delta);
    if (length_pixels == 0.0) return;
    vec2 direction = delta / length_pixels;
    // Leave half a pixel beyond the nominal stroke for the fragment coverage ramp.
    float half_width = line_width * 0.5 + 0.5;
    float cap_padding = round_caps ? half_width : 0.5;
    vec2 cap_offset = direction * (2.0 * cap_padding) / viewport_size;
    vec2 side_offset = vec2(-direction.y, direction.x) * (2.0 * half_width) / viewport_size;
    for (int end = 0; end < 2; ++end) {
        vec4 point = end == 0 ? a : b;
        float along = end == 0 ? -1.0 : 1.0;
        for (int side = -1; side <= 1; side += 2) {
            edge_color = object_color[end];
            edge_half_length = length_pixels * 0.5;
            edge_offset = vec2(along * (edge_half_length + cap_padding), float(side) * half_width);
            gl_PrimitiveID = gl_PrimitiveIDIn;
            gl_Position = point + vec4((along * cap_offset + float(side) * side_offset) * point.w, 0.0, 0.0);
            EmitVertex();
        }
    }
    EndPrimitive();
}
