#version 330 core
layout(location = 0) in vec3 position;
layout(location = 1) in vec3 axis_x;
layout(location = 2) in vec3 axis_y;
layout(location = 3) in vec3 axis_z;
layout(location = 4) in vec4 color;
layout(location = 5) in float antialiased;
layout(location = 6) in float selected;

uniform mat4 transform;
uniform vec2 viewport_size;
uniform float pixel_variance;
uniform vec3 selection_color;

out vec2 basis_x;
out vec2 basis_y;
out vec4 splat_color;

vec2 projected_axis(vec3 axis, vec2 center, float w) {
    vec4 delta = transform * vec4(axis, 0.0);
    return (delta.xy - center * delta.w) * (viewport_size * 0.5 / w);
}

void main() {
    vec4 clip = transform * vec4(position, 1.0);
    gl_Position = clip;
    splat_color = vec4(0.0);
    if (clip.w <= 0.0 || abs(clip.z) > clip.w) return;

    vec2 center = clip.xy / clip.w;
    vec2 u = projected_axis(axis_x, center, clip.w);
    vec2 v = projected_axis(axis_y, center, clip.w);
    vec2 t = projected_axis(axis_z, center, clip.w);
    vec3 x = vec3(u.x, v.x, t.x);
    vec3 y = vec3(u.y, v.y, t.y);
    float xx = dot(x, x);
    float yy = dot(y, y);
    float a = xx + pixel_variance;
    vec3 cross_axes = cross(x, y);
    float raw_determinant = dot(cross_axes, cross_axes);
    float determinant = raw_determinant + pixel_variance * (xx + yy + pixel_variance);

    // A Cholesky factor maps the unit Gaussian to the projected covariance.
    basis_x = vec2(sqrt(a), dot(x, y) / sqrt(a)) * (2.0 / viewport_size);
    basis_y = vec2(0.0, sqrt(determinant / a)) * (2.0 / viewport_size);
    float alpha = color.a;
    if (antialiased > 0.5) alpha *= sqrt(clamp(raw_determinant / determinant, 0.0, 1.0));
    splat_color = vec4(mix(color.rgb, selection_color, 0.65 * selected), alpha);
}
