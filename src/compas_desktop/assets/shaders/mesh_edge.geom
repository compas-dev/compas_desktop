#version 330 core
layout(lines) in;
layout(triangle_strip, max_vertices = 8) out;
invariant gl_Position;
in vec3 object_color[];
flat in uint edge_surface_offset[];
out vec3 edge_color;
noperspective out vec2 edge_offset;
flat out float edge_half_length;
uniform vec2 viewport_size;
uniform float line_width;
uniform bool round_caps;
uniform vec2 arrow_trim;
uniform float raster_subpixel;
uniform mat4 transform;
uniform samplerBuffer edge_surface_points;

void emit_stroke_vertex(int end, vec4 point, vec2 offset, vec2 screen, float depth_shift, float half_length) {
    edge_color = object_color[end];
    edge_half_length = half_length;
    edge_offset = offset;
    gl_PrimitiveID = gl_PrimitiveIDIn;
    gl_Position = point + vec4(screen * point.w, depth_shift * point.w, 0.0);
    EmitVertex();
}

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
    vec2 perpendicular = vec2(-direction.y, direction.x);
    // Leave half a pixel beyond the nominal stroke for the fragment coverage ramp.
    float half_width = line_width * 0.5 + 0.5;
    float cap_padding = round_caps ? half_width : 0.5;
    vec2 cap_offset = direction * (2.0 * cap_padding) / viewport_size;
    vec2 side_offset = perpendicular * (2.0 * half_width) / viewport_size;
    float half_length = length_pixels * 0.5;
    float outer_length = half_length + cap_padding;

    // Find the depth slope toward each incident face in screen pixels. Using homogeneous
    // differences also works when the opposite vertex lies outside the camera's near plane.
    vec3 origin = a.xyz / a.w;
    float along_slope = (b.z / b.w - origin.z) / length_pixels;
    vec2 side_depth = vec2(0.0);
    bvec2 supported = bvec2(false);
    for (uint i = edge_surface_offset[0]; i < edge_surface_offset[1]; ++i) {
        vec4 face = transform * texelFetch(edge_surface_points, int(i));
        vec3 relative = face.xyz - origin * face.w;
        vec2 pixel = relative.xy * viewport_size * 0.5;
        float across = dot(pixel, perpendicular);
        if (abs(across) <= 1e-5 * max(abs(face.w), a.w)) continue;
        int side = across < 0.0 ? 0 : 1;
        float dz = relative.z - dot(pixel, direction) * along_slope;
        // At a grazing face, limit extrapolation beyond the projected support vertex.
        float covered_width = face.w > 0.0 ? min(half_width, abs(across) / face.w) : half_width;
        float depth = dz * covered_width / abs(across);
        side_depth[side] = supported[side] ? min(side_depth[side], depth) : depth;
        supported[side] = true;
    }
    if (!any(supported)) {
        for (int end = 0; end < 2; ++end) {
            vec4 point = end == 0 ? a : b;
            float along = end == 0 ? -1.0 : 1.0;
            for (int side = -1; side <= 1; side += 2) {
                vec2 screen = along * cap_offset + float(side) * side_offset;
                emit_stroke_vertex(end, point, vec2(along * outer_length, float(side) * half_width), screen, 0.0, half_length);
            }
        }
        EndPrimitive();
        return;
    }

    // The stroke and face have independently rounded screen coordinates. Convert one
    // subpixel of their depth slope into a tolerance, plus depth-buffer rounding.
    float lateral_slope = max(abs(side_depth.x), abs(side_depth.y)) / half_width;
    float depth_tolerance = (abs(along_slope) + lateral_slope) * raster_subpixel + 8e-7;
    // Split the stroke along its centerline so each half can follow its own face.
    for (int side = 0; side < 2; ++side) {
        float sign = side == 0 ? -1.0 : 1.0;
        for (int end = 0; end < 2; ++end) {
            vec4 point = end == 0 ? a : b;
            float along = end == 0 ? -1.0 : 1.0;
            float depth = along * cap_padding * along_slope;
            depth -= min(depth_tolerance, max(0.0, point.z / point.w + depth + 1.0));
            emit_stroke_vertex(end, point, vec2(along * outer_length, 0.0), along * cap_offset, depth, half_length);
            emit_stroke_vertex(end, point, vec2(along * outer_length, sign * half_width), along * cap_offset + sign * side_offset, depth + side_depth[side], half_length);
        }
        EndPrimitive();
    }
}
